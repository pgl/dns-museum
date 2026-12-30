---
title: Finding CERN's AFS servers
summary: An Ubuntu user couldn't connect to CERN's file system. The fix was to keep CERN's entry in the server list and delete the IP addresses under it.
category: Other things
tags: CERN, AFS, OpenAFS, CellServDB, SRV records, service discovery
image: /static/images/uploads/cern-afs-dns.png
source: https://www.mail-archive.com/openafs-info@openafs.org/msg41549.html
status: published
updated: 2026-12-30T11:51:41Z
---

On 30 March 2023 someone on [CERN's Linux forum](https://linux-community.web.cern.ch/t/problem-with-afs-mount-on-ubuntu-22/198/9) had just got AFS working again on Ubuntu and had a question. "What does the CellServDB do exactly?"

They'd been told to open the file, find the line starting with `>cern.ch`, remove all the IP addresses up to the next entry, and reboot.

Which does seem a slightly odd way of getting in touch with a server.

## What's in CellServDB?

AFS, the Andrew File System, is divided up into administrative units called cells. If you wanted a file in `/afs/cern.ch/`, your machine needed to know how to get in touch with the database servers for the `cern.ch` cell. So it had a list of them.

Here's the CERN entry in [a copy of CellServDB distributed with Debian](https://sources.debian.org/src/openafs/1.8.6-5/debian/CellServDB#L27), dated 14 May 2018, and the entry CERN recommended in January 2023. I've left out the description of the cell.

![The 2018 list has addresses for afsdb1, afsdb3, and afsdb2 under the cern.ch heading. CERN's 2023 example keeps just the heading and leaves the lookup to DNS.](/static/images/cern-afs/cellservdb.svg)

There's a little footnote on [page 13 of Diogo Castro's 2022 site report](https://workshop.openafs.org/afsbpw22/slides/CERN_Site_Status_Report.pdf#page=13) about two physical database servers due to be retired. CERN couldn't keep the old IP addresses. By the time Castro [wrote to the OpenAFS mailing list](https://www.mail-archive.com/openafs-info@openafs.org/msg41549.html) on 26 January 2023, there were several different versions of the list in circulation.

Clients with *only* the two old addresses for `afsdb1` and `afsdb2` were about to lose access. Updating the central copy was all very well, but the file came with various Linux distributions, and the Linux client only read it when it started up.

## What happens if you leave the list empty?

A client set up to use DNS can look up the Volume Location Database (VLDB) servers for the cell. Here's the query I used for the capture on 30 December 2026 at 11:51 UTC.

`dig @1.1.1.1 +short SRV _afs3-vlserver._udp.cern.ch.`

I got back four SRV records, for `AFSDB11.cern.ch` through to `AFSDB14.cern.ch`. The two zeroes are the priority and weight, and 7003 is the UDP port. Despite the names, there's a [separate DNS record type called AFSDB](https://www.rfc-editor.org/rfc/rfc5864.html#section-1) which predates the use of SRV for this.

You still don't know which machine has your file. For that you ask a VLDB server where to find the volume containing the file. The AFS client can then talk directly to the file server. I stopped at the DNS lookup.

[Jeffrey Altman replied](https://www.mail-archive.com/openafs-info@openafs.org/msg41550.html) that AuriStorFS clients had already switched when the old servers disappeared from the SRV records. And if you're wondering what became of the list, [the OpenAFS copy dated 15 August 2025](https://github.com/openafs/openafs/blob/75a3a91f5086c011e91bf638e2cc8c03ee373266/src/afsd/CellServDB#L25-L29) has all four of the new servers in it, complete with IP addresses.

## Elsewhere in the Museum

At MIT you could use DNS one step earlier. On [slide 13 of How Athena Works](https://web.mit.edu/cluedumps/slides/how-athena-works.pdf#page=13), Marc Horowitz asks [Hesiod](/exhibits/hesiod) about a locker called `sipb` and gets back two AFS paths. Once you've got a path, you know which cell to ask about.
