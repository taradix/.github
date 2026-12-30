# New repository

When: starting a taradix project, or checking that an existing one is set up
like the others.

Before you start: `gh` logged in with admin access to the organization, and
the project's name, like `taramdj`, and the hosts it deploys to.

## Steps

1. Create the repository, without a wiki or projects, deleting branches once
   merged:

   ```sh
   gh repo create taradix/<project> --public
   gh repo edit taradix/<project> --enable-wiki=false --enable-projects=false \
     --delete-branch-on-merge
   ```

   The organization's security configuration and `SECURITY.md` apply on their
   own ([new organization](new-org.md)).

2. Add the shared files, with an existing project as the example:

   - `.github/CODEOWNERS`.
   - `.github/renovate.json`, extending `github>taradix/.github`, and
     `.github/workflows/renovate.yaml`, which calls `renovate-approve.yml`.
     A fork keeps it at the root, as `renovate.json`, where Renovate looks
     first.
   - `.github/workflows/test.yml`, which builds, tests and pushes the
     images, then on main promotes them and calls the project's
     `server-deploy.yml`, which can also run by hand; and
     `.github/workflows/cleanup-images.yml`. Their jobs are in the
     [README](../../README.md).
   - `.python-version`, `.nvmrc` or `go.mod`, and a `Makefile` with `setup`,
     `check`, `test` and, if it deploys, `deploy`, as in
     [CONTRIBUTING](../CONTRIBUTING.md). A Go project uses `go` instead.

3. Once `test.yml` has run on a pull request, protect `main`: no deletion,
   no force push, changes through pull requests approved by a code owner,
   and the jobs that run on pull requests passing. Name those jobs in
   `contexts`, like taramdj's `check`, `backend-test` and `frontend-test`:

   ```sh
   gh api -X POST repos/taradix/<project>/rulesets --input - <<'EOF'
   {
     "name": "main",
     "target": "branch",
     "enforcement": "active",
     "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": []}},
     "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}],
     "rules": [
       {"type": "deletion"},
       {"type": "non_fast_forward"},
       {"type": "pull_request", "parameters": {
         "required_approving_review_count": 1,
         "require_code_owner_review": true,
         "dismiss_stale_reviews_on_push": false,
         "require_last_push_approval": false,
         "required_review_thread_resolution": false}},
       {"type": "required_status_checks", "parameters": {
         "strict_required_status_checks_policy": false,
         "required_status_checks": [
           {"context": "check", "integration_id": 15368},
           {"context": "backend-test", "integration_id": 15368}]}}
     ]
   }
   EOF
   ```

   Actor 5 is the repository admin role, which can merge without waiting.
   Require each job of a matrix by name, like taralog's `test (3.12)`, not
   only a job that `needs` it, since a skipped job counts as passing. When
   the matrix changes, update the names, or its pull requests wait for
   checks that never come.

4. After the first push to main, make each of its images public, under the
   package's settings, Danger Zone, so the hosts can pull them without
   logging in.

5. For each host, clone the project into `/srv/<project>` and give it a
   deploy key, as in steps 5 and 6 of [new server](new-server.md).

6. If it serves the web, route it through taramux
   ([ADR 1](../adr/0001-taramux-owns-the-web-ports.md)): its name in the
   `$acme_upstream` map of `nginx/conf.d/default.conf` and the SNI map of
   `nginx/nginx.conf`, and its network in the host's `compose.<host>.yml`.
   Include [taracert](https://github.com/taradix/taracert) for its
   certificates, and issue its first one before its first deploy, as in
   [taracert](https://github.com/taradix/taracert#first-certificate) on a
   host where taramux already holds port 80.

7. Monitor it:

   - A `healthcheck` for each long-running service in `compose.yml`.
   - If it has its own metrics, a Prometheus with its alerts in
     `prometheus/rules/` and their tests in `prometheus/tests/`, which set
     the `summary`, `description` and `severity` labels
     ([ADR 3](../adr/0003-projects-own-their-alerts.md)). taraprobe then
     federates it: its network in taraprobe's `compose.<host>.yml`, and a
     `federate-<project>` job in `prometheus/<host>/federate.yml`.
   - Its URL in tarapulse's `blackbox-http` targets, in
     `prometheus/prometheus.yml`, and on the status page, in
     `backend/tarapulse/api.py`.

8. If it keeps data, back it up with tararchive, as in its README's
   "Adding a project".

## Check

- The settings print `false`, `false` and `true`:

  ```sh
  gh api repos/taradix/<project> -q '.has_wiki, .has_projects, .delete_branch_on_merge'
  ```

- `main` has the four rules, with the checks listed:

  ```sh
  gh api repos/taradix/<project>/rules/branches/main -q '.[] | .type, .parameters.required_status_checks'
  ```

- A pull request shows the required checks, and Renovate opens its
  dependency dashboard issue.
- Its images are public:

  ```sh
  gh api 'orgs/taradix/packages?package_type=container' \
    -q '.[] | select(.repository.name == "<project>") | "\(.name) \(.visibility)"'
  ```

- The first `server-deploy` run passes, `docker compose ps` on each host
  shows its services healthy, and tarapulse shows its URL up.
- If it keeps data, its first nightly backup shows up without
  `BackupMissing` firing.
