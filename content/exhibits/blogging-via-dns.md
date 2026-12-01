---
title: Blogging via DNS
summary: txtrex serves blog posts as TXT records: query one name to list recent posts and another to retrieve a post.
category: Tools and toys
tags: blogging, TXT records, publishing
image: /static/images/talk/slide-36.webp
source: https://github.com/hiway/txtrex
status: published
updated: 2026-12-01T00:00:00Z
---

txtrex serves posts from files as DNS TXT records. One query lists recent posts; another retrieves a post’s text.

That makes the publishing path easy to inspect with DNS tools, but it inherits the size limits, cache behaviour, and update delay of DNS.

In a separate experiment, tazjin split blog posts into chunks, put them in TXT records and reassembled them in the site's front end. He recalled that editing a post could move the chunks around. Caches could serve chunks from different versions of the post, so some readers saw garbled text. [tazjin's account on Hacker News](https://news.ycombinator.com/item?id=50148404)
