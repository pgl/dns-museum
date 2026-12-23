---
title: Interplanetary DNS
summary: In 2001, Vint Cerf and others considered using .sol as a top-level domain for the Solar System. One of the problems with this was mars.ibm.com.
category: Other things
tags: Mars, Interplanetary Internet, .sol, delay-tolerant networking, TIPTOP, DNSSEC
image:
source: https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.1
status: published
updated: 2026-12-23T00:00:00Z
---

There's a bit in [Interplanetary Internet (IPN): Architectural Definition](https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.1), an Internet-Draft from May 2001, where the authors explain how they ended up with `.com` meaning “.com ON EARTH”.

(The capitals are theirs.)

One of the ideas they'd had was to use the DNS to help route data around the Solar System. So, for example, if a domain ended in `.mars.sol`, you'd know to send anything destined for it in the general direction of Mars. They'd then have to account for all the existing top-level domains (TLDs), which they did by associating the whole lot with Earth.

Apparently this led to some discussion about sovereignty, but there was also a fairly practical problem with it. The authors suggest having a look at `zurich.ibm.com` and then considering `mars.ibm.com`.

Both are subdomains of `ibm.com`, and where IBM puts the bit of the domain that tells you where something is (if it bothers to do this at all) is entirely up to IBM. In fact, [RFC 1034](https://www.rfc-editor.org/rfc/rfc1034.html#section-3.2) specifically mentions that the DNS was designed so that the structure of the name space didn't have to correspond to the structure of the network.

So you could quite happily be on Mars, sending something to `mars.ibm.com`, and have it go via Earth.

They dropped the idea. `mars.ibm.com` was an example in the draft, and `.sol` was never set up as part of this proposal. There's no delegation for it in the [public root zone](https://data.iana.org/TLD/tlds-alpha-by-domain.txt).

## earth.sol

Having explained why they decided against using `.sol` as a TLD, the authors go on to give [the following example](https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.2) for the Internet Society's IPN Special Interest Group website.

`{ www.ipnsig.org, earth.sol }`

Although `earth.sol` looks very much like a domain name, it's actually the name of an IPN region (and could just as well have been a number). The first part is the administrative name. You'd need to know how to get data to the region, but only once it got there would you need to be able to resolve `www.ipnsig.org` to an address.

Which also means IBM could carry on using `.com` wherever it liked.

![Illustrative message paths for mars.ibm.com. Tying .com to Earth sends the message from Mars via Earth and back. A separate Mars region allows local delivery.](/static/images/interplanetary-dns/naming-paths.svg)

## A slight delay

There is of course the separate issue of where the nameservers for `ibm.com` are.

The IETF has a working group called Taking IP to Other Planets (TIPTOP), which puts the delay between Earth and Mars at [4 to 24 minutes each way](https://datatracker.ietf.org/doc/html/draft-ietf-tiptop-ip-architecture-03#section-1). Double that for a DNS query from Mars to Earth and the reply, and you get 8 to 48 minutes. That's assuming you have connectivity the whole time, the delay's the same in both directions, and the nameserver replies immediately.

With the usual resolver timeouts you could easily have sent several queries and given up before the first one got there.

You can have quite a decent amount of bandwidth and still have to wait ages for a reply. In December 2023 NASA [sent a 15-second video of a cat called Taters](https://www.nasa.gov/directorates/stmd/tech-demo-missions-program/deep-space-optical-communications-dsoc/nasas-tech-demo-streams-first-video-from-deep-space-via-laser/) back to Earth from the Psyche spacecraft at 267 Mbps. The signal took 101 seconds to get here. They'd uploaded the video before launch.

Then there's the availability of the link itself. In [one of the examples in the DNS draft](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-1) an orbiter is in range for 20 minutes every two hours. Depending on when you send the query, it may well have disappeared over the horizon by the time there's a reply for you.

One of the examples in the 2001 draft is a [request for a file](https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.3). You'd include your login details, which file you wanted, and where to send it, all in one go. The whole lot could then be stored as a ‘bundle’ and forwarded as and when there was a connection available.

This store-and-forward mechanism became part of what's known as delay-tolerant networking (DTN). By 2007 the [DTN architecture](https://www.rfc-editor.org/rfc/rfc4838.html#section-3.3.1) used URIs to identify endpoints. The URIs could include routing information, but didn't have to.

In 2008, over a period of 27 days, [JPL sent around 300 images](https://ntrs.nasa.gov/citations/20150008433) to the Deep Impact spacecraft, which automatically forwarded them back to Earth. This was an experiment with DTN. Neither this nor the cat video was a demonstration of interplanetary DNS.

## DNS in deep space

For a small number of hosts, one of the suggestions in [section 8.1 of the TIPTOP architecture draft](https://datatracker.ietf.org/doc/html/draft-ietf-tiptop-ip-architecture-03#section-8.1) is to use `/etc/hosts`. Which is quite nice considering that one of the reasons for coming up with the DNS in the first place was [the hassle involved in distributing copies of HOSTS.TXT](https://www.rfc-editor.org/rfc/rfc1034.html#section-2.1).

For DNS, the preference is to use the existing Internet root, but arrange things so that you can do the lookups locally. Marc Blanchet and Wes Hardaker go into quite a bit more detail on how you might do this in [Deployment and Use of the Domain Name System (DNS) in Deep Space](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-3).

One option is to look up all the records you're going to need in advance and load them into a resolver's cache. You'd need to know which record types you were going to be asking for as well as the names. And if you have, for example, a CNAME or an SRV record, you also need to [follow up on the name it points to](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-3.1). Otherwise you can end up with a perfectly valid SRV record and a SERVFAIL when you try to look up the address of the server.

Another is to transfer the zones themselves (assuming you can get hold of them). With incremental zone transfers (IXFR) you can [just transfer the changes](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-4) once you've got the initial copy. Cerf et al. pointed out in 2001 that you could spend all the time you had available to communicate with another planet transferring the `.com` zone. And of course that still wouldn't get you the contents of `ibm.com`.

## rover1.moon.example.net

There's a [worked example](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-9) in Blanchet and Hardaker's draft which includes an A record for `rover1.moon.example.net`. To be able to look this up and validate the answer using DNSSEC, they propose loading four zones on a nameserver on the Moon.

- `moon.example.net`
- `example.net`
- `net`
- `.` (the root zone)

You get the whole of `moon.example.net`, a specially prepared version of `example.net` signed with the same keys as the one on Earth, and very small parts of the other two zones.

Their version of `.net`, for example, has exactly one delegation, for `example.net`. The glue records all point to the same nameserver on the Moon. The signed DS records for `example.net`, the DNSKEY records for `.net`, and so on are left intact, so you can follow the chain of trust back to the root. They've left out the NSEC or NSEC3 records though, so you can't validate a negative answer for some other domain in `.net`.

## Expiry dates

Increasing the time to live (TTL) on a record means you can cache it for longer (including, unfortunately, after it's changed). Some resolvers will also [serve stale records](https://www.rfc-editor.org/rfc/rfc8767.html) if they can't refresh them. If you're running a secondary nameserver there's a separate [EXPIRE field in the SOA record](https://www.rfc-editor.org/rfc/rfc1034.html#section-4.3.5) which limits how long you can go without checking for updates before you have to stop serving the zone.

The slightly awkward thing with DNSSEC is that even if the IP address of your rover never changes, [the signature on the A record expires](https://www.rfc-editor.org/rfc/rfc4035.html#section-5.3.1). As do the signatures on the various other records you used to validate it. So you need to get [fresh copies](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-5) there before the first of these expires, allowing for the odd missed connection.

You also need to keep track of changes to the root trust anchor. The [automatic update mechanism](https://www.rfc-editor.org/rfc/rfc5011.html#section-2.2) involves seeing the new key again after a waiting period. If you can't reliably do this, you need to arrange to get the new key to the resolver and verify it independently before the old one is retired.

The idea of a separate TLD for deep space does crop up again in [section 10](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-10), this time because the operator could set the validity periods of its signatures to suit the gaps between connections. The authors don't make a recommendation either way.

As of 23 December 2026, the latest versions of the two documents were `draft-ietf-tiptop-ip-architecture-03` (a working group draft) and `draft-many-tiptop-dns-04` (an individual submission). Both were active Internet-Drafts. Neither was an IETF standard.

## Elsewhere in the Museum

[DNS over amateur radio](/exhibits/dns-over-amateur-radio) includes an example of zone transfers over radio, and [ISS location](/exhibits/iss-location) describes using a LOC record to publish the approximate position of the International Space Station.
