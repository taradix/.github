# New organization

When: creating the taradix organization again, or checking that its settings
haven't drifted.

Before you start: an owner login with two-factor authentication, and `gh`
logged in with the `admin:org` scope:

```sh
gh auth refresh -h github.com -s admin:org
```

## Steps

1. Keep a way back in if the owner's account is lost: add a second owner,
   or store the owner's 2FA recovery codes offline.

2. Require two-factor authentication for everyone, under Settings,
   Authentication security. GitHub removes members and outside collaborators
   who don't have it, so check them first:

   ```sh
   gh api 'orgs/taradix/members?filter=2fa_disabled' -q '.[].login'
   gh api 'orgs/taradix/outside_collaborators?filter=2fa_disabled' -q '.[].login'
   ```

3. Give members read access to the repositories by default:

   ```sh
   gh api -X PATCH orgs/taradix -f default_repository_permission=read
   ```

4. Make the workflows' `GITHUB_TOKEN` read-only unless a job asks for more,
   without the right to approve pull requests, and require approval before
   running workflows from any outside contributor's pull request:

   ```sh
   gh api -X PUT orgs/taradix/actions/permissions/workflow \
     -f default_workflow_permissions=read -F can_approve_pull_request_reviews=false
   gh api -X PUT orgs/taradix/actions/permissions/fork-pr-contributor-approval \
     -f approval_policy=all_external_contributors
   ```

5. Turn on secret scanning, push protection, Dependabot alerts, CodeQL and
   private vulnerability reporting, with the "GitHub recommended" code
   security configuration, on every repository and by default on new ones:

   ```sh
   id=$(gh api orgs/taradix/code-security/configurations \
     -q '.[] | select(.name == "GitHub recommended") | .id')
   gh api -X POST orgs/taradix/code-security/configurations/$id/attach -f scope=all
   gh api -X PUT orgs/taradix/code-security/configurations/$id/defaults \
     -f default_for_new_repos=all
   ```

   It leaves Dependabot security updates off: Renovate opens the update pull
   requests.

6. Install the [Renovate](https://github.com/apps/renovate) app on all
   repositories.

7. Store the `CODEOWNER_TOKEN` organization secret, which
   `renovate-approve.yml` uses to approve Renovate's pull requests: a
   fine-grained token of a code owner, for all taradix repositories, with
   read and write access to pull requests.

   ```sh
   gh secret set CODEOWNER_TOKEN --org taradix --visibility all
   ```

## Check

- Nobody shows up without 2FA, and the organization requires it:

  ```sh
  gh api orgs/taradix -q '{two_factor_requirement_enabled, default_repository_permission}'
  ```

  prints `true` and `read`.

- The workflow settings print `read`, `false` and `all_external_contributors`:

  ```sh
  gh api orgs/taradix/actions/permissions/workflow
  gh api orgs/taradix/actions/permissions/fork-pr-contributor-approval
  ```

- Every repository has the configuration `attached`:

  ```sh
  id=$(gh api orgs/taradix/code-security/configurations \
    -q '.[] | select(.name == "GitHub recommended") | .id')
  gh api --paginate orgs/taradix/code-security/configurations/$id/repositories \
    -q '.[] | "\(.repository.name) \(.status)"'
  ```

- The Renovate app lists all repositories:

  ```sh
  gh api orgs/taradix/installations \
    -q '.installations[] | select(.app_slug == "renovate") | .repository_selection'
  ```

  prints `all`.

- Open alerts are triaged, at
  [the organization's security overview](https://github.com/organizations/taradix/security).
