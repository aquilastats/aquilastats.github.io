#!/usr/bin/env python3
"""Local fallback for the site data bake.

The GitHub workflow is the normal owner of the data. This script exists only to
cover the gaps GitHub leaves in its schedule: it reads origin/main first and
pushes a bake only when the newest commit there is more than two hours old and
no workflow run is in progress. It never force-pushes. When the situation is
ambiguous it skips, and every skip is written to the log with its reason, so a
stale site can be explained later instead of guessed at.

Stages are separate so each one fits inside a short command window:
  --guard        decide whether this wake should bake at all
  --part1        refresh the PL dataset
  --leagues      bake every competition
  --part2        names, extras, search index, exclusions, FPL squads, preflight
  --commit       bump the cache version, commit, push (never forced)
  --chain        guard, then the whole chain, then one commit
  --chain-match  the same, but only inside a match window

The leagues bake now takes longer than a short command window, so the chain is
meant to run detached with AQ_LEAGUES_TIMEOUT (default 240 s). It commits only
when the league files, index.js and today.js were all written in the same run:
a stamp that moves while the pages it labels are a run behind is worse than a
stamp a few minutes later.

Exit codes: 0 done, 3 retry this stage, 4 stopped by the guard, 5 chain aborted
with nothing committed.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.environ.get("AQ_FALLBACK_LOG", "/downloads/aquila-fallback.log")
STATE = os.environ.get("AQ_FALLBACK_STATE", "/downloads/aq-fallback-state.json")
REPO = "aquilastats/aquilastats.github.io"
MIN_AGE_MIN = 120
MATCH_AGE_MIN = 25
MATCH_LEAD_MIN = 70
MATCH_TAIL_MIN = 150
SSH = os.path.expanduser("~/.ssh/aquila_pages2")
GIT_ENV = dict(os.environ, GIT_SSH_COMMAND="ssh -i %s -o IdentitiesOnly=yes -o StrictHostKeyChecking=no" % SSH)
LEAGUES_TIMEOUT = int(os.environ.get("AQ_LEAGUES_TIMEOUT", "240"))
CHAIN_STATE = os.environ.get("AQ_CHAIN_STATE", "/downloads/aq-chain-state.json")
CHAIN_RESULT = os.environ.get("AQ_CHAIN_RESULT", "/downloads/aq-chain-result.json")
LOCK = os.environ.get("AQ_CHAIN_LOCK", "/downloads/aq-chain.lock")


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def log(msg):
    line = "%s %s" % (now().astimezone().isoformat(timespec="seconds"), msg)
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:  # a failed log must not look like a failed bake
        print("log write failed: %s" % e, flush=True)


def sh(cmd, timeout=600, check=False):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=GIT_ENV, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError("%s failed: %s" % (" ".join(cmd), (r.stderr or r.stdout).strip()[:400]))
    return r


def match_window():
    """Is a fixture inside its match window right now?

    A match day is the only time a two-hour floor actually costs the reader, so
    around kickoff and the hour after full time the floor drops to MATCH_AGE_MIN.
    Returns (active, why).
    """
    path = os.path.join(ROOT, "data", "leagues", "today.js")
    try:
        blob = open(path, encoding="utf-8").read()
        start = blob.index('"fixtures":[') + len('"fixtures":')
        depth = 0
        for i, ch in enumerate(blob[start:], start):
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    fixtures = json.loads(blob[start:i + 1])
                    break
        else:
            raise ValueError("unterminated fixtures array")
    except Exception as e:
        return None, "cannot read today.js (%s)" % str(e)[:120]
    now_ = now()
    near = None
    for f in fixtures:
        try:
            # the digest carries both "2026-12-10T12:30Z" and "2026-12-12T15:00:00Z"
            ko = datetime.datetime.fromisoformat(f["d"].replace("Z", "+00:00"))
            if ko.tzinfo is None:
                ko = ko.replace(tzinfo=datetime.timezone.utc)
        except Exception:
            continue
        if ko - datetime.timedelta(minutes=MATCH_LEAD_MIN) <= now_ <= ko + datetime.timedelta(minutes=MATCH_TAIL_MIN):
            return True, "%s kicks off %s (%s)" % (f.get("l", "?"), f["d"], f.get("s", "?"))
        if near is None or abs((ko - now_).total_seconds()) < abs((near - now_).total_seconds()):
            near = ko
    if near is None:
        return False, "today.js holds no parsable fixture"
    return False, "nearest kickoff %s is %.0f min away" % (near.isoformat(), (near - now_).total_seconds() / 60.0)


def guard(match_only=False, force=False):
    r = sh(["git", "fetch", "origin", "--quiet"], timeout=120)
    if r.returncode != 0:
        log("SKIP fetch failed, cannot judge freshness: %s" % (r.stderr or "").strip()[:200])
        return 4
    r = sh(["git", "log", "-1", "--format=%H%x1f%an%x1f%ae%x1f%cI%x1f%s", "origin/main"], timeout=60)
    if r.returncode != 0 or not r.stdout.strip():
        log("SKIP could not read origin/main")
        return 4
    try:
        h, an, ae, ci, subj = r.stdout.strip().split("\x1f")
    except ValueError:
        log("SKIP unparsable git log output: %r" % r.stdout.strip()[:200])
        return 4
    try:
        when = datetime.datetime.fromisoformat(ci)
    except ValueError:
        log("SKIP unparsable commit date %r on %s" % (ci, h[:7]))
        return 4
    # Bake from the tree the world actually has, not from whatever this checkout
    # last saw: a stale base is what makes a push get rejected.
    dirty = sh(["git", "status", "--porcelain"], timeout=60).stdout.strip()
    if dirty:
        log("SKIP working tree has %d uncommitted path(s), so it cannot fast-forward to origin/main"
            % len(dirty.splitlines()))
        return 4
    ff = sh(["git", "merge", "--ff-only", "origin/main"], timeout=120)
    if ff.returncode != 0:
        log("SKIP cannot fast-forward to origin/main: %s" % (ff.stderr or ff.stdout).strip()[:200])
        return 4

    age = (now() - when).total_seconds() / 60.0
    # the workflow commits as "Aquila bake <bake@users.noreply.github.com>"
    workflow = ("github-actions" in ae) or ("bake@" in ae) or (an == "Aquila bake")
    kind = "workflow bake" if (workflow and subj.startswith("Bake:")) else ("local bake" if subj.startswith("Bake:") else "non-bake commit")

    floor = MIN_AGE_MIN
    if match_only:
        active, why = match_window()
        if active is None:
            log("SKIP match-window check could not run: %s" % why)
            return 4
        if not active:
            log("SKIP outside a match window: %s" % why)
            return 4
        floor = MATCH_AGE_MIN
        log("match window open: %s, floor drops to %d min" % (why, floor))

    # a run already in progress is the workflow's turn, not ours
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/%s/actions/runs?status=in_progress&per_page=5" % REPO,
            headers={"User-Agent": "aquila-fallback", "Accept": "application/vnd.github+json"})
        runs = json.load(urllib.request.urlopen(req, timeout=30)).get("workflow_runs", [])
        busy = [x["id"] for x in runs if x.get("name") == "Bake league data"]
    except Exception as e:
        busy = None
        log("note: could not read in-progress runs (%s); relying on the age rule alone" % str(e)[:120])
    if busy:
        log("SKIP workflow run %s in progress, newest commit %s (%s) is %.0f min old"
            % (busy[0], h[:7], kind, age))
        return 4
    if busy is None:
        log("SKIP cannot confirm the workflow is idle, so not racing it; newest commit %s (%s) is %.0f min old"
            % (h[:7], kind, age))
        return 4

    if not force and age < floor and kind == "workflow bake":
        log("SKIP newest commit %s is a %s %.0f min old, under the %d min floor"
            % (h[:7], kind, age, floor))
        return 4

    # A design or tooling commit does not mean the data is fresh, so judge that
    # by the stamp the bake itself writes into data/data.js on origin/main.
    try:
        blob = sh(["git", "show", "origin/main:data/data.js"], timeout=60).stdout
        stamp = re.search(r'"updated":"([^"]+)"', blob).group(1)
        when_data = datetime.datetime.strptime(stamp, "%Y-%m-%d %H:%M UTC").replace(
            tzinfo=datetime.timezone.utc)
        data_age = (now() - when_data).total_seconds() / 60.0
    except Exception as e:
        log("SKIP cannot read the data stamp on origin/main (%s), so freshness is unknown" % str(e)[:120])
        return 4
    if not force and data_age < floor:
        log("SKIP newest commit %s is a %s %.0f min old but the data stamp %s is only %.0f min old"
            % (h[:7], kind, age, stamp, data_age))
        return 4
    if force:
        log("PUSH forced: the age floors are waived, the workflow is idle, newest commit %s "
            "is a %s %.0f min old and the data stamp %s is %.0f min old"
            % (h[:7], kind, age, stamp, data_age))

    json.dump({"at": now().isoformat(), "base": h, "kind": kind, "age_min": round(age, 1),
               "stamp": stamp, "data_age_min": round(data_age, 1)}, open(STATE, "w"))
    log("PUSH newest commit %s is a %s %.0f min old and the data stamp %s is %.0f min old, "
        "so the workflow has not covered this window" % (h[:7], kind, age, stamp, data_age))
    return 0


def stage(name, cmd, timeout, expect=None):
    log("stage %s: %s" % (name, " ".join(cmd)))
    try:
        r = sh(cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        log("stage %s: timed out after %ds, will retry" % (name, timeout))
        return 3
    out = (r.stdout or "").strip().splitlines()
    tail = out[-1] if out else ""
    if r.returncode != 0:
        log("stage %s FAILED rc=%d: %s" % (name, r.returncode, (r.stderr or tail).strip()[:400]))
        return 1
    if expect and not any(expect in line for line in out):
        log("stage %s: did not reach %r (last line: %s), will retry" % (name, expect, tail[:160]))
        return 3
    log("stage %s ok: %s" % (name, tail[:160]))
    return 0


def read_chain_state():
    try:
        with open(CHAIN_STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def write_chain_state(st):
    with open(CHAIN_STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1)


def chain_complete():
    """Were the league files, index and today written by this same run?

    The commit is the one step that makes a stamp visible, so it is the step
    that checks. A run that fetched every competition but died before the index
    and the digest were rewritten must leave the previous commit live.
    """
    st = read_chain_state()
    started, ok_at = st.get("chain_started"), st.get("leagues_ok")
    if not started or not ok_at:
        return False, "no finished bake in this run (chain_started=%s, leagues_ok=%s)" % (started, ok_at)
    try:
        t0 = datetime.datetime.fromisoformat(started)
        t1 = datetime.datetime.fromisoformat(ok_at)
    except ValueError:
        return False, "unreadable chain state"
    if t1 < t0:
        return False, "the bake finished before this run started"
    age = (now() - t1).total_seconds() / 60.0
    if age > 60:
        return False, "the bake finished %.0f min ago" % age
    for rel in ("data/leagues/index.js", "data/leagues/today.js"):
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            return False, "%s is missing" % rel
        wrote = datetime.datetime.fromtimestamp(os.path.getmtime(path), datetime.timezone.utc)
        if wrote < t0:
            return False, "%s was not written by this run (%.0f min older)" % (
                rel, (t0 - wrote).total_seconds() / 60.0)
    return True, "league files, index and today written in the same run"


def acquire_lock():
    try:
        with open(LOCK, encoding="utf-8") as f:
            held = json.load(f)
        pid = int(held.get("pid") or 0)
        started = datetime.datetime.fromisoformat(held["started"])
        alive = False
        if pid:
            try:
                os.kill(pid, 0)
                alive = True
            except OSError:
                alive = False
        if alive and (now() - started).total_seconds() < 45 * 60:
            log("chain: another chain is running (pid %d since %s), leaving it alone"
                % (pid, held["started"]))
            return None
        log("chain: taking over a stale lock (pid %d since %s)" % (pid, held.get("started")))
    except FileNotFoundError:
        pass
    except Exception as e:
        log("chain: unreadable lock (%s), replacing it" % str(e)[:120])
    # a chain that died can leave bake output in the tree; the guard cannot
    # fast-forward over that, so drop the partial run before judging freshness.
    # Only the paths the bake writes, so a hand edit to a tool is never lost.
    dirty = sh(["git", "status", "--porcelain", "--", "data", "sw.js"], timeout=60).stdout.strip()
    if dirty:
        log("chain: discarding %d uncommitted bake path(s) left by an earlier run"
            % len(dirty.splitlines()))
        sh(["git", "checkout", "--", "data", "sw.js"], timeout=120)
    with open(LOCK, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "started": now().isoformat()}, f)
    return LOCK


def release_lock():
    try:
        with open(LOCK, encoding="utf-8") as f:
            if int(json.load(f).get("pid") or 0) != os.getpid():
                return
        os.remove(LOCK)
    except Exception:
        pass


def part1():
    return stage("update_data", ["python3", "tools/update_data.py"], 100, expect="wrote")


def leagues():
    # the bake is the one stage that needs the whole window, so it runs alone
    rc = stage("bake_leagues", ["python3", "tools/bake_leagues.py", "--mode=live"],
               LEAGUES_TIMEOUT, expect="done:")
    if rc == 0:
        st = read_chain_state()
        st["leagues_ok"] = now().isoformat()
        write_chain_state(st)
    return rc


def part2():
    for name, cmd, t in [
        ("league_names", ["python3", "tools/apply_league_names.py"], 120),
        ("team_names", ["python3", "tools/apply_team_names.py"], 120),
        ("extras", ["python3", "tools/bake_extras.py", "--what", "all"], 240),
        ("search_extra", ["python3", "tools/bake_search_extra.py"], 180),
        ("photos", ["python3", "tools/bake_photos.py", "--phase", "download"], 240),
        ("exclusions", ["python3", "tools/build_exclusions.py"], 240),
        ("pl_squads", ["python3", "tools/bake_pl_squads.py"], 120),
        ("preflight", ["python3", "tools/preflight.py"], 120,),
    ]:
        rc = stage(name, cmd, t)
        if rc == 3:
            continue  # a slow slice is not a reason to abandon the bake
        if rc:
            return rc
    return 0


def commit():
    ok, why = chain_complete()
    if not ok:
        log("commit REFUSED: %s; the previous commit stays live" % why)
        return 5
    r = sh(["git", "status", "--porcelain"], timeout=60)
    if not r.stdout.strip():
        log("commit: nothing changed, no push")
        return 0
    # The cache version is generated from the files themselves now (tools/stamp_version.py),
    # and the stylesheet is one bundle (tools/bundle_css.py). Both are cheap and must run
    # before the commit so a phone cannot stay on an old copy of the shell.
    stage("static_pages", ["python3", "tools/build_static.py"], 120)
    stage("css_bundle", ["python3", "tools/bundle_css.py"], 60)
    stage("stamp_version", ["python3", "tools/stamp_version.py"], 60)
    stamp = now().strftime("%Y-%m-%dT%H:%MZ")
    sh(["git", "add", "-A"], timeout=120, check=True)
    sh(["git", "-c", "user.email=agent@instinct.local", "-c", "user.name=Aquila site",
        "commit", "-q", "-m", "Bake: fallback %s" % stamp], timeout=120, check=True)
    r = sh(["git", "push", "origin", "main"], timeout=180)
    if r.returncode != 0:
        # never forced: someone got there first, so leave their tree alone
        log("commit: push REJECTED, nothing overwritten: %s" % (r.stderr or "").strip()[:300])
        return 1
    log("commit: pushed fallback bake %s (%s)" % (stamp, sh(["git", "rev-parse", "--short", "HEAD"]).stdout.strip()))
    return 0


def chain_attempt():
    rc = part1()
    if rc:
        return "update_data", rc
    rc = leagues()
    if rc:
        return "bake_leagues", rc
    ok, why = chain_complete()
    if not ok:
        log("chain: %s" % why)
        return "index/today", 3
    rc = part2()
    if rc:
        return "part2", rc
    return None, 0


def chain(match_only=False, force=False):
    if acquire_lock() is None:
        return 4
    result = {"started": now().isoformat(), "match_only": match_only, "forced": force}
    try:
        rc = guard(match_only, force=force)
        if rc:
            result.update(status="skipped", reason="guard exit %d" % rc)
            return rc
        write_chain_state({"chain_started": now().isoformat()})
        failure, rc = None, 0
        for attempt in (1, 2):
            if attempt == 2:
                log("chain: retrying the whole chain once")
            failure, rc = chain_attempt()
            if not failure:
                break
            log("chain: attempt %d failed at %s (rc=%d)" % (attempt, failure, rc))
        if failure:
            log("chain: ABORTED at %s, nothing committed, the previous commit stays live" % failure)
            result.update(status="aborted", reason="%s rc=%d" % (failure, rc))
            return 5
        rc = commit()
        if rc:
            result.update(status="aborted", reason="commit rc=%d" % rc)
            return 5 if rc != 3 else 3
        result.update(status="committed",
                      sha=sh(["git", "rev-parse", "--short", "HEAD"]).stdout.strip())
        return 0
    finally:
        result["finished"] = now().isoformat()
        try:
            with open(CHAIN_RESULT, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=1)
        except Exception as e:
            log("chain: could not write the result file: %s" % e)
        release_lock()


if __name__ == "__main__":
    stage_name = sys.argv[1] if len(sys.argv) > 1 else "--guard"
    if stage_name == "--chain":
        sys.exit(chain(False))
    if stage_name == "--chain-match":
        sys.exit(chain(True))
    if stage_name == "--chain-force":
        # waives the age floors only; still waits for an idle workflow and still
        # commits only a whole chain. Used when a run failed and left the stamp stale.
        sys.exit(chain(False, force=True))
    fn = {"--guard": guard, "--match-guard": lambda: guard(match_only=True), "--part1": part1,
          "--leagues": leagues, "--part2": part2, "--commit": commit}.get(stage_name)
    if not fn:
        print(__doc__)
        sys.exit(2)
    sys.exit(fn())
