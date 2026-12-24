# Restore drill

When: once a quarter, and after changing what a project backs up. Take turns
between the projects with backups, restoring from the offsite repository.

It proves what `BackupMissing` and the monthly checks don't: that the
password manager's passphrase opens the archives, that every chunk reads
back, and that the dumps load. The backups themselves are in
[tararchive](https://github.com/taradix/tararchive#readme).

Before you start: an SSH login with sudo on the project's host, which already
holds the passphrases, so the targets keep only ciphertext; the password
manager's copy of the host's tararchive `.env`; and a time outside
`BORGMATIC_HOUR`, 01:00 by default.

Never restore into the project's own database, or extract without
`--destination`: both overwrite production. That includes `borgmatic restore`
of a SQLite database, like tarameteo's, which writes back to its file.

## Steps

1. Check the password manager's copy of the host's `BORG_PASSPHRASE`. In
   `/srv/tararchive`, in bash, paste it when `read` waits, then find the
   project's `.env` in the latest host archive:

   ```sh
   read -rs BORG_PASSPHRASE && export BORG_PASSPHRASE
   docker compose run --rm -e BORG_PASSPHRASE borgmatic \
     borgmatic list --repository offsite --archive latest --find srv/<project>/.env
   unset BORG_PASSPHRASE
   ```

2. In `/srv/<project>`, check the date of the latest offsite archive, then
   read back every chunk of the repository, which takes longer the larger it
   is:

   ```sh
   docker compose exec borgmatic borgmatic list --repository offsite --last 1
   docker compose exec borgmatic borgmatic check --repository offsite --only data --force
   ```

3. Restore a Postgres project's databases into a throwaway server on its
   network, with the same major version as its `database` service, and as the
   `username` in its `borgmatic/config.yaml`. Create each database first,
   unless it's named after the user, which the image already creates, and any
   other role that owns objects, like taramid's `taramid`:

   ```sh
   docker run -d --rm --name drill-db --network <project>_default \
     -e POSTGRES_USER=<user> -e POSTGRES_PASSWORD=drill postgres:19-alpine
   docker exec drill-db createdb -U <user> <database>
   docker compose exec borgmatic borgmatic restore --repository offsite --archive latest \
     --hostname drill-db --username <user> --password drill
   ```

   Then run a query on recent rows, like a count or the latest date, on both
   the throwaway server and the project's database:

   ```sh
   docker exec drill-db psql -U <user> -d <database> -c '<query>'
   ```

   For other databases, extract the dumps instead and check them by hand:

   ```sh
   docker compose exec borgmatic mkdir -p /tmp/drill
   docker compose exec borgmatic borgmatic extract --repository offsite --archive latest \
     --path borgmatic --destination /tmp/drill
   ```

4. Extract a volume and count its files, next to the live volume's:

   ```sh
   docker compose exec borgmatic mkdir -p /tmp/drill
   docker compose exec borgmatic borgmatic extract --repository offsite --archive latest \
     --path backup/<volume> --destination /tmp/drill
   docker compose exec borgmatic sh -c \
     'find /tmp/drill/backup/<volume> -type f | wc -l; find /backup/<volume> -type f | wc -l'
   ```

5. Delete the decrypted copies, with the throwaway server's volume:

   ```sh
   docker rm -fv drill-db
   docker compose exec borgmatic rm -rf /tmp/drill
   ```

## Check

- Step 1 lists `srv/<project>/.env`. A wrong passphrase fails instead.
- `check` ends without errors.
- The queries agree, apart from rows written since the backup.
- The volume's counts are close, apart from files changed since the backup.
- An issue in tararchive, titled "Restore drill: <project>, <date>", records
  how long the check took, the queries' results and anything that failed. It
  closes once that's fixed.
