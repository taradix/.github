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
     commit added, with `run`, which works even when `api` keeps restarting.
     `taracompose` runs the checked-out bad commit's image, as `make deploy`
     does, since only it has the downgrade:

     ```sh
     git diff --stat <good sha> <bad sha> -- backend/alembic/versions
     cd /srv/<project> && sudo -u deploy .bin/taracompose run --rm api alembic downgrade -1
     ```

   - A database image's major version, like MariaDB's, which upgrades its
     files in place. They can't go back: restore the database from the last
     archive before the deploy instead, as in
     [restore drill](restore-drill.md), but into the project.

3. To go back without waiting for the revert's tests, deploy the last good
   commit with a manual run of the project's `server-deploy`. It deploys every
   host in the order of its matrix, and nothing else. Re-running the good
   commit's old `test` run wouldn't work: its deploy moves forward to main's
   newest commit, and it re-runs the jobs that follow a deploy, like
   tarameteo's firmware release, which stations install even when it's
   older.

   ```sh
   gh workflow run server-deploy --repo taradix/<project> -f sha=<good sha>
   gh run watch --repo taradix/<project>
   ```

   `gh run watch` asks which run to follow. The deploy refuses a commit that
   isn't on main. `cleanup-images` keeps a commit's images for at least 30
   days; past that, the deploy fails pulling them, and you wait for the
   revert.

## Check

- The `server-deploy` jobs pass, and `docker compose ps` in `/srv/<project>`
  shows its services healthy.
- On the host, `git -C /srv/<project> rev-parse HEAD` is the good commit, or
  the revert once it deploys.
- The alert that caught the breakage clears in tarapulse.
- The revert's own deploy, later, passes too.
