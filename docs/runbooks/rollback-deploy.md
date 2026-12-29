# Rollback deploy

When: a deploy broke a project, and fixing forward would take longer than
going back to the last commit that worked.

Before you start:

- The commit that broke it and the last good one, from the project's merged
  pull requests or its `test` runs on main.
- `gh` logged in on your machine with write access to the project, and
  `ssh <host>` with sudo, for the database steps.

A deploy checks out the whole commit on the host, through
`scripts/deploy`, so going back restores its compose files and config as well
as its images. It doesn't restore the data: see step 2.

## Steps

1. Revert the bad commit in a pull request, so the next merge doesn't deploy
   it again. Renovate's automerges count. Merge it once step 2 is done, or
   right away if step 2 doesn't apply:

   ```sh
   git revert <bad sha>
   ```

   Once its `test` run passes, main deploys the revert like any other commit.

2. If the bad commit changed a project's data, downgrade it now, before
   either the revert or step 3 deploys, while the bad commit's code, the only
   code that knows how, is still deployed:

   - A new alembic migration, in taramail, tarameteo or taramid, which run
     `alembic upgrade head` when `api` starts. The old code doesn't know the
     new revision, so its `api` won't start. Undo each migration the bad
     commit added, with `run`, which works even when `api` keeps restarting:

     ```sh
     git diff --stat <good sha> <bad sha> -- backend/alembic/versions
     cd /srv/<project> && sudo -u deploy docker compose run --rm api alembic downgrade -1
     ```

   - A database image's major version, like MariaDB's, which upgrades its
     files in place. They can't go back: restore the database from the last
     archive before the deploy instead, as in
     [restore drill](restore-drill.md), but into the project.

3. To go back without waiting for the revert's tests, re-run the last good
   commit's deploy, which deploys that run's commit again. In the project's
   `test` run for the good commit, re-run each `server-deploy` job, one per
   host, in the order of the matrix in the project's `server-deploy.yml`, which
   `gh run view` doesn't follow. `--job` takes the `databaseId` that
   `gh run view` lists, not the number in the job's URL:

   ```sh
   gh run list --repo taradix/<project> --workflow test --branch main --commit <good sha>
   gh run view <run id> --repo taradix/<project> --json jobs --jq '.jobs[] | "\(.databaseId) \(.name)"'
   gh run rerun <run id> --repo taradix/<project> --job <databaseId>
   ```

   GitHub only re-runs runs from the last 30 days, and `cleanup-images`
   keeps a commit's images for at least 30 days, so this works for commits up
   to a month old. Past that, wait for the revert.

## Check

- The `server-deploy` jobs pass, and `docker compose ps` in `/srv/<project>`
  shows its services healthy.
- On the host, `git -C /srv/<project> rev-parse HEAD` is the good commit, or
  the revert once it deploys.
- The alert that caught the breakage clears in tarapulse.
- The revert's own deploy, later, passes too.
