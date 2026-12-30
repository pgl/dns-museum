---
title: AMTRELAY in reverse DNS
summary: Jake Holland's multicast test took 27 seconds to receive 20 packets. Nearly six years later, the same reverse DNS lookup still turns up the same relay name.
category: Other things
tags: AMTRELAY, TYPE260, AMT, multicast, reverse DNS, DRIAD
image: /static/images/uploads/amtrelay-dns.png
source: https://github.com/GrumpyOldTroll/multicast-ingest-platform#driad-ingest
status: published
updated: 2026-12-30T12:01:19Z
---

For the first eight seconds of [Jake Holland's multicast test](https://github.com/GrumpyOldTroll/multicast-ingest-platform#troubleshooting), the number of packets received was zero. After ten seconds it was two, after twelve seconds it was four, and after 27 seconds he'd got all 20.

If you scroll down a bit there's a fairly detailed account of what was going on while nothing appeared to be happening.

The receiver wanted traffic from `23.212.185.4` sent to the multicast group `232.1.1.1`. The slight complication was that you couldn't rely on all the networks in between supporting multicast. One way round this is Automatic Multicast Tunnelling (AMT). A relay that can receive the multicast packets wraps them up and sends them in unicast UDP packets to a gateway at your end.

Where do you get a relay from? Well, you know the IP address of the sender.

## A reverse lookup without a PTR record

[DNS Reverse IP AMT Discovery](https://www.rfc-editor.org/rfc/rfc8777.html), or DRIAD, uses the name you'd use for a reverse lookup of the *source* address. The record you ask for is called AMTRELAY. There's an [early version of the idea in the slides from IETF 103](https://datatracker.ietf.org/meeting/103/materials/slides-103-mboned-draft-jholland-mboned-driad-amt-discovery-00).

I tried the address from the test and the one next to it on 30 December 2026 at 12:01 UTC. My copy of `dig` doesn't know the name AMTRELAY, so I used its number, 260.

`dig @1.1.1.1 +short TYPE260 4.185.212.23.in-addr.arpa.`

`dig @1.1.1.1 +short TYPE260 5.185.212.23.in-addr.arpa.`

The first thing in the first answer, `4.v4.driad.akastream2.com.`, looks promising. It's actually the target of a CNAME. The name of the relay is in the line underneath, amongst all those hex digits.

## What's in the 23 bytes?

The `\# 23` at the start is how `dig` tells you it's about to show you 23 bytes of data in hex. The [format in section 4.2 of RFC 8777](https://www.rfc-editor.org/rfc/rfc8777.html#section-4.2) is quite easy to pick apart.

![The first byte is precedence 16. The next byte has the discovery optional bit clear and type 3. Length bytes 4, 3, 6, and 3 introduce the four labels of r4v4.amt.akadns.net.](/static/images/amtrelay/relay.svg)

The first byte, `10` in hex, gives a precedence of 16. Lower numbers get tried first. The top bit of the next byte is the wonderfully named "Discovery Optional" bit. It's zero here, so even after discovering the name of the relay you still have to do the AMT relay discovery exchange. The other seven bits give you 3, which means a domain name.

Then it's an ordinary DNS name as it appears on the wire. Read four bytes, `r4v4`, then three, `amt`, then six, `akadns`, then three, `net`, and finally a zero. The two answers differ by one byte. Change `34` to `35` and you get `r5v4.amt.akadns.net.` instead.

At 00:04:35 UTC on 4 February 2021 [Holland's log](https://github.com/GrumpyOldTroll/multicast-ingest-platform#driad-ingest-1) shows exactly the first set of values, including `r4v4.amt.akadns.net.`. A second later the test had picked `13.56.226.127` and was starting the gateway. At 00:04:38 it started the join.

There are [some Internet2 examples](https://github.com/GrumpyOldTroll/multicast-ingest-platform#dns-hacks-to-ingest-traffic-from-internet2) in the same project where they put the records in their own local DNS. For the two lookups in the capture, Cloudflare's public resolver supplied the answers. I didn't join the group or try the relays.
