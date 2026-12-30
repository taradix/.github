# Rotate secrets

When: a secret leaked or might have, like in a log, a screenshot or on a lost
laptop; someone who knew it left; or it's about to expire.

Before you start:

- `gh` logged in on your machine with admin access to the projects, and
  `ssh <host>` with sudo.
- The password manager, which holds tararchive's `.env` for each host. The
  projects' `.env` files are in tararchive's archives, so they need no other
  copy.
- A new value, unless its provider makes one:

  ```sh
  openssl rand -hex 32
  ```

Never paste a secret into an issue, a pull request or a chat.

## Steps

1. Find the secret in the [inventory](#inventory): where it lives, its other
   copies, and how to rotate it. Follow its section below, if it has one.

2. Make the new value at its source: the provider's console, the service
   that checks it, or `openssl`.

3. Update every copy. A GitHub secret, with `--env` for one in an
   environment:

   ```sh
   gh secret set <name> --repo taradix/<project> [--env <environment>]
   ```

   Without `--body`, it asks for the value in a terminal, and otherwise reads
   it from its input: pipe a file or command into it there, since an empty
   input sets an empty secret.

   A host's `.env`, then deploy the project to apply it:

   ```sh
   sudoedit -u deploy /srv/<project>/.env
   cd /srv/<project> && sudo -u deploy make deploy
   ```

4. Check that what uses it still works, then revoke the old value at its
   source.

## Inventory

GitHub secrets:

| Secret | Where | Other copies | Rotate |
|---|---|---|---|
| `SSH_HOST`, `SSH_PORT`, `SSH_PRIVATE_KEY`, `SSH_USER` | each project's host environments | the host's `~deploy/.ssh/authorized_keys` | [`scripts/setup-deploy-env`](../../scripts/setup-deploy-env) `<project> <env> <ssh-host> [ssh-port]`, which replaces both |
| `CODEOWNER_TOKEN` | the organization | | a new token, as in step 7 of [new org](new-org.md), before the old one expires |
| `TELEGRAM_BOT_TOKEN` | the organization, for `security-scan` | the hosts' `TELEGRAM_BOT_TOKEN`, when they share the bot | BotFather's `/revoke`, then `gh secret set TELEGRAM_BOT_TOKEN --org taradix --visibility all` and every `.env` with it |
| `PYPI_TOKEN` | taralog, taraqueue | | a new token scoped to the project on PyPI |
| `FIRMWARE_SIGNING_KEY` | tarameteo's `firmware-release` environment | the public key in every station | [firmware signing key](#tarameteos-firmware-signing-key) |
| `FIRMWARE_TOKEN` | tarameteo's `firmware-release` environment | tarameteo's `.env` on bender | the `.env` first, then the secret |
| `ANDROID_KEYSTORE`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` | tarameteo's `android-release` environment | | [Android keys](#tarameteos-android-keys) |
| `MAPS_API_KEY` | tarameteo's `android-release` environment | every installed app | [Android keys](#tarameteos-android-keys) |
| `PLAY_SERVICE_ACCOUNT_JSON` | tarameteo's `android-release` environment | | a new key on the service account in Google Cloud |

Hosts' `.env` files, on bender unless noted:

| Secret | Project | Other copies | Rotate |
|---|---|---|---|
| `BORG_PASSPHRASE` | each project with borgmatic, and tararchive on every host | its repositories' keys | [borg passphrases](#borg-passphrases) |
| `DBPASS`, `DBROOT`, `POSTGRES_PASSWORD`, `KEYCLOAK_DB_PASSWORD`, `INFLUX_PASSWORD`, `INFLUX_TOKEN` | taralists, taramail, tarawiki, taramid, tarameteo | the database | [database passwords](#database-passwords) |
| `GRAFANA_CLIENT_SECRET`, `LISTS_CLIENT_SECRET`, `MAIL_CLIENT_SECRET`, `WIKI_CLIENT_SECRET` | taramid | the client's `.env`: tarapulse, taralists, taramail's `OIDC_CLIENT_SECRET`, tarawiki | [client secrets](#oidc-client-secrets) |
| `KEYCLOAK_ADMIN_PASSWORD` | taramid | Keycloak's database | change it in Keycloak's admin console first |
| `TELEGRAM_BOT_TOKEN` | taramx on morbo, tarapulse | the other project's, when both page through the same bot, and the organization's | BotFather's `/revoke`, which ends the old token at once, then every `.env` with it |
| `PROBE_HTPASSWD` | taramux on morbo | tarapulse's `PROBE_PASSWORD` | the line from `docker run --rm httpd:alpine htpasswd -nbB probe <password>`, single-quoted, then `PROBE_PASSWORD` |
| `SMTP_PASSWORD`, `SUBMISSION_PASS`, `DMARC_IMAP_PASSWORD` | tarameteo and taramid, taramx on morbo, taramail | the mailbox in taramail | the mailbox's password first, with taramail's `PUT /api/mailboxes/<address>` and its `password` and `password2` |
| `FACTORY_TOKEN` | tarameteo | `PKI_API_TOKEN` where stations are provisioned | the `.env`, then the provisioning machine |
| `ALERT_SECRET` | tarameteo | the links in alert emails already sent | the `.env`; those links stop working, and the next alert emails carry new ones |
| `HETZNER_DNS_TOKEN` | taramux | | a new token in Hetzner's console, then check taramux's `dyndns` log |
| `FCM_CREDENTIALS` | tarameteo | | a new key on the Firebase service account, as base64 |
| `HF_TOKEN` | tarachat on nibbler | | a new token on Hugging Face |
| Other passwords and tokens in a project's `.env.example` | that project | | the `.env`; if the deploy doesn't take it, the service only read it once, like a database: change it inside the service too |

Push tokens aren't in the inventory: they belong to the app's installs
([ADR 5](../adr/0005-push-tokens-are-credentials.md)), and only their install
can replace them.

## Database passwords

Postgres, MariaDB and InfluxDB read their password variables only when they
create their volume. Changing the `.env` alone locks the project out of its
database, so change the password in the database first, then the `.env`, and
deploy at once.

- Postgres, with the user from the project's `.env`:

  ```sh
  cd /srv/<project> && sudo -u deploy docker compose exec database psql -U <user> -c "ALTER USER <user> PASSWORD '<new>'"
  ```

- MariaDB, in taramail:

  ```sh
  cd /srv/taramail && sudo -u deploy docker compose exec mysql mariadb -u root -p -e "ALTER USER '<user>'@'%' IDENTIFIED BY '<new>'"
  ```

  `-p` asks for the current `DBROOT`. For `DBROOT` itself, the user is
  `root`.

- InfluxDB, in tarameteo: `influx user password` for `INFLUX_PASSWORD`, and
  for `INFLUX_TOKEN`, a new operator token from `influx auth create` before
  deleting the old one with `influx auth delete`.

The commands land in the shell's history: clear it, or start them with a
space where `HISTCONTROL` ignores those.

## Borg passphrases

`BORG_PASSPHRASE` protects the key of each of the project's repositories:
`volume`, `local` and `offsite`. Change it in each, with the old passphrase
still in the running `borgmatic`:

```sh
sudo -iu deploy
cd /srv/<project>
read -rs BORG_NEW_PASSPHRASE && export BORG_NEW_PASSPHRASE
docker compose exec -e BORG_NEW_PASSPHRASE borgmatic borgmatic key change-passphrase --repository volume
docker compose exec -e BORG_NEW_PASSPHRASE borgmatic borgmatic key change-passphrase --repository local
docker compose exec -e BORG_NEW_PASSPHRASE borgmatic borgmatic key change-passphrase --repository offsite
```

Then put it in the `.env` and deploy before the night's backup, which fails
with the old one. For tararchive, update the password manager too: it's the
only copy outside the host.

## OIDC client secrets

taramid's keycloak-config-cli writes the clients' secrets into Keycloak from
taramid's `.env` at each deploy. Deploy taramid with the new secret, then the
client with its copy. In between, logins to that client fail, so do both
together.

## tarameteo's firmware signing key

Stations only install firmware signed by the key compiled into the firmware
they run. Moving to a new key takes a release signed with the old key that
carries the new public key, then a wait until every station runs it. A
station that misses that release can only be updated over USB.

1. Make the new pair offline, as in tarameteo's README, and back up its
   private key next to the old one.

2. Replace `firmware/firmware-signing.pub.pem` in a pull request. Once it
   merges, `firmware-release` creates the GitHub release, then stops before
   uploading: it signs with the old key, which doesn't match the new public
   key it checks.

3. Sign and upload that release's images by hand, with the old private key
   as `old.pem`, checking each signature against the old public key, as the
   workflow's last step does. `read` takes `FIRMWARE_TOKEN` from tarameteo's
   `.env` on bender:

   ```sh
   read -rs FIRMWARE_TOKEN
   version=<release version, after firmware-v>
   gh release download "firmware-v$version" --repo taradix/tarameteo --dir dist
   git show <commit before the pull request>:firmware/firmware-signing.pub.pem > old.pub.pem
   for image in dist/*.bin; do
     board=${image#dist/tarameteo-}; board=${board%-$version.bin}
     printf '%s %s %s %s' "$board" "$version" "$(stat -c %s "$image")" "$(sha256sum "$image" | cut -d' ' -f1)" > signed.txt
     openssl dgst -sha256 -sigopt rsa_padding_mode:pss -sigopt rsa_pss_saltlen:32 -sigopt rsa_mgf1_md:sha256 \
       -sign old.pem -out signature signed.txt
     openssl dgst -sha256 -sigopt rsa_padding_mode:pss -sigopt rsa_pss_saltlen:32 -sigopt rsa_mgf1_md:sha256 \
       -verify old.pub.pem -signature signature signed.txt
     curl --fail-with-body -sS -X PUT --data-binary "@$image" \
       -H "Authorization: Bearer $FIRMWARE_TOKEN" -H "Content-Type: application/octet-stream" \
       -H "X-Firmware-Signature: $(base64 -w0 signature)" \
       "https://meteo.taram.ca/api/firmware/$board/$version.bin"
   done
   ```

4. Wait until every station reports that version:

   ```sh
   api=https://meteo.taram.ca/api/sensors
   start=$(date -u -d '-1 day' +%Y-%m-%dT%H:%M:%SZ)
   for name in $(curl -s "$api?limit=200" | jq -r '.sensors[] | select(.kind == "timeseries") | .name'); do
     echo "$name $(curl -s "$api/$name/weather?start=$start" | jq -r 'map(select(.firmware)) | last | .firmware // "-"')"
   done
   ```

   Sources other than tarameteo's stations show `-`. A station whose
   readings carry `firmware_failed` with that version rejected it: find out
   why before going on.

5. Replace the secret with the new private key, so the next releases sign
   with it:

   ```sh
   gh secret set FIRMWARE_SIGNING_KEY --repo taradix/tarameteo --env firmware-release < new.pem
   ```

## tarameteo's Android keys

- The upload key, `ANDROID_KEYSTORE` and its passwords: Google Play signs the
  app with its own key, so ask for an upload key reset in the Play Console,
  then set the four secrets once Google accepts it. The APKs in GitHub
  releases are signed with the upload key, so a sideloaded app can't update
  to one signed by the new key: it has to be uninstalled first, which loses
  its alerts.

- `MAPS_API_KEY` is compiled into the app. Make the new key, restrict it to
  the app like the old one, and release the app with it. Delete the old key
  only once few installs still use it, since the map goes blank in those.

## Check

- Each project you deployed shows its services healthy in `docker compose
  ps`, and its users can log in.
- tarapulse shows no new alert, like `TargetDown` for the probe or a failed
  backup the next morning.
- The old value no longer works where you revoked it.
