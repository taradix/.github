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
      promote: true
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

- `build-images.yml`: builds the images of the compose services with a
  `build` section in `compose.yml`, and pushes them to ghcr tagged with the
  commit SHA. Jobs that need the images, like integration tests with
  `IMAGE_TAG` set to the SHA, depend on it, so production runs the images
  that were tested.

  ```yaml
  images:
    permissions:
      contents: read
      packages: write
    uses: taradix/.github/.github/workflows/build-images.yml@<sha> # v2
  ```

  Each image's layers are cached at `<image>:buildcache` in ghcr, so a run
  only rebuilds and pushes the layers that changed.

  The images get the architecture of the runner. For an ARM64 server, build
  on an ARM64 runner instead of `ubuntu-latest`:

  ```yaml
    with:
      runs-on: ubuntu-24.04-arm
  ```

- `promote-images.yml`: for images `build-images` pushed with a `tag` other
  than the commit SHA, like `<sha>-candidate`, it runs after the tests. When
  `promote` is true, it also tags each image with the commit SHA, the tag
  `server-deploy` uses. Then it removes the `from` tags, deleting the images
  that weren't promoted, so ghcr only keeps tested images. It does nothing
  when `from` is the commit SHA.

  ```yaml
  images:
    uses: taradix/.github/.github/workflows/build-images.yml@<sha> # v2
    with:
      tag: ${{ github.sha }}-candidate

  backend-test:
    needs: images
    env:
      IMAGE_TAG: ${{ needs.images.outputs.tag }}

  promote:
    if: always()
    needs: [images, backend-test]
    permissions:
      contents: read
      packages: write
    uses: taradix/.github/.github/workflows/promote-images.yml@<sha> # v2
    with:
      from: ${{ needs.images.outputs.tag }}
      promote: ${{ github.event_name == 'push' && !contains(needs.*.result, 'failure') && !contains(needs.*.result, 'cancelled') }}
  ```

- `server-deploy.yml`: checks out the commit on the server over SSH and runs
  `make deploy`, which pulls its images. Needs the caller's `SSH_HOST`,
  `SSH_USER`, `SSH_PRIVATE_KEY`, `SSH_PORT` and `WORK_DIR` secrets. Call it
  after the tests pass; on `workflow_dispatch`, it redeploys the branch head.
  Roll back with `git revert`.

  ```yaml
  server-deploy:
    needs: [images, backend-test]
    uses: taradix/.github/.github/workflows/server-deploy.yml@<sha> # v2
    secrets: inherit
  ```

- `cleanup-images.yml`: deletes the images `build-images` pushed that are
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

## Versioning

Compatible changes move the major tag (`v1`); breaking changes get the next
one (`v2`). Callers pin the commit of the tag, with the tag in a comment, so
their deploys only change with a commit of theirs and an old commit
redeploys with the workflow it had. Renovate (`config:recommended`) updates
the pin when the tag moves, and proposes the next major tag.
