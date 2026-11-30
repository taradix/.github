# taradix/.github

Shared CI for the taradix repositories.

## Actions

- `actions/setup-uv-env`: sets up Python, uv and the project's virtual environment.

  ```yaml
  - uses: taradix/.github/actions/setup-uv-env@v1
    with:
      extras: test
      working-directory: backend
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
      uses: taradix/.github/.github/workflows/renovate-approve.yml@v1
      secrets: inherit
  ```

- `server-deploy.yml`: pushes the `images` artifact (a `docker save` of the
  `ghcr.io/` images tagged with the commit SHA) to ghcr, then checks out the
  commit on the server over SSH and runs `make deploy`. Needs the caller's
  `SSH_HOST`, `SSH_USER`, `SSH_PRIVATE_KEY`, `SSH_PORT` and `WORK_DIR` secrets.
  On `workflow_dispatch`, it only redeploys the commit, whose images must
  already be in ghcr. Roll back with `git revert`.

  ```yaml
  server-deploy:
    needs: [backend-test]
    permissions:
      contents: read
      packages: write
    uses: taradix/.github/.github/workflows/server-deploy.yml@v1
    secrets: inherit
  ```

## Versioning

Callers pin a major tag (`@v1`). Compatible changes move the tag; breaking
changes get the next major tag, so each repository upgrades on its own time.
