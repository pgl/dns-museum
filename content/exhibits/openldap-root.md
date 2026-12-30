---
title: OpenLDAP's global root
summary: In 2000 you could add your LDAP directory to a global referral service without ever getting in touch with the people running it. You just added an SRV record.
category: Other things
tags: OpenLDAP, LDAP, referrals, SRV records, directory, service discovery
image: /static/images/uploads/openldap-root-dns.png
source: https://www.openldap.org/lists/openldap-software/200005/msg00219.html
status: published
updated: 2026-12-30T12:01:20Z
---

On 26 May 2000 Kurt Zeilenga [announced an experimental global root LDAP server](https://www.openldap.org/lists/openldap-software/200005/msg00219.html). It was free, there was no need to register, and the OpenLDAP project reserved the right to switch it off at any time.

So how did it know about your directory? You put a record in your own DNS.

Three days later [Zeilenga pointed people at the FAQ](https://www.openldap.org/lists/openldap-software/200005/msg00226.html). One of the questions was [how the whole thing worked](https://www.openldap.org/faq/data/cache/405.html). The answer takes six steps, and the client spends the first four finding out who to ask.

## Who knows about example.net?

Suppose you ask your local LDAP server about `dc=example,dc=net`. The `dc` stands for domain component. Your server doesn't have that part of the directory, but it's been configured to refer you to `root.openldap.org` in cases like this. So you ask there instead.

![The historical six steps. A client asks its local LDAP server, gets a referral to the root, asks the root, gets a referral based on an SRV lookup, asks ldap.example.net, and receives the results.](/static/images/openldap-root/referral.svg)

The root server took the domain components out of the name and looked up the SRV records for `_ldap._tcp.example.net.`. Here's the example from [section 2.2 of RFC 3088](https://www.rfc-editor.org/rfc/rfc3088.html#section-2.2), published in April 2001.

`_ldap._tcp.example.net. IN SRV 0 0 389 ldap.example.net.`

For each answer it [made up an LDAP URL](https://www.rfc-editor.org/rfc/rfc3088.html#section-2.3), in this case `ldap://ldap.example.net:389/`, and sent it back in a referral. The client could then ask the server at the other end for the actual entries. Nobody had to send a copy of their address book to OpenLDAP.

There are a couple of slightly odd consequences of the way it was implemented. The root returned the URLs in whatever order it got them from the resolver, ignoring the SRV priorities and weights. And if the DNS lookup failed, you got the same LDAP error, `noSuchObject`, as you did if there were no records.

## A global root on one machine

[Section 6.1](https://www.rfc-editor.org/rfc/rfc3088.html#section-6.1) says the whole service ran on one host. It [only accepted anonymous binds](https://www.rfc-editor.org/rfc/rfc3088.html#section-3.2), and at the time [provided neither encryption nor integrity protection](https://www.rfc-editor.org/rfc/rfc3088.html#section-7).

There's [a demonstration in the FAQ](https://www.openldap.org/faq/data/cache/433.html) where you ask the root about `dc=openldap,dc=org`. The server you were meant to be sent to was `ldap.openldap.org`.

I tried just the DNS part on 30 December 2026 at 12:01 UTC.

`dig @1.1.1.1 +short SRV _ldap._tcp.openldap.org.`

I got `0 0 389 www.openldap.org.`. Same port, slightly surprising hostname. That tells us what's published for OpenLDAP's own directory. I didn't contact an LDAP server, so I can't tell you whether the experimental root would still give you a referral.
