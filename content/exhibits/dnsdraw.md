---
title: DNSDraw
summary: Pick a classical Chinese poem and you get an IPv6 address. Trace the route to it and, with a bit of help from reverse DNS, you can read the poem.
category: Traceroutes
tags: DNSDraw, Yukari Chiba, Bai Juyi, traceroute, IPv6, AAAA, PTR, IDNA, Punycode
image: /static/images/uploads/dnsdraw-dns.png
source: https://0x7f.cc/draw-your-rdns/
status: published
updated: 2026-12-30T12:05:51Z
---

How many routers would you need to get through a long Tang dynasty poem?

In [Yukari Chiba's example](https://0x7f.cc/draw-your-rdns/), the title and author turn up at hop five. The next hop gives you the opening two lines of Bai Juyi's *Song of Everlasting Sorrow*. You might think you'd have a job getting all the way to the end of it before you ran out of routers.

In fact by the time you get to the title you've already got to the machine that's going to give you the rest of the poem.

## Choosing something to read

Chiba wrote about DNSDraw on 13 August 2025, by which time it had been running for over six months. There's [a catalogue](https://draw-list.strexp.net/), and you can pick a poem by its title or by a hash. You can include the collection, section, and author in the name, which comes in handy if several poets have had the same idea for a title.

I tried the name in the article. Here's the first DNS query in the capture, made on 30 December 2026 at 12:05 UTC. The `idn2` command converts the Chinese labels to the ASCII form you can see on the second line of the capture.

`dig @1.1.1.1 +short AAAA "$(idn2 全唐诗.唐诗.長恨歌.白居易.draw.strexp.net)."`

I got exactly the same address as Chiba, `2a0e:b107:b7f:1306:b565:b8e9:5c16:2a3d`.

## Where do you put the length of a poem?

DNSDraw has a whole IPv6 /48 to play with. That leaves 80 bits, nine bytes for a SHAKE256 hash identifying the poem and one byte to spare. The DNS server puts the number of rows of verse plus two in that last byte, allowing for the title and the destination. The program answering the traceroute probes can then tell when to stop without having to look up the poem each time.

![DNSDraw uses a 48-bit prefix, a 72-bit poem identifier, and an 8-bit length. In the simulated hop addresses the last byte selects the title or a pair of lines.](/static/images/dnsdraw/poem.svg)

The program sends back ICMPv6 Time Exceeded messages, changing the last byte of the reply address as the hop limit increases. Traceroute looks up the PTR record for each address. With IDNA support it can display the Chinese text. Without it you may get a very long poem in Punycode.

There was no IPv6 route to the destination from here, but you don't actually need IPv6 connectivity to read the reverse DNS. I replaced the final `3d` with `00` and `01` and used `idn2 -d` to decode the answers.

`dig @1.1.1.1 +short -x 2a0e:b107:b7f:1306:b565:b8e9:5c16:2a00 | idn2 -d`

`dig @1.1.1.1 +short -x 2a0e:b107:b7f:1306:b565:b8e9:5c16:2a01 | idn2 -d`

The first answer was `全唐诗.唐诗.長恨歌.白居易.` and the second was `漢皇重色思傾國.御宇多年求不得.`. Even the full stops separating the labels come in quite handy.

The [original article](https://0x7f.cc/draw-your-rdns/) has the actual traceroute. Chiba has also published [the DNSDraw code](https://github.com/YukariChiba/dnsdraw). For a much shorter poem, have a look at [Traceroute Haikus](/exhibits/traceroute-haikus).
