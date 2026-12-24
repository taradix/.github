# DNS migration

When: moving a zone to another DNS host while keeping the registrar, like
`taram.ca` from IONOS to Hetzner ([ADR 6](../adr/0006-dns-hosted-apart-from-the-registrar.md)).

Before you start: logins to the registrar, the old DNS host and the new one,
and a dynamic DNS updater that can update the new host.

## Steps

1. A day ahead, lower the TTL of every record above 300 at the old host to
   300, so the old answers expire quickly after the switch.

2. List the old host's nameservers, for `<old-ns>` in step 4:

   ```sh
   dig +short NS <zone>
   ```

   Write the zone file from the host names in the old host's console,
   leaving out `_domainconnect`, since old hosts usually refuse zone
   transfers:

   ```sh
   for name in <zone> <host>.<zone> <...>; do
     for type in A AAAA MX TXT CNAME CAA; do
       dig +noall +answer "@<old-ns>" "$name" "$type"
     done
   done > <zone>.zone
   ```

   Check that the zone file has as many records as the console.

3. Create the zone at the new host, and import the zone file.

4. Compare each record between the two hosts, with a nameserver of each:

   ```sh
   for name in <zone> mail.<zone> <...>; do
     for type in A AAAA MX TXT CNAME CAA; do
       old=$(dig +short "@<old-ns>" "$name" "$type" | sort)
       new=$(dig +short "@<new-ns>" "$name" "$type" | sort)
       [ "$old" = "$new" ] || echo "$name $type: $old != $new"
     done
   done
   ```

5. Point the dynamic DNS updater at the new host, and check that it updates
   the home address there.

6. If DNSSEC is on at the registrar, turn it off and wait for the DS
   record's TTL, or the zone stops resolving when the NS records change.

7. At the registrar, replace the nameservers with the new host's.

8. Keep the zone at the old host for two days, until the old NS records
   have expired everywhere, then delete it.

## Check

- `dig +noall +authority NS <zone> @c.ca-servers.ca` (the `.ca` registry)
  lists the new host's nameservers.
- The comparison in step 4 prints nothing once you replace `<old-ns>` with a
  public resolver, like `1.1.1.1`.
- Mail to and from the zone still passes SPF, DKIM and DMARC.
