---
title: TraceArt
summary: Junxiao Shi and Ruoyu Li built a web form at Hack Arizona in 2016. You put some text in one end and got a traceroute destination out of the other.
category: Traceroutes
tags: TraceArt, traceroute, IPv6, reverse DNS, PTR, Hack Arizona, Hurricane Electric
image: /static/images/uploads/traceart-dns.png
source: https://devpost.com/software/traceart-8gsn5o
status: published
updated: 2026-12-30T12:05:52Z
---

Four days before Hack Arizona started in January 2016, Junxiao Shi decided what he was going to build. He'd seen the [Bad Horse traceroute](/exhibits/bad-horse-traceroute) doing the rounds and wanted anyone to be able to make one.

In [his account of the weekend](https://yoursunny.com/t/2016/HackArizona/) he works out how far he'd get with an IPv4 /24. Even if he could get hold of one, at one address per line that would give him a grand total of 256 lines. Between everybody.

## One address per line

IPv6 rather neatly solved the problem of how to get enough addresses. There was still a slight snag. His virtual server already had IPv6, but he couldn't get a block routed to it. He ended up getting the IPv6 traffic delivered to the server over IPv4, courtesy of Hurricane Electric's Tunnel Broker.

Shi wrote the web page and the program that pretended to be a series of routers. Ruoyu Li wrote scripts to generate the DNS server configuration. The [four screenshots in their competition entry](https://devpost.com/software/traceart-8gsn5o) show the submission form and what the result looked like from a Linux machine and from Hurricane Electric's looking glass.

![A TraceArt submission gets a block of IPv6 addresses. Each line goes into reverse DNS. A single host simulates the hops and traceroute looks up their names.](/static/images/traceart/route.svg)

For each submission the software allocated a block of IPv6 addresses and set up PTR records for them. As the probes arrived with increasing hop limits, the same machine could answer on behalf of successive hops. The person running traceroute then got the text back a line at a time by looking up the names of those addresses.

One fairly fundamental problem they ran into was that Wireshark kept reporting an incorrect ICMPv6 checksum. You can have all the poetry you like in the DNS, but if traceroute won't accept the replies it's not going to look any of it up.

## What about pictures?

Despite the name, TraceArt dealt in text. The authors did have an idea for letting you upload a greyscale image and turning it into a matrix of characters. It's in the section on what they'd like to do next.

I checked the name of the original website on 30 December 2026 at 12:05 UTC.

`dig @1.1.1.1 +noall +comments AAAA traceart.yoursunny.cn.`

`dig @1.1.1.1 +short A traceart.yoursunny.cn.`

The first query came back with `NOERROR` and zero answers. The second returned `186.244.8.205`. That's an IPv4 address published for the old website's name. The destinations TraceArt handed out for individual submissions were separate IPv6 addresses. I didn't have a current one to trace, and didn't submit anything.
