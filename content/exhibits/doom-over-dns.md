---
title: Doom over DNS
summary: Doom encoded into TXT records
category: Tools and toys
tags: Doom
image: /static/images/uploads/doom-over-dns.png
source: https://github.com/resumex/doom-over-dns
status: published
updated: 2026-10-27T19:56:22+00:00
---

From the GitHub repo:

"DNS TXT records can hold arbitrary text. Cloudflare will serve them globally, for free, cached at the edge, to anyone who asks. They are not a file storage system. They were not designed to be a file storage system. Nobody at the IETF was thinking about them being used as a file storage system when they wrote RFC 1035. And yet here we are.This project compresses the entirety of shareware DOOM, splits it into ~1,964 DNS TXT records across a single Cloudflare zone, and plays it back at runtime using nothing but a PowerShell script and public DNS queries. The WAD file never touches disk and the .NET game engine DLLs are loaded directly into memory."
