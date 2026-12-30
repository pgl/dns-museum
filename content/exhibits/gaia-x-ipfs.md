---
title: Gaia-X and IPFS pinning
summary: Gaia-X registries can check whether they've got the latest copy of a whole directory of files by looking up a TXT record.
category: Other things
tags: Gaia-X, IPFS, TXT records, content identifiers, pinning, DNSLink
image: /static/images/uploads/gaia-x-ipfs-dns.png
source: https://docs.gaia-x.eu/technical-committee/architecture-document/3.1/gaia-x_technical_compatibility_specifications/#gaia-x-ipfs-pinning-service
status: published
updated: 2026-12-30T11:51:41Z
---

There's a table on [page 48 of a set of slides from the 2024 Gaia-X Summit](https://gaia-x.eu/summit-2024/wp-content/uploads/2024/11/Summit-2024-PPT_TechTheatre_Master_Day1.pdf#page=48) with four different DNS names in it. All four examples give `ipfs://[CID]` as the value of the TXT record, which isn't terribly useful if you want to try it out.

So I had a look at [the DNS configuration for gxdch.eu](https://gitlab.com/gaia-x/lab/octodns/-/blob/3bb583bacacdf16f649c9ce4f5516e1b41a9a8d3/config/gxdch.eu.yaml#L139-148). Here are two of the names I found, and the queries I used for the capture on 30 December 2026 at 11:51 UTC.

`dig @1.1.1.1 +short TXT main._2604._shapes.gxdch.eu.`

`dig @1.1.1.1 +short TXT main._2604.gxdch.eu.`

Both answers matched the configuration. The first one was `ipfs://QmZvyRPPrRJPvDNQ1qQtKVG3jFunzhUeDiGJripise4n97`. The bit after `ipfs://` is a content identifier, or CID, for a directory in the InterPlanetary File System.

## What shape is a file?

The shapes in question are a set of rules for checking data. They're amongst the files that the registries at Gaia-X Digital Clearing Houses need to have copies of. Others include schemas, lists of trusted issuers, and revocation lists.

[One slide earlier](https://gaia-x.eu/summit-2024/wp-content/uploads/2024/11/Summit-2024-PPT_TechTheatre_Master_Day1.pdf#page=47) there's an explanation of what Gaia-X wanted to do about having a single point of failure. The association would still decide which files to publish, but anyone with a copy could help distribute them over IPFS. Pinning tells an IPFS node to keep a copy.

The handy thing about having a CID for a directory is that if you change just one of the files in it, the CID for the directory changes as well.

![A registry looks up main._2604._shapes.gxdch.eu, compares the returned CID with its local copy, and requests the shapes from IPFS only if needed.](/static/images/gaia-x-ipfs/pinning.svg)

There's a [sequence diagram in the pinning service README](https://gitlab.com/gaia-x/lab/compliance/gx-ipfs-pinning/-/tree/v2.4.0?ref_type=tags) which shows the registries periodically looking up the TXT records. If the CID matches the one they've already got, they're done.

Here `main` selects the software branch, `_2604` picks out a version of the Gaia-X ontology, and `_shapes` selects just that directory. Leave off `_shapes` and you get the CID for the whole set for that branch and version. That's the second answer in the capture, `ipfs://QmQfUXLXcaLcQG3afaVqUPy5T4Xu16grQ6TSb49mcY2sU1`.

If you've used [DNSLink](https://docs.ipfs.tech/concepts/dnslink/) you might have expected a name starting with `_dnslink.` and an answer starting with `dnslink=/ipfs/`. Gaia-X describes its own use of TXT records in [section 6.9.3.1 of its July 2026 architecture document](https://docs.gaia-x.eu/technical-committee/architecture-document/3.1/gaia-x_technical_compatibility_specifications/#gaia-x-ipfs-pinning-service).

Google Public DNS returned the same values at 11:51 UTC with the authenticated data bit set and a TTL of 600 seconds. That tells you about the DNS answers. I didn't fetch the files from IPFS or try validating a credential.
