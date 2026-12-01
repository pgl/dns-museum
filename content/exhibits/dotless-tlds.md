---
title: Dotless top-level domains
summary: In 2013, Anguilla's .ai had an address record at the top level, so the name ai. could resolve without a label such as www.
category: Other things
tags: top-level domains, TLDs, dotless domains, A records, MX records
image:
source: https://www.rfc-editor.org/rfc/rfc7085.html
status: published
updated: 2026-12-01T00:00:00Z
---

An address record at the top level lets the top-level domain itself point to a host. The authors of RFC 7085 found IPv4 address records for `ai.`, `io.` and other top-level domains in September 2013. Anguilla's `ai.` also had an MX record for mail addressed directly to the top-level domain. The final dot in `ai.` marks the DNS root.

A single label such as `ai` can also mean a name on a private network. Some systems try local search suffixes, so the same label can give different results on different networks. In August 2013, ICANN affirmed a prohibition on dotless names under its new generic top-level domain programme. [ICANN decision](https://www.icann.org/en/announcements/details/new-gtld-dotless-domain-names-prohibited-30-8-2013-en)
