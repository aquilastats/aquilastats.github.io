#!/usr/bin/env python3
"""Local fallback for the site data bake.

The GitHub workflow is the normal owner of the data. This script exists only to
cover the gaps GitHub leaves in its schedule: it reads origin/main first and
pushes a bake only when the newest commit there is more than two hours old and
no workflow run is in progress. It never force-pushes. When the situation is
ambiguous it skips, and every skip is written to the log with its reason, so a
stale site can be explained later instead of guessed at.

Stages are separate so each one fits inside a short command window:
  --guard    decide whether this wake should bake at all
  --part1    refresh the PL dataset, then bake the leagues
  --part2    names, extras, search index, exclusions, FPL squads, preflight
  --commit   bump the cache version, commit, push (never forced)

Exit codes: 0 done, 3 retry this stage, 4 stopped by the guard.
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
MATCH_LEAD_MIN = 30
MATCH_TAIL_MIN = 150
SSH = os.path.expanduser("~/.ssh/aquila_pages2")
GIT_ENV = dict(os.environ, GIT_SSH_COMMAND="ssh -i %s -o IdentitiesOnly=yes -o StrictHostKeyChecking=no" % SSH)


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


def guard(match_only=False):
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

    if age < floor and kind == "workflow bake":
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
    if data_age < floor:
        log("SKIP newest commit %s is a %s %.0f min old but the data stamp %s is only %.0f min old"
            % (h[:7], kind, age, stamp, data_age))
        return 4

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


def part1():
    return stage("update_data", ["python3", "tools/update_data.py"], 100, expect="wrote")


def leagues():
    # the bake is the one stage that needs the whole window, so it runs alone
    return stage("bake_leagues", ["python3", "tools/bake_leagues.py", "--mode=live"], 110,
                 expect="done:")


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
    r = sh(["git", "status", "--porcelain"], timeout=60)
    if not r.stdout.strip():
        log("commit: nothing changed, no push")
        return 0
    sw = os.path.join(ROOT, "sw.js")
    s = open(sw, encoding="utf-8").read()
    m = re.search(r'aq-v(\d+)', s)
    if m:
        s = s.replace(m.group(0), "aq-v%d" % (int(m.group(1)) + 1), 1)
        open(sw, "w", encoding="utf-8").write(s)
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


if __name__ == "__main__":
    stage_name = sys.argv[1] if len(sys.argv) > 1 else "--guard"
    fn = {"--guard": guard, "--match-guard": lambda: guard(match_only=True), "--part1": part1,
          "--leagues": leagues, "--part2": part2, "--commit": commit}.get(stage_name)
    if not fn:
        print(__doc__)
        sys.exit(2)
    sys.exit(fn())
