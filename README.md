# taradix/.github

Shared CI for the taradix repositories.

## Actions

- `actions/setup-uv-env`: sets up Python, uv and the project's virtual environment.
  Without `python-version`, it uses the `.python-version` file at the
  repository root, which uv also finds from any subdirectory, so CI and local
  environments get the same Python.

  ```yaml
  - uses: taradix/.github/actions/setup-uv-env@<sha> # v2
    with:
      extras: test
      working-directory: backend
  ```

- `actions/build-images` and `actions/push-images`: build the images of the
  compose services with a `build` section in `compose.yml` into the runner's
  Docker, tagged `IMAGE_TAG`, then push those same images. Used in the job
  that tests them, with `IMAGE_TAG` set to `<sha>-candidate`, so the tests run
  the images that get pushed. On main, `promote-images` then tags them with
  the commit SHA once every job passed, and `server-deploy` needs it.

  ```yaml
  backend-test:
    permissions:
      contents: read
      packages: write
    env:
      IMAGE_TAG: ${{ github.sha }}-candidate
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: true
      - uses: taradix/.github/actions/build-images@<sha> # v2
      - run: make test
      - uses: taradix/.github/actions/push-images@<sha> # v2
        if: github.event_name == 'push'

  promote:
    if: github.event_name == 'push'
    needs: [check, backend-test, frontend-test]
    permissions:
      contents: read
      packages: write
    uses: taradix/.github/.github/workflows/promote-images.yml@<sha> # v2
    with:
      from: ${{ github.sha }}-candidate
  ```

  For a job whose tests don't run the images, `output` skips loading them,
  which takes minutes for large images: `cacheonly` on pull requests only
  checks that they build, and `registry` on main pushes them as candidates.

  ```yaml
  images:
    env:
      IMAGE_TAG: ${{ github.sha }}-candidate
    steps:
      - uses: actions/checkout@v7
        with:
          submodules: true
      - uses: taradix/.github/actions/build-images@<sha> # v2
        with:
          output: ${{ github.event_name == 'push' && 'registry' || 'cacheonly' }}
  ```

  The images get the architecture of the runner: for an ARM64 server, run
  the job on `ubuntu-26.04-arm`.

  Pull requests push nothing but the `<image>:buildcache` layers. When a job
  fails on main, the candidates stay, so "Re-run failed jobs" works: a
  re-run of the test job pushes them again, and any other job finds them.
  `cleanup-images` deletes the ones left after 30 days, the window in which
  GitHub allows re-runs.

## Reusable workflows

- `renovate-approve.yml`: approves Renovate's pull requests, with the caller's
  `CODEOWNER_TOKEN` secret.

  ```yaml
  on:
    pull_request:
      types: [opened, synchronize, reopened]
  jobs:
    auto-approve:
      uses: taradix/.github/.github/workflows/renovate-approve.yml@<sha> # v2
      secrets: inherit
  ```

- `promote-images.yml`: gives the `<sha>-candidate` images the commit SHA,
  the tag `server-deploy` uses, then removes the `-candidate` tags. Run it on
  main once every job passed, as in the `actions/build-images` example above.

- `server-deploy.yml`: checks out the commit on the server over SSH and runs
  `make deploy`, which pulls its images. Needs the caller's `SSH_HOST`,
  `SSH_USER`, `SSH_PRIVATE_KEY`, `SSH_PORT` and `WORK_DIR` secrets. Call it
  after the tests pass; on `workflow_dispatch`, it redeploys the branch head.
  Roll back with `git revert`.

  ```yaml
  server-deploy:
    needs: promote
    uses: taradix/.github/.github/workflows/server-deploy.yml@<sha> # v2
    secrets: inherit
  ```

- `cleanup-images.yml`: deletes the images `actions/push-images` pushed that are
  older than 30 days, keeping `buildcache` and the 10 newest tagged images.
  Untagged versions go too, but not the platform and attestation children of
  kept images. Run it on a schedule:

  ```yaml
  on:
    schedule:
      - cron: "0 6 * * 1"
    workflow_dispatch:
  jobs:
    cleanup:
      permissions:
        contents: read
        packages: write
      uses: taradix/.github/.github/workflows/cleanup-images.yml@<sha> # v2
  ```

  `GITHUB_TOKEN` can only delete versions of packages that give the
  repository the Admin role, under the package's Manage Actions access.

## Renovate presets

- `renovate/stateful-images.json`: Renovate still opens the PRs for updates
  that can migrate or reset persistent data (majors of databases and other
  stateful images, and minors of MediaWiki and Mailman), but leaves them for
  a person to merge. Extend it after `config:recommended`:

  ```json
  "extends": [
    "config:recommended",
    "github>taradix/.github//renovate/stateful-images"
  ]
  ```

## Versioning

Compatible changes move the major tag (`v1`); breaking changes get the next
one (`v2`). Callers pin the commit of the tag, with the tag in a comment, so
their deploys only change with a commit of theirs and an old commit
redeploys with the workflow it had. Renovate (`config:recommended`) updates
the pin when the tag moves, and proposes the next major tag.
