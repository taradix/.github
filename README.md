# taradix/.github

Shared CI, Renovate preset and docs for the taradix repositories. The docs
are in `docs/`, linked from the organization profile, `profile/README.md`.

## Actions

- `actions/setup-uv-env`: sets up Python, uv and the project's virtual environment.
  Without `python-version`, it uses the `.python-version` file at the
  repository root, which uv also finds from any subdirectory, so CI and local
  environments get the same Python.

  ```yaml
  - uses: taradix/.github/actions/setup-uv-env@<sha> # vN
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
      - uses: taradix/.github/actions/build-images@<sha> # vN
      - run: make test
      - uses: taradix/.github/actions/push-images@<sha> # vN
        if: github.event_name == 'push'

  promote:
    if: github.event_name == 'push'
    needs: [check, backend-test, frontend-test]
    permissions:
      contents: read
      packages: write
    uses: taradix/.github/.github/workflows/promote-images.yml@<sha> # vN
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
      - uses: taradix/.github/actions/build-images@<sha> # vN
        with:
          output: ${{ github.event_name == 'push' && 'registry' || 'cacheonly' }}
  ```

  The images get the architecture of the runner: for an ARM64 server, run
  the job on `ubuntu-26.04-arm`. For servers of both, `platforms` builds
  each image for all of them, like `linux/amd64,linux/arm64`, with `output`
  `registry` or `cacheonly`. The runner emulates no other architecture, so
  this suits images whose Dockerfile has no `RUN` step, like one that adds
  files to a multi-platform base.

  Pull requests push nothing but the `<image>:buildcache` layers. When a job
  fails on main, the candidates stay, so "Re-run failed jobs" works: a
  re-run of the test job pushes them again, and any other job finds them.
  `cleanup-images` deletes the ones left after 30 days, the window in which
  GitHub allows re-runs.

- `actions/scan-images`: fails when an image `build-images` built has a
  fixable high or critical CVE, so it never reaches `promote`. It scans the
  images in the runner's Docker, or in ghcr for `output: registry`, so a job
  with `cacheonly` on pull requests runs it only on main. Kernel headers
  (`linux-libc-dev`) are ignored, like in `security-scan.yml`. A fix that
  upstream allows but a dependency doesn't, goes in the repository's
  `.trivyignore.yaml`, with the reason and an `expired_at`, after which the
  finding fails again:

  ```yaml
  - uses: taradix/.github/actions/build-images@<sha> # vN
  - uses: taradix/.github/actions/scan-images@<sha> # vN
  - run: make test
  ```

  ```yaml
  vulnerabilities:
    - id: CVE-2026-114613
      statement: borg 1.4.5 requires msgpack <=1.2.1, until borg 1.4.6.
      expired_at: 2027-03-31
  ```

## Reusable workflows

- `renovate-approve.yml`: approves Renovate's pull requests, with the caller's
  `CODEOWNER_TOKEN` secret.

  ```yaml
  on:
    pull_request:
      types: [opened, synchronize, reopened]
  jobs:
    auto-approve:
      uses: taradix/.github/.github/workflows/renovate-approve.yml@<sha> # vN
      secrets: inherit
  ```

- `promote-images.yml`: gives the `<sha>-candidate` images the commit SHA,
  the tag `server-deploy` uses, then removes the `-candidate` tags. Run it on
  main once every job passed, as in the `actions/build-images` example above.

