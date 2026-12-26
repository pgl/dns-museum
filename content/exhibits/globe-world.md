---
title: Globe World
summary: Globe used TXT records to name directories and software packages. You could move every copy of a package and leave its DNS record alone.
category: Other things
tags: Globe Distribution Network, TXT records, BIND, distributed objects, replicas
image:
source: https://www.cs.vu.nl/~ast/Publications/Papers/sane-2002b.pdf#page=11
status: published
updated: 2026-12-26T00:00:00Z
---

In [section 3.1.2 of A Scalable Implementation for Human-Friendly URIs](https://nlnet.nl/project/sirs/200006-report/#ssec-dns), the authors explain why they need a new DNS resource record type. By the time you get to [section 5](https://nlnet.nl/project/sirs/200006-report/#sec-impl) they've used a TXT record.

Which meant they didn't have to make any changes to BIND.

This was part of an experiment at the Vrije Universiteit Amsterdam. In their [1999 report](https://nlnet.nl/project/sirs/200006-report/#sec-model), Gerco Ballintijn and co. describe how you could give a popular web page a name like `hfn://nl/vu/cs/globe` and have a proxy find a URL for a copy of it near you.

## /org/globeworld/fozzie

One of the applications of Globe, the university's distributed object system, was the Globe Distribution Network. The idea was to make it easier to distribute free software. Typically, each version of a package was a separate object, so you could have copies of the latest version all over the place and keep the older ones on just a few servers.

Here's a bit of the example zone file from page 11 of [Global Distribution of Free Software (and other things)](https://www.cs.vu.nl/~ast/Publications/Papers/sane-2002b.pdf#page=11), a paper by Arno Bakker and colleagues at SANE 2002.

```
$ORIGIN globeworld.org.
bin    IN TXT "GLOBEDIR globe.cs.vu.nl."
proj   IN TXT "GLOBEDIR globe.cs.vu.nl."
fozzie IN TXT "GLOBEOBJHANDLE ACARZJgItYlPUkSIB590cUN42g/x=="
```

So, under `/org/globeworld` there are two subdirectories, `bin` and `proj`, and an entry called `fozzie`. Globe used `GLOBEDIR` followed by a zone name to mark a directory. In this example the nameserver at `globe.cs.vu.nl.` looked after `/org/globeworld`.

There's a nice example in the paper of why BIND only accepted updates from one process, the Globe naming authority. Before removing a directory you had to check it was empty. It'd be a bit unfortunate if someone managed to add something to it between the check and the deletion.

To look up `/org/globeworld/fozzie` you'd reverse the order of the bits between the slashes, join them up with dots, and ask for the TXT record for `fozzie.globeworld.org.`

The string after `GLOBEOBJHANDLE` is the object handle. The authors [liken it to a UUID](https://www.cs.vu.nl/~ast/Publications/Papers/sane-2002b.pdf#page=6). As far as the client was concerned it was just an opaque identifier for the package. You could have a perfectly good answer to your DNS query and still have no idea where to get the software from.

## Where's the nearest copy?

You'd pass the handle to the Globe Location Service, which kept track of the contact addresses for the various replicas. It had a tree of its own. You started off by asking locally, and if there was no information about the object there, the query went up a level, and so on.

In [the example on page 13](https://www.cs.vu.nl/~ast/Publications/Papers/sane-2002b.pdf#page=13), someone in Rocquencourt in France wants a package that's available in Amsterdam and Erlangen. The query gets as far as the server for Europe, which has two pointers for the package, one for the Netherlands and one for Germany.

![The Globe Location Service query goes from Rocquencourt up to France and Europe, then down via Germany to Erlangen. The other route leads via the Netherlands and Amsterdam to VU1.](/static/images/globe/replica-lookup.svg)

The lookup stayed within Europe, but as for which of the two copies was nearer, the server didn't actually check. At the time they wrote the paper it just picked one of the pointers arbitrarily. In their example the reply comes back with the contact address for the copy in Erlangen.

Now suppose someone put a copy in Rocquencourt as well and registered it with the location service. The next lookup could be answered locally, even if your resolver still had the original TXT record in its cache. There'd be no need to wait for the TTL to expire as the object handle would be exactly the same.

## Elsewhere in the Museum

At MIT, [Hesiod](/exhibits/hesiod) used the DNS to tell you where your home directory was. With [CDN53](/exhibits/dns-cdn) you could get the whole web page back in a TXT record.
