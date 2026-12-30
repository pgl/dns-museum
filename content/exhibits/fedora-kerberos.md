---
title: Fedora's Kerberos URI record
summary: You can ask DNS which machine to contact for a Kerberos ticket. In Fedora's case you can also get the path to use on the web server.
category: Other things
tags: Kerberos, Fedora, URI records, TYPE256, SRV records, KDC proxy
image: /static/images/uploads/fedora-kerberos-dns.png
source: https://bugzilla.redhat.com/show_bug.cgi?id=1463665#c10
status: published
updated: 2026-12-30T12:01:20Z
---

There's a rather good example of a URI record in [comment 10 on a Red Hat bug report](https://bugzilla.redhat.com/show_bug.cgi?id=1463665#c10) from 28 June 2017. Someone was having trouble with a Kerberos ticket and there was a suggestion that the defaults were broken.

Alexander Bokovoy pointed out that one of the defaults was to look in the DNS. What you got back depended on which realm you were asking about, and possibly whether or not you were on the VPN. To illustrate the difference he included the results of a few `dig` commands.

I tried the two for `FEDORAPROJECT.ORG` on 30 December 2026 at 12:01 UTC. Over nine years later I got the same answers.

`dig @1.1.1.1 +short TYPE256 _kerberos.fedoraproject.org.`

`dig @1.1.1.1 +short SRV _kerberos._tcp.fedoraproject.org.`

## A URI inside a URI

`TYPE256` is another way of asking for a [URI record](https://www.rfc-editor.org/rfc/rfc7553.html#section-4), handy if your version of `dig` doesn't recognise the name. Mine knew enough to print the answer as text.

The first two numbers are the priority and weight, much as they are for an SRV record. The rest of the answer is a single URI.

`krb5srv:m:kkdcp:https://id.fedoraproject.org/KdcProxy/`

If you start reading that from the right, there's a perfectly good HTTPS URL in there, including the capital letters in `/KdcProxy/`. What's all the other stuff for?

![The URI specifies the primary flag m, the KKDCP transport, and an HTTPS URL including the path. The SRV record points to port 1088 on the same host.](/static/images/fedora-kerberos/uri.svg)

A Kerberos client needs to find a Key Distribution Centre (KDC) for the realm. In [MIT's format](https://www.mit.edu/~kerberos/krb5-current/doc/admin/realm_config.html#kdc-discovery), `krb5srv` is the scheme, `m` marks a primary server, and `kkdcp` tells the client to use the Kerberos KDC Proxy Protocol. That lets it send Kerberos messages over HTTPS, which is quite useful if it can't get to a KDC directly.

The SRV answer points at the very same machine, `id.fedoraproject.org.`, but on TCP port 1088. You can specify a port in the URL too. Try fitting the path into an SRV record, though.

## Which one wins?

The URI has a priority of 10 and the SRV record has a priority of 20. It's tempting to compare the two. The client can actually make up its mind before it's even seen the second number.

In [the 2016 change to MIT Kerberos](https://mailman.mit.edu/pipermail/cvs-krb5/2016-September/013980.html), the URI lookup comes first. From version 1.15, a client using this discovery method can fall back to SRV if it doesn't find a URI record. Explicit configuration for the realm can save it looking in DNS at all.

Getting the address of the proxy doesn't get you a ticket. The capture ends with the two DNS answers. I didn't contact the proxy or the KDC.
