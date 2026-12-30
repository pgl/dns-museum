---
title: AgentDNS
summary: A DNS-inspired directory lets AI agents search for services by describing what they need.
category: Other things
tags: AgentDNS, AI, service discovery, DNS-AID, DNS-SD, DNSid
image:
source: https://github.com/AgentDNS/AgentDNS
status: published
updated: 2026-12-30T12:16:13Z
---

In [the paper introducing AgentDNS](https://arxiv.org/html/2505.22368v1), posted to arXiv in May 2025, an AI agent is looking for another agent to help it analyse an academic paper. There's a slight problem with doing a DNS lookup at this point. What name do you look up?

With AgentDNS you can start with the description. When developers register a tool or an agent, they say what it does, where to find it, and which protocols it speaks. AgentDNS compares the request with those descriptions and returns a shortlist. The agent can then pick a service and send the paper to it via an AgentDNS proxy.

Here's the name that comes back in [the authors' example](https://datatracker.ietf.org/doc/html/draft-liang-agentdns-00#section-3.3).

`agentdns://example/academic/paperagent`

The three parts after `//` are the organisation, the category, and the name of the service. If you liked the job it did on the first paper, you can keep that name and look up the service again, even if it's moved in the meantime.

That second lookup will sound familiar to anyone who's used DNS. The slightly odd thing about AgentDNS is that both lookups go to a web server. In the [server code](https://github.com/AgentDNS/AgentDNS/blob/082a2855f8567ff9e49fbe14252b5d540bfa719f/agentdns-backend/app/api/discovery.py#L22-L55), searching by description is an HTTP POST and looking up a name is an HTTP GET. You can't look up an `agentdns://` name with `dig`.

## What if you do have a domain name?

Say you know the people at `example.com` run a few agents. [DNS for AI Discovery (DNS-AID)](https://datatracker.ietf.org/doc/html/draft-mozleywilliams-dawn-dnsaid-00#section-3.2) proposes looking up a Service Binding (SVCB) record for `_index._agents.example.com`. What comes back is a pointer to their directory. You go there to find out which agents they run.

If you already know the name of the agent, you can [skip the directory](https://datatracker.ietf.org/doc/html/draft-mozleywilliams-dawn-dnsaid-00#section-3.1). An SVCB record at the agent's own name tells you where to connect and which protocol to use.

## Is there an agent in the room?

There's a rather literal example in [Zero-Configuration Agent Discovery](https://datatracker.ietf.org/doc/html/draft-jakab-dawn-agent-discovery-mdns-01#section-6.1.5). The agent books meeting rooms. You can find it on the local network using DNS-Based Service Discovery (DNS-SD) over multicast DNS, much as you might find a printer.

Ask for PTR records for `_agents._tcp.local.` and one of the answers in the example is `sched._agents._tcp.local.`. Look up the SRV record for that name and you get `room1.local.` on port `8002`. The TXT record includes `proto=a2a`, which tells you the agent speaks the Agent2Agent protocol.

## Who's responsible for it?

In [one of the examples in the DNSid proposal](https://datatracker.ietf.org/doc/html/draft-ihsanullah-dnsid-02#section-5.8), a company has its payroll agent at `payroll.contractor.example`. You might reasonably assume from the name that the contractor is responsible for it.

The TXT record at `_dnsid.payroll.contractor.example` includes `gi=acme-corp.example`. That's the domain of the organisation taking responsibility for the agent. To check the claim, you can follow a link in the record to a log. The entry that first linked the agent to Acme carries signatures from both the agent and Acme.

DNS-AID, Zero-Configuration Agent Discovery, and DNSid were all Internet-Drafts in December 2026.

And if all you know is that you've got a paper you'd like someone to read? [Section 3.3 of DNS-AID](https://datatracker.ietf.org/doc/html/draft-mozleywilliams-dawn-dnsaid-00#section-3.3) leaves the business of finding a suitable agent to a search service. Something like AgentDNS, for example.
