# Lost host

When: a host's disk is gone, it was compromised, or it's reinstalled on new
hardware or a new VPS, under the same name.

Before you start:

- The new machine, reachable at the same address as the old one: for bender
  and nibbler, the router's DHCP reservation in [new router](new-router.md).
- An SSH login with sudo on it, and `gh` logged in on your machine with admin
  access to the projects.
- The password manager's copy of the host's `/srv/tararchive/.env`, whose
  `BORG_PASSPHRASE` opens the host's archives and so every project's `.env`.
- Its backup targets running, in
  [tararchive](https://github.com/taradix/tararchive#readme)'s table.

## Steps

1. Follow steps 1 to 4 of [new server](new-server.md): security updates,
   Docker, the deploy user and the forced command. Skip its steps 5 and 6:
   the archive brings back the clones and the deploy keys.

2. If the host's public address changed, point its names at the new one in
   Hetzner's DNS console, since taramux's dynamic DNS only runs once taramux
   deploys, last.

3. Restore the host's files, as in tararchive's "Backing up the host": clone
   tararchive into `/srv/tararchive`, put its `.env` back, add a temporary key
   to the targets' `authorized_keys` in a tararchive pull request, trust the
   targets, and extract the latest archive into the host.

   tararchive deploys to morbo, nibbler, then bender, and a failed deploy
   cancels the ones after it. If the lost host comes before one of its
   targets, deploy that target by hand:

   ```sh
   cd /srv/tararchive && sudo -u deploy git pull --ff-only && sudo -u deploy make deploy
   ```

4. Give the deploy user its old uid, if the archive's differs, so it owns the
   restored files again, then restart sshd, which now has the old host keys:

   ```sh
   stat -c %u /srv/tararchive; id -u deploy
   sudo usermod -u <archive uid> deploy
   sudo systemctl restart ssh
   ```

   Your machine and GitHub's deploys then see the host key they knew.

5. Remove the temporary key's lines from the targets' `authorized_keys`, in
   another tararchive pull request.

6. Issue the first certificates and deploy the projects, as in steps 7 and 8
   of [new server](new-server.md). The certificates aren't in the archives.

7. Restore each project's data from its `local` repository, before the first
   nightly backup at `BORGMATIC_HOUR`, as in the project's README. Until
   then, `latest` on the targets is the last archive from before the loss.
   Later, pick that archive by name instead:

   ```sh
   docker compose exec borgmatic borgmatic list --repository local
   docker compose exec borgmatic borgmatic restore --repository local --archive <name>
   ```

   Pass `--repository local` to the README's commands too: the project's own
   `borgmatic-repository` volume is new, with only the empty archive its
   deploy made.

## Check

- `ssh <host>` connects without a host key warning.
- Each `server-deploy` run passes, and `docker compose ps` in `/srv/<project>`
  shows its services healthy.
- Each project shows its data from before the loss, like a recent wiki edit
  or list post.
- tarapulse shows the host with its `host` label, and no `TargetDown` or
  `BackupMissing` alert for it.
- The next morning, the projects' nightly backups reached both targets.
