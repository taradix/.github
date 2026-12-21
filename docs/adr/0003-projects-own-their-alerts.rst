3. Projects own their alerts
============================

Accepted, 2026-12-20.

Context: tarapulse evaluated the alerts on every project's metrics, so a
project renaming a metric silently broke an alert in another repository.
Sending alerts from each project's Prometheus to tarapulse's Alertmanager
would instead make every host reach bender, against the pull from hub to
projects that 0002 keeps.

Decision: a project evaluates its alerts in its own Prometheus and tests them
there. Its firing alerts reach tarapulse as federated ``ALERTS`` series, and
the ``ProjectAlert`` rule re-fires them, with the project's alert name in
``project_alert``. Federation drops annotations, so a project's rule puts its
text in the ``summary`` and ``description`` labels, which it must set, and
its ``severity`` label as usual. Those labels can use ``$labels`` but not
``$value``, which would change the alert's identity on every evaluation, nor
``host``, which taraprobe only adds at federation.

Consequences: a new alert only changes its project. tarapulse keeps the
alerts that don't belong to one project, like ``TargetDown`` and
``ProbeFailed``. A project's alerts reach Alertmanager up to two federation
intervals after they fire, and stop when its Prometheus can't be reached,
which ``TargetDown`` reports.
