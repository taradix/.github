# taradix/.github

Shared CI for the taradix repositories.

## Actions

- `actions/setup-uv-env`: sets up Python, uv and the project's virtual environment.

  ```yaml
  - uses: taradix/.github/actions/setup-uv-env@5e04b19f303bedc24fb8963d3b1710872d38ee9d # v1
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
      uses: taradix/.github/.github/workflows/renovate-approve.yml@5e04b19f303bedc24fb8963d3b1710872d38ee9d # v1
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
    uses: taradix/.github/.github/workflows/server-deploy.yml@5e04b19f303bedc24fb8963d3b1710872d38ee9d # v1
    secrets: inherit
  ```

## Versioning

Compatible changes move the major tag (`v1`); breaking changes get the next
one (`v2`). Callers pin the commit of the tag, with the tag in a comment, so
their deploys only change with a commit of theirs and an old commit
redeploys with the workflow it had. Renovate (`config:recommended`) updates
the pin when the tag moves, and proposes the next major tag.
