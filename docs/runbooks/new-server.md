# New server

When: before deploying the first taradix project on a host.

Before you start: an SSH login with sudo on the host, and `gh` logged in on
your machine with admin access to the projects.

## Steps

1. Install security updates automatically, and answer yes:

   ```sh
   sudo apt install unattended-upgrades
   sudo dpkg-reconfigure -plow unattended-upgrades
   ```

2. Install Docker Engine with the compose plugin, from
   [docs.docker.com/engine/install](https://docs.docker.com/engine/install/),
   then git and make:

   ```sh
   sudo apt install git make
   ```

3. Create the deploy user, with a real shell because sshd runs the forced
   command through it, and let it run Docker:

   ```sh
   sudo useradd --create-home --shell /bin/sh --groups docker deploy
   sudo -u deploy install -d -m 700 ~deploy/.ssh
   sudo -u deploy install -m 600 /dev/null ~deploy/.ssh/authorized_keys
   ```

4. Install the forced command, owned by root, from this repository:

   ```sh
   sudo install -o root -g root -m 755 scripts/deploy /usr/local/bin/deploy
   ```

5. For each project, clone it into `/srv`, owned by the deploy user:

   ```sh
   sudo install -d -o deploy -g deploy /srv/<project>
   sudo -u deploy git clone --recurse-submodules https://github.com/taradix/<project> /srv/<project>
   ```

6. For each project, from a checkout of this repository on your machine, give
   it its own deploy key, restricted to its directory, and store the key and
   the host in the project's environment named after the host:

   ```sh
   scripts/setup-deploy-env <project> <env> <ssh-host> [ssh-port]
   ```

   `<ssh-host>` becomes the `SSH_HOST` secret, so use the name GitHub's
   runners reach, not an alias from your `~/.ssh/config`. Run it again to
   replace the key.

7. Deploy taramux first: the projects behind it need it to get their
   certificates ([ADR 1](../adr/0001-taramux-owns-the-web-ports.md)). Then
   taraprobe ([ADR 2](../adr/0002-a-probe-per-host.md)), then the other
   projects. Run each project's `server-deploy` workflow by hand.

## Check

- `sudo unattended-upgrade --dry-run` ends without errors.
- Each `server-deploy` run passes, and `docker compose ps` in `/srv/<project>`
  shows its services healthy.
- The host shows up in tarapulse with its `host` label.
