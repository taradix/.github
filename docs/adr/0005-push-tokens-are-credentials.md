# 5. Push tokens are credentials

Accepted, 2026-12-21.

Context: tarameteo's app has no accounts, and taradar's will work the same
way, so an alert belongs to the install rather than to a person. Its FCM
registration token is the only name the alert has, and whoever holds the
token can read or change the alert.

Decision: the push token is treated as a password. It travels in an
`X-Push-Token` header, never in a URL or a log. The app follows the token
when FCM replaces it.

Consequences: reverse proxies and access logs never see the token.
Reinstalling the app or clearing its data loses the alerts it had, since
nothing else ties them to the install.
