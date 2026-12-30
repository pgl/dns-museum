---
title: eduroam and OpenRoaming
summary: Two people can turn up with the same university after the @ in their login names and have their authentication requests sent in different directions.
category: Other things
tags: eduroam, OpenRoaming, NAPTR, SRV, RADIUS, RadSec, Wi-Fi
image: /static/images/uploads/eduroam-dns.png
source: https://dfn.de/wp-content/uploads/2023/03/BT79_MobileIT_eduroam-openroaming.pdf#page=9
status: published
updated: 2026-12-30T12:01:19Z
---

On [slide 9 of a talk by Sebastian Kiesel and Kilian Krause](https://dfn.de/wp-content/uploads/2023/03/BT79_MobileIT_eduroam-openroaming.pdf#page=9) from the University of Stuttgart, there's a `dig` command, followed a little further down the slide by exactly the same command with a different answer.

One is under the heading eduroam and the other is under OpenRoaming. I was curious to see what I'd get if I ran it once.

`dig @1.1.1.1 +short NAPTR uni-stuttgart.de.`

Both, as it turns out.

## How much of a username do you need?

Suppose you're visiting another university and you want to use eduroam. Your own university can check your credentials, but how does the network you're visiting know where to send the request?

The bit after the `@` is called the realm. You can have an outer identity of, say, `anonymous@uni-stuttgart.de`, and there's still enough information there to work out where the request needs to go. Only the realm goes into the DNS query.

One way of doing this is described in [section 4.2.1 of the eduroam RFC](https://www.rfc-editor.org/rfc/rfc7593.html#section-4.2.1). Look up the NAPTR records for the realm and pick the one with the service you're after. For eduroam that's `x-eduroam:radius.tls`. The other record, `aaa+auth:radius.tls.tcp`, gives [OpenRoaming its own route](https://eduroam.org/openroaming-and-eduroam-useful-information-for-eduroam-national-roaming-operators-nros/).

![Using the realm uni-stuttgart.de, a RADIUS server selects an eduroam or OpenRoaming NAPTR record, looks up the corresponding SRV records, and checks the selected peer's certificate during TLS.](/static/images/eduroam/realm.svg)

Both records have an `s` flag. This means there's another DNS lookup to do, this time for an SRV record. Here are the other two queries in the capture, made on 30 December 2026 at 12:01 UTC.

`dig @1.1.1.1 +short SRV _radsec._tcp.eduroam.de.`

`dig @1.1.1.1 +short SRV _radsec._tcp.openroaming.eduroam.org.`

## Spot the difference

The Stuttgart talk was on 18 October 2023. All three of the German eduroam servers on the slide turned up again, `tld1`, `tld2`, and `tld3` under `eduroam.de`, all on port 2083. They even had the same weights of 0, 10, and 20. The priority is the first number, which is zero for all three.

The OpenRoaming answer on the slide was `0 0 2083 openroaming1.eduroam.org.`. I got `20 0 2083 openroaming2.eduroam.org.`. So the university could keep the same record while the people running the service changed the destination.

You can go back quite a bit further with [a GÉANT report from April 2013](https://www.geant3.archive.geant.org/Media%20Library/GN3-13-101_DJ3-1-2-3_Report-on-the-roaming-developments.pdf#page=80). On page 80 there's a lookup for `education.lu` pointing to `_radsec._tcp.eduroam.lu.`. When I tried that one too, I got the same eduroam entry and another one for OpenRoaming.

There's one fairly important step left. Anyone with a domain can put a NAPTR record in it. The RADIUS server still has to [check that the peer is authorised](https://www.rfc-editor.org/rfc/rfc7585.html) when it sets up the TLS connection. The DNS lookups in the capture go as far as finding the servers. I didn't connect to them or send a login request.
