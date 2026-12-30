---
title: Traceroute Haikus
summary: Ben Cox added four hops to a traceroute. Three for the lines of a haiku, and one to give the poet credit.
category: Traceroutes
tags: haiku, poetry, traceroute, IPv6, reverse DNS, PTR, Raspberry Pi, Ben Cox, benjojo
image: /static/images/uploads/traceroute-haikus-dns.png
source: https://blog.benjojo.co.uk/post/traceroute-haikus
status: published
updated: 2026-12-30T12:05:52Z
---

Right at the bottom of [Ben Cox's article from 7 September 2017](https://blog.benjojo.co.uk/post/traceroute-haikus) there's a photograph of the equipment he used to make one machine look like four routers. It's a Raspberry Pi dangling from a Power over Ethernet adaptor in his living room.

Why four? A haiku takes up three lines, and you've got to have somewhere to put the name of the person who wrote it.

## Four hops to spare

If you've seen the [Bad Horse traceroute](/exhibits/bad-horse-traceroute), you'll have a fair idea of how the words get there. When traceroute gets a reply it looks up the PTR record for the address it came from. If you look after the reverse DNS for a block of addresses, you get to choose the names.

The other half of the problem is how to get replies from the right addresses, in the right order.

Ben routed an IPv6 /48 to the Pi. A Linux TUN interface let a program on the Pi handle the packets. Normally, when a router drops a packet because its hop limit has run out, it can send back an ICMPv6 Time Exceeded message. Ben's program could send back the same sort of message four times, from four different addresses, as traceroute increased the hop limit.

![Illustration of the four hops supplied by a single Raspberry Pi. The first three reverse lookups give the lines of the poem and the fourth gives the author's name.](/static/images/traceroute-haikus/rotation.svg)

## A different poem every minute

There's a line in the output of Ben's [zone file generator](https://github.com/benjojo/traceroute-haiku) giving the number of haikus it found on DailyHaiku. There were 3,078 of them.

Now you could go to quite a lot of trouble changing the PTR records every time you wanted to show someone a different poem. What Ben did was to generate the reverse DNS for the whole lot and change the address that `haiku-trace.x.benjojo.co.uk` pointed to once a minute.

The [original post](https://blog.benjojo.co.uk/post/traceroute-haikus) has the Windows and Linux examples, the output from `mtr`, and the photograph of the Pi. Ben also [wrote it up for RIPE Labs](https://labs.ripe.net/author/ben_cox/traceroute-haikus/) on 15 January 2018.

## What do you get now?

The [repository](https://github.com/benjojo/traceroute-haiku) was archived on 16 January 2026. That still leaves the question of what happened to the DNS entry, so I tried it on 30 December 2026 at 12:05 UTC.

`dig @1.1.1.1 +noall +comments AAAA haiku-trace.x.benjojo.co.uk.`

The reply was `NXDOMAIN`. I got the same answer from `1.0.0.1`, so there was no current address to trace. If you'd like to choose your own poem, [DNSDraw](/exhibits/dnsdraw) has a rather different way of doing it.
