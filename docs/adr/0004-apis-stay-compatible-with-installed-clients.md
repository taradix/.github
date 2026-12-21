# 4. APIs stay compatible with installed clients

Accepted, 2026-12-21.

Context: tarameteo's API serves a mobile app, and taradar's will too.
Installed apps update late or never, and flashed sensors, like tarameteo's,
are never updated, so a change that breaks an old client breaks it for good.

Decision: `/api` changes are additive. New endpoints and new optional fields
are fine, but a field or endpoint is never removed or renamed; breaking
changes go under a new version, like `/api/v2`. New enum values, such as a
new sensor `kind`, count as additive, so clients must ignore values they
don't recognise. The JSON that devices publish, like tarameteo's
`weather/<sensor>/event`, holds to the rule even more strictly: the backend
keeps accepting every payload a device has ever sent, and new fields are
optional.

Consequences: old fields and versions stay in the backend for as long as
some client may send or read them. Tests keep copies of the payloads that
devices send, like tarameteo's `tests/unit/test_readings.py`, and change
with the firmware.
