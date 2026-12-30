---
title: Trace the Wumpus
summary: Johann Schlamp found a use for the 63 characters in a DNS label. With enough hops in a traceroute he had a screen, and with a few more DNS names he had a keyboard.
category: Traceroutes
tags: traceroute, IPv6, reverse DNS, PTR, Hunt the Wumpus, Johann Schlamp, RIPE 89
image: /static/images/uploads/trace-the-wumpus-dns.png
source: https://ripe89.ripe.net/archives/video/1438/
status: published
updated: 2026-12-30T12:07:33Z
---

On [page 10 of Johann Schlamp's slides from RIPE 89](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=10), he's in room 16. There are tunnels leading to rooms 15, 17, and 20. He decides to go to room 20.

To do this he runs a traceroute to `move.20.wumpus.quest`.

[Trace the Wumpus](https://ripe89.ripe.net/archives/video/1438/) was Schlamp's contribution to the meeting in Prague on 29 October 2024. He'd taken Gregory Yob's 1973 game *Hunt the Wumpus* and made it playable with an ordinary IPv6 traceroute.

## A screen 63 characters wide

There are 20 rooms in the cave, one at each vertex of a dodecahedron, with three tunnels out of each room. You have to work out where the Wumpus is, avoiding pits and bats in the process. There's even [a map of the cave](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=14), which is quite an achievement given what he was using for a display.

Each line of the display was a name in reverse DNS. Schlamp had set up the PTR records for the possible lines in advance. To put a particular line on the screen the game just had to reply from the corresponding IPv6 address. Traceroute would look up the name and print it.

![A destination name selects a command. Traceroute sends probes to the destination and looks up the PTR names of the addresses that reply. The names display the room, exits, and hazards.](/static/images/trace-the-wumpus/command.svg)

In [the demonstration](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=8) he used `-f 8` to skip the first seven hops on his way to the game, and `-q 1` to send just one probe per hop. That gave him a fairly tidy display of 63 columns by 20 rows. How many hops you have to skip depends on where you're starting from.

[The next screen](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=11) shows room 20, with exits to rooms 13, 16, and 19. You can follow the rest of the game through to [the winning shot](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=13). On [the mock high score table](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=15), even the round trip times get a job. A millisecond stands for about a second of playing time.

## Can you get help without playing?

I didn't have an IPv6 route to the game, but the addresses are in the slides. I tried these lookups on 30 December 2026 at 12:07 UTC.

`dig @1.1.1.1 +short AAAA help.wumpus.quest.`

`dig @1.1.1.1 +short AAAA map.wumpus.quest.`

`dig @1.1.1.1 +short -x 2a06:2907::ff:ff:4d`

The first two answers ended in `13` and `14`, just as they did in 2024. The third address is the one at hop nine on [the help screen](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=9). It still welcomes you to the game.

Now if you only have IPv4, there is an A record.

`dig @1.1.1.1 +short A wumpus.quest.`

`dig @1.1.1.1 +short -x 194.145.125.136`

The A record gives you `194.145.125.135`. The address one higher is the penultimate hop in [the IPv4 example](https://ripe89.ripe.net/presentations/61-LEITWERT_2024-10-29_RIPE89_Trace-the-Wumpus.pdf#page=17). Its entire purpose is to tell you that you can't play over IPv4 and should start using IPv6.

That's as far as I got with DNS alone. I didn't start a game. In Craig Mayhew's [DNS text adventure](/exhibits/dns-text-adventure), on the other hand, making a DNS query *is* how you play.