- `server-deploy.yml`: sends the commit SHA over SSH to the key's forced
  command, `scripts/deploy`, which checks it out in the project's directory
  and runs `make deploy`, which pulls its images. Deploys on one host take
  turns, holding `/tmp/deploy.lock`. Needs the `SSH_HOST`, `SSH_USER`,
  `SSH_PRIVATE_KEY` and `SSH_PORT` secrets in the `environment` it's given,
  named after the host and restricted to `main`. Call it
  after the tests pass. Runs on main can end in any order, so instead of the
  run's commit it deploys main's newest commit whose deploy job to that host
  exists, once the jobs it needs passed, and failed on no host. A burst of
  merges then ends on main's head. Roll back with `git revert`; given a `sha`
  on main, it deploys exactly that commit, so a good commit can go back out
  while the revert's tests run, without the jobs that follow a deploy.

  ```yaml
  server-deploy:
    needs: promote
    uses: taradix/.github/.github/workflows/server-deploy.yml@<sha> # vN
    with:
      environment: mx
    secrets: inherit
  ```

  For several hosts, run it in a matrix with `max-parallel: 1` and
  `environment: ${{ matrix.host }}`.

  To deploy a given commit from the Actions tab or
  `gh workflow run server-deploy -f sha=<sha>`, call it from the project's
  `server-deploy.yml` with a `workflow_dispatch` input:

  ```yaml
  on:
    workflow_call:
    workflow_dispatch:
      inputs:
        sha:
          description: Commit on main to deploy, the branch head when empty.
          type: string
  jobs:
    server-deploy:
      uses: taradix/.github/.github/workflows/server-deploy.yml@<sha> # vN
      with:
        environment: mx
        sha: ${{ inputs.sha }}
      secrets: inherit
  ```

  To set up the server, follow the
  [new server runbook](docs/runbooks/new-server.md).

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
      uses: taradix/.github/.github/workflows/cleanup-images.yml@<sha> # vN
  ```

  `GITHUB_TOKEN` can only delete versions of packages that give the
  repository the Admin role, under the package's Manage Actions access.

- `security-scan.yml`: scans with Trivy, for fixable high and critical CVEs,
  the images of `compose.yml` and of each file matching the `overrides` glob,
  `compose.*.yml` by default, merged over it. Built images are scanned at the
  newest commit on main that has promoted images, and pushes scan only those,
  leaving the other images to the schedule. zizmor scans the workflows.
  Kernel headers (`linux-libc-dev`) are ignored, since containers run on
  their host's kernel. The findings go to the Security tab, without failing
  the run. Its own Trivy analyses, categories under `security-scan/trivy/`, of
  images the compose files no longer run are deleted with their alerts, once
  every scan succeeded and only from the branch's head.
  Run it weekly, at a different time in each repository, and after `promote`
  on main:

  ```yaml
  on:
    schedule:
      - cron: "0 7 * * 1"
    workflow_dispatch:
  jobs:
    security-scan:
      permissions:
        contents: read
        security-events: write
      uses: taradix/.github/.github/workflows/security-scan.yml@<sha> # vN
  ```

## Renovate preset

`default.json` is the Renovate config the taradix repositories share:
`config:recommended`, image digests pinned with `docker:pinDigests`, automerge
of squashed pull requests once the checks pass, except major upgrades, which
wait for a review, releases 3 days old, so a compromised one is likely
pulled before it merges, except security fixes, taradix's own releases and
images, and updates without a release timestamp, like most image digests,
rebased only on conflicts
since the rulesets don't require up-to-date branches, git submodules, lock file
maintenance, the `# renovate:` comments on `*_VERSION :=` lines of Makefiles
(taracompose), and the typescript, eslint, python and node groups, with
TypeScript held below 7 until typescript-eslint supports it. Each repository
extends it in `.github/renovate.json` and adds only its own rules:

```json
{
  "$schema": "https://docs.renovatebot.com/renovate-schema.json",
  "extends": ["github>taradix/.github"]
}
```

Renovate reads the preset from main, so a merged change applies to every
repository on its next run, without a tag.

## Versioning

Compatible changes move the major tag (`v1`); breaking changes get the next
one (`v2`). Callers pin the commit of the tag, with the tag in a comment, so
their deploys only change with a commit of theirs and an old commit
redeploys with the workflow it had. Renovate (`config:recommended`) updates
the pin when the tag moves, and proposes the next major tag.

## Development

`make check` lints the workflows with actionlint and shellcheck, the scripts
with shellcheck, and the tests with ruff, deptry and mypy. `make test` runs
the workflows' shell steps and `scripts/deploy` against fixtures, which needs
Docker and jq.
