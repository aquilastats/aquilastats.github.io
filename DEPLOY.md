# Deployment: how the site is published, and the one change worth making

## How it works today

1. `.github/workflows/bake.yml` runs on a schedule (every 2 hours for scores, every 6 hours for a full
   bake) and on every push.
2. It bakes the data, then commits the changed files in `data/` and `img/` straight to `main`.
3. GitHub Pages serves `main` from the branch root.

The site is never down during a bake: Pages keeps serving the last good commit until the new one is
published, and the bake only commits once every script has parsed (`tools/preflight.py`).

## The cost of that

Every bake writes a new copy of the data files it refreshed. Git keeps every copy forever, so the
repository grows with the clock, not with the work: `.git` is about 147 MB now and roughly 18 MB of
data is committed every two hours. Cloning gets slower each week and GitHub eventually warns about
repository size (the hard limit is 100 GB, the practical one arrives much earlier).

## The change: build and deploy in the same run, commit nothing

`.github/workflows/deploy-pages.yml` is written and in the repository, but it is **switched off**: it
only runs when started by hand (`workflow_dispatch`). It bakes on the runner, uploads the folder as a
Pages artifact and deploys it, without touching `main`.

### Pros

- `main` stops growing. The history only contains code changes.
- The published site and the baked data come from the same run, so they can never disagree.
- Rolling back is one click: Actions -> the last good run -> Re-run, or revert the commit that broke it.
- Nothing about the site itself changes; the same files are published.

### Cons

- The site's data is no longer in the repository, so `git log` no longer shows what was published when.
  The bake log and the header stamp inside `data/data.js` do.
- The local fallback (`tools/ci_fallback.py`) currently publishes by committing to `main`. Under the new
  model its commit still triggers the deploy workflow (which bakes again and deploys), so it keeps
  working unchanged, but it does duplicate one bake. If that matters, the fallback can be switched to
  `workflow_dispatch` later with a token.
- Every deploy now needs the Actions run to succeed. A red workflow means no new data until it is fixed.
- One setting in the repository has to change, and it is the only step that can take the site down.

## The switch, one step at a time

Do this in a quiet moment, not during a live match.

1. GitHub -> the repository -> **Settings** -> **Pages**.
2. Under **Build and deployment**, note what **Source** says today (it should be "Deploy from a branch",
   branch `main`, folder `/ (root)`). Write it down; it is the way back.
3. Open the **Actions** tab -> **Deploy the site from Actions** -> **Run workflow** -> `main` -> Run.
4. Wait for it to finish green. Open the site and check the home page, one club page and the table.
5. Only then change **Source** to **GitHub Actions**.
6. Open the site again and check the same three pages. The address does not change.
7. When it looks right for a day, add a schedule to `deploy-pages.yml` (copy the two `cron` lines from
   `bake.yml`) and delete the commit step from `bake.yml`, so data stops being committed.

## If something goes wrong

1. Settings -> Pages -> Source: back to **Deploy from a branch**, branch `main`, folder `/ (root)`.
2. The last commit on `main` is still a complete, working site, so the site comes back within a minute
   or two. Nothing was deleted, so this is always possible.
3. If a bake produced bad data, revert that commit (GitHub -> the commit -> Revert). Never force-push.

## Why it is not switched on yet

Changing the Pages source needs the repository owner's account. From this machine I can push commits
over SSH, but I have no API token and no access to the repository settings, so I cannot read the current
setting or change it, and I cannot test the switch end to end. Flipping it blind is the one step that
can take the live site down, so the workflow is prepared and this page is the instruction, and the
switch itself is the owner's click.

## Keeping the repository small in the meantime

- `tools/build_exclusions.py` and `data/excluded.js` are untouched, as instructed.
- Pictures are now stored at display size: `img/` went from 107 MB to 43 MB in stage 3. That is the
  single biggest reduction available without changing how the site is published.
- If the repository ever needs to shrink retroactively, that is a history rewrite (a force-push), which
  this project does not do. The forward fix is the Actions deploy above.
