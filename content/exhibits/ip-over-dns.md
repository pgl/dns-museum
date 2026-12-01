---
title: IP over DNS
summary: iodine builds an IP tunnel between two endpoints over DNS, so other IP traffic can use the link, with low throughput and DNS-shaped constraints.
category: Tunnelling
tags: tunnel, IP, transport
image: /static/images/talk/slide-43.webp
source: https://github.com/yarrick/iodine
status: published
updated: 2026-12-01T00:00:00Z
---

iodine creates a tunnel between two endpoints by carrying IPv4 packets in DNS queries and answers. In DNS mode, the tunnel has to work within DNS message size limits and resolver behaviour.

If the client can exchange raw UDP packets directly with the server, iodine can automatically switch to a mode that carries traffic in UDP datagrams without DNS encoding. [iodine documentation](https://github.com/yarrick/iodine/blob/master/README.md#client-side)
