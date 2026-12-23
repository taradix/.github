# 6. DNS hosted apart from the registrar

Accepted, 2026-12-23.

Context: IONOS is both the registrar and the DNS host of `taram.ca`. When
IONOS is down, the names stop resolving, and the NS records can't be moved
elsewhere, because changing them also goes through IONOS.

Decision: Hetzner hosts the zones, and IONOS stays the registrar. taramux's
dyndns updates the home address through Hetzner's API instead of IONOS
Domain Connect.

Consequences: an IONOS outage only blocks registrar changes, since the `.ca`
registry keeps serving the NS records. A Hetzner outage still stops
resolution, but mx is on Hetzner too, so one provider is down instead of
two. Records change in the Hetzner Console, with the same account as mx.
