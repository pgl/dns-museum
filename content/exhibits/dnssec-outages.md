---
title: When DNSSEC validation fails
summary: During Germany's 2026 DNSSEC outage, validating resolvers rejected some .de delegations, including delegations for unsigned domains.
category: Other things
tags: DNSSEC, DNS outages, validation, key rollover, .de
image:
source: https://blog.denic.de/en/final-report-dns-outage-of-5-may-2026/
status: published
updated: 2026-12-01T00:00:00Z
---

In May 2026, a routine signing key change at DENIC produced three different keys where the signing system expected one. The `.de` zone published one of the keys, but the system used all three to sign records. Most signatures failed validation with the published key.

Even some unsigned domains under `.de` became unreachable. A validating resolver checks signed records from `.de` to confirm that a child domain has no DNSSEC delegation signer (DS) record. When those signatures failed, the resolver could not confirm the delegation.

A different failure followed Slack's DNSSEC rollout in 2021. Some resolvers still had the delegation signer record in their caches when Slack stopped signing its zone during a rollback. These resolvers expected signed answers and rejected the unsigned ones. [Slack's incident report](https://slack.engineering/what-happened-during-slacks-dnssec-rollout/)

Ianix maintains a [catalogue of DNSSEC outages](https://ianix.com/pub/dnssec-outages.html), with links to reports and diagnostic records.
