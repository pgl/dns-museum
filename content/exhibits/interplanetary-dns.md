---
title: Interplanetary DNS
summary: In 2001, the designers of the Interplanetary Internet worked out how a message sent across Mars could end up on Earth, all because the name ended in .com.
category: Other things
tags: Mars, Interplanetary Internet, .sol, delay-tolerant networking, TIPTOP, DNSSEC
image:
source: https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.1
status: published
updated: 2026-12-23T00:00:00Z
---

Imagine IBM opens an office on Mars. What would it call the office's network?

In their [May 2001 design for the Interplanetary Internet](https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.1), Vint Cerf and his co-authors invited readers to look at `zurich.ibm.com` and then imagine `mars.ibm.com`. The Mars office and its name were hypothetical.

The group had considered a new top-level domain for the Solar System, `.sol`. A gateway could look at the end of a name and send anything ending in `.mars.sol` towards Mars. What about all the names people already had? Under this scheme, the existing top-level domains would all belong to Earth.

Now try sending a message to `mars.ibm.com` from elsewhere on Mars. The gateway sees `.com` and sends the message to Earth. To get to the office, the message has to come all the way back.

The authors rejected the idea at the design stage. They never deployed it as a DNS service. The [public DNS root](https://data.iana.org/TLD/tlds-alpha-by-domain.txt) has no delegation for `.sol`.

## Which bit of the name matters?

IBM can put Zurich and Mars next to each other in its part of the DNS tree. That tells you who administers the names. It tells you very little about how to get from one office to the other. In fact, [the DNS specification](https://www.rfc-editor.org/rfc/rfc1034.html#section-3.2) deliberately lets the boundaries of a network and the branches of the name tree differ.

The group's [alternative](https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.2) paired an administrative name with a destination region. The authors used the website of the Internet Society's IPN Special Interest Group as their example.

`{ www.ipnsig.org, earth.sol }`

The second part told gateways which region to aim for. Only within that region did anyone have to turn the first part into a useful address. Despite the dots, `earth.sol` didn't need a DNS entry. The region could just as well have been a number. IBM could keep its name and specify Mars separately.

![Illustrative message paths for mars.ibm.com. Tying .com to Earth sends the message from Mars via Earth and back. A separate Mars region allows local delivery.](/static/images/interplanetary-dns/naming-paths.svg)

## A message can wait

The same draft proposed [bundling up a request](https://datatracker.ietf.org/doc/html/draft-irtf-ipnrg-arch-00#section-3.1.3) so that a gateway could keep it until the next opportunity to transmit. A request for a file could include the login details, the file name, and where to send the result. You wouldn't want to wait for the next pass of an orbiter just to get a password prompt.

This store-and-forward approach became part of delay-tolerant networking (DTN). The naming scheme evolved too. By 2007, the [DTN architecture](https://www.rfc-editor.org/rfc/rfc4838.html#section-3.3.1) used URIs to identify endpoints. They could reflect the layout of the network if that was useful, but they didn't have to.

In 2008, engineers at the Jet Propulsion Laboratory [sent about 300 images](https://ntrs.nasa.gov/citations/20150008433) to the Deep Impact spacecraft. Over the course of the 27-day experiment, the spacecraft automatically forwarded them back to Earth. The experiment demonstrated bundle delivery. The interplanetary DNS scheme remained a proposal.

## How long does a lookup take?

Even if the message stays on Mars, the sender might still have to ask Earth for the address.

Take the [4 to 24 minutes each way](https://datatracker.ietf.org/doc/html/draft-ietf-tiptop-ip-architecture-03#section-1) used in the IETF's Earth-Mars example. Suppose a DNS resolver on Mars has to send one query to a server on Earth. Assume a continuous link, an immediate reply, and the same light travel time in both directions. Double the one-way time and you get **8 to 48 minutes** for the signals alone, before allowing for any queueing or processing.

A faster link lets you send more in that time. In 2023, [NASA sent a 15-second video of a cat called Taters](https://www.nasa.gov/directorates/stmd/tech-demo-missions-program/deep-space-optical-communications-dsoc/nasas-tech-demo-streams-first-video-from-deep-space-via-laser/) from the Psyche spacecraft at 267 megabits per second. The clip was on board before launch. The laser signal still took 101 seconds to reach Earth.

A resolver could time out and send the query again while the first copy was still on its way. If the relay orbiter had gone over the horizon, even a perfectly good reply might have to wait for the next pass. A local cache hit avoids the trip altogether.

## What to pack for Mars

The IETF's Taking IP to Other Planets (TIPTOP) working group favours keeping the existing Internet root and avoiding live DNS lookups across deep space. For a small network, its [architecture draft, section 8.1](https://datatracker.ietf.org/doc/html/draft-ietf-tiptop-ip-architecture-03#section-8.1), suggests that a local file such as `/etc/hosts` might do. There's a nice historical twist here. One reason for developing DNS was the trouble of [keeping everyone's copy of a hosts file up to date](https://www.rfc-editor.org/rfc/rfc1034.html#section-2.1).

Marc Blanchet and Wes Hardaker's [separate DNS proposal](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-3) looks at what to send ahead. On 23 December 2026, the latest versions were revision 03 of the working group's architecture and revision 04 of the individual DNS proposal. Both were active Internet-Drafts. Neither was an IETF standard.

Suppose you know the names of all the instruments on a mission. You could look them up on Earth and load the answers into a resolver on Mars. If the camera's name is an alias, remember to pack the address of the machine it points to. A cache containing just the alias can tell you exactly what to look up next. With Earth out of reach, [that second lookup can fail](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-3.1).

An operator with access to the relevant DNS zones could send whole zones and then [send just the changes](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-4). A copy of the root zone gets you as far as the delegation for `.com`. A copy of `.com` still doesn't give you all the records in `ibm.com`. Back in 2001, Cerf and his colleagues worried that copying `.com` alone might use up all the time available to transmit.

## How long will it keep?

A record's time to live (TTL) tells a resolver how long it can normally reuse a cached answer. A longer TTL saves queries, but a change of address can take longer to reach users. [Some resolvers can serve stale answers](https://www.rfc-editor.org/rfc/rfc8767.html) when a refresh fails.

A secondary name server keeping a copy of a zone has a different deadline. If it can't check for updates within the [zone's expiry interval](https://www.rfc-editor.org/rfc/rfc1034.html#section-4.3.5), it must stop serving that copy as authoritative.

DNSSEC adds a date to the problem. A resolver needs the signed records, the public keys, and the links back to a key it already trusts. [Each signature has a start and an end time](https://www.rfc-editor.org/rfc/rfc4035.html#section-5.3.1). If the only signature on the camera's address expires on Tuesday and the next contact is on Thursday, increasing the TTL won't get the camera through Wednesday.

The [DNS proposal](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-5) suggests sending fresh signatures early enough to allow for missed contacts. Even the key a resolver trusts at the root, its trust anchor, can change. [Automatic updates](https://www.rfc-editor.org/rfc/rfc5011.html#section-2.2) require the resolver to see the new key again after a waiting period. A mission that can't rely on those checks needs another way to deliver and independently verify the new key before the old one is retired.

Blanchet and Hardaker even [revisit the idea of a top-level domain for deep space](https://datatracker.ietf.org/doc/html/draft-many-tiptop-dns-04#section-10). Its operator could set signature lifetimes to suit the gaps between contacts. They leave the question open. A quarter of a century on, the attraction of a new suffix is how long you can go without hearing from Earth.

## Elsewhere in the Museum

Back on Earth, [amateur radio operators](/exhibits/dns-over-amateur-radio) have used radio links to keep DNS zones in sync. And if you just want to know roughly where a spacecraft is, there's a [LOC record for the International Space Station](/exhibits/iss-location).
