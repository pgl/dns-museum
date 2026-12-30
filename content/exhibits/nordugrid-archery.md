---
title: NorduGrid's ARCHERY
summary: How do you find somewhere to run a job on a computing grid? In NorduGrid's ARC software you could start with a TXT record.
category: Other things
tags: ARCHERY, NorduGrid, ARC, ATLAS, grid computing, TXT records
image: /static/images/uploads/nordugrid-archery-dns.png
source: https://indico4.twgrid.org/event/8/contributions/995/attachments/526/601/20190401-Archery.pdf#page=12
status: published
updated: 2026-12-30T11:51:41Z
---

On [slide 12 of a talk at ISGC in Taipei](https://indico4.twgrid.org/event/8/contributions/995/attachments/526/601/20190401-Archery.pdf#page=12) on 1 April 2019, someone submits a job to a computing grid with the command `arcsub -g atlas.archery.ndgf.org xrsl`. The job ID that comes back starts with `gsiftp://arc03.lcg.cscs.ch:2811/jobs/`.

So how did they get from one to the other?

NorduGrid's [ARC Hierarchical Endpoints Registry](https://www.nordugrid.org/documents/arc7/admins/archery/index.html), or ARCHERY, is a directory of services. With [version 6 of ARC](https://www.nordugrid.org/documents/arc6/common/changelog/arc5_to_arc6_changes.html) it replaced an LDAP directory called EGIIS. The new directory was in the DNS.

## A detour via Denmark

The [ARC 7 manual](https://www.nordugrid.org/documents/arc7/admins/archery/query.html#any-dns-client-for-manual-data-retrieval) has a nice example of how this worked, using the `host` command. One of the TXT records for `_archery.nordugrid.org` was `u=dk.archery.nordugrid.org t=archery.group`.

If you put `_archery.` on the front of that Danish name and asked for the TXT records again, you got a pointer to an individual service. It looked like this.

`u=dns://e06b294c0d._archery.dk.archery.nordugrid.org. t=archery.service`

![The ARC manual's Danish example. Three TXT lookups lead from NorduGrid to the Danish group, then to service e06b294c0d and the GridFTP jobs URL on deckard.dcsc.ku.dk.](/static/images/nordugrid-archery/denmark.svg)

The third lookup returned a URL ending in `/jobs` and two LDAP URLs. So having replaced an LDAP directory with DNS, one of the things you could use it for was to find an LDAP directory.

The `u` gives you the URL and the `t` tells you what you can do with it. You do need both. On [slide 4](https://indico4.twgrid.org/event/8/contributions/995/attachments/526/601/20190401-Archery.pdf#page=4) the very same HTTPS URL turns up twice, once for getting information about resources and once for managing jobs.

## Back to ATLAS

Alongside the countries in [the 2019 list](https://indico4.twgrid.org/event/8/contributions/995/attachments/526/601/20190401-Archery.pdf#page=13) there's an entry for the ATLAS experiment. If you knew the name of the ATLAS group you could go straight to it, as they did in the talk. At the time, a [cron job updated the index twice a day](https://indico4.twgrid.org/event/8/contributions/995/attachments/526/601/20190401-Archery.pdf#page=10) from a list of machines ATLAS wanted included. ARC could then find somewhere to submit the job. DNS didn't schedule it or carry the job itself.

I tried the examples on 30 December 2026 at 11:51 UTC. Both Danish names in the diagram returned NXDOMAIN. The top-level name was an alias for `_archery.archery.nordugrid.org`, which also returned NXDOMAIN. The ATLAS query, on the other hand, worked rather well.

`dig @1.1.1.1 +short TXT _archery.atlas.archery.ndgf.org.`

The capture shows the first six of 90 distinct service pointers. Have a look at the end of the sixth one. There were 16 with `s=0`, which [tells the client to skip them](https://www.nordugrid.org/documents/arc7/tech/archery/data-model.html) when looking for a service. I didn't try connecting to any of them.

If you compare the answer with [slide 11](https://indico4.twgrid.org/event/8/contributions/995/attachments/526/601/20190401-Archery.pdf#page=11), there's a small catch. The presenters replaced the hashes with hostnames to make it easier to compare the two directories. The DNS output on that slide has been edited.
