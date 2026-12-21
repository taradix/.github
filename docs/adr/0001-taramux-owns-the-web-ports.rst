1. taramux owns the web ports
=============================

Accepted, 2026-12-19.

Context: a host has one port 80 and one port 443, and every project with a
certificate needs port 80 for Let's Encrypt.

Decision: on every host it runs on, taramux publishes ports 80 and 443, and
the projects behind it publish neither. On 80, it forwards each certificate
challenge to the certbot of its name. On 443, it passes TLS through to the
project of its name, or terminates it for its own names, like
``morbo.taram.ca``.

Consequences: a project gets a public name by adding it to its host's taramux
config. taramux must be deployed on a host before the projects behind it can
issue or renew a certificate.
