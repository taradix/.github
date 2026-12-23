# New router

When: replacing or resetting the home router, a Google Wifi set up in the
Google Home app.

Before you start: the Google Home app, logged in to the home's account, and
bender and nibbler plugged in by Ethernet.

## Steps

1. Reserve the hosts' addresses, under Wi-Fi, Network settings, Advanced
   networking, DHCP IP reservations, for their wired interfaces:

   | Host    | Address        |
   |---------|----------------|
   | bender  | 192.168.86.10  |
   | nibbler | 192.168.86.20  |

2. Forward the ports, under Advanced networking, Port management. Each
   forward follows a device, so pick the wired one with the reserved address:

   | Host    | External → internal | For                                  |
   |---------|---------------------|--------------------------------------|
   | bender  | 80, 443             | taramux, the web                     |
   | bender  | 25, 465, 587        | taramail, SMTP and submission        |
   | bender  | 993, 995            | taramail, IMAPS and POP3S            |
   | bender  | 4190                | taramail, ManageSieve                |
   | bender  | 8883                | tarameteo, MQTT over TLS             |
   | bender  | 10028               | taramail's socketmap, for taramx     |
   | bender  | 1022 → 22           | SSH                                  |
   | bender  | 1222 → 2222         | tararchive's borg-server             |
   | nibbler | 2022 → 22           | SSH                                  |
   | nibbler | 2222 → 2222         | tararchive's borg-server             |

   All are TCP. Leave 22 and plain MQTT, 1883, closed.

3. If the home's public address changed, wait for taramux's dyndns to update
   it, about a minute.

## Check

From morbo, which is outside the home:

- `nc -zv mail.taram.ca <port>` connects, for each external port above.
- taramx gets its relay domains from bender:

  ```sh
  cd /srv/taramx && docker compose exec postfix postmap -q taram.ca socketmap:inet:mail.taram.ca:10028:relay_domains
  ```
