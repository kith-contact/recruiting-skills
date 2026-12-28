# Job change watch

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).

The hiring manager you worked with last year just started somewhere new, and they'll be hiring in their first 90 days. Your placement from the spring has moved on, and the seat they left is open. Most recruiters hear about this months later, if at all.

This skill keeps a list of the people you know, checks their work history on a schedule, and gives you a short list of who moved, who got promoted and who took on a new role, each with what it means for your desk and a short note drafted.

## What you get

- **A watchlist from your ATS or a CSV**: placements, hiring managers, clients, past candidates. With [Kith](https://www.kith.contact) connected it fills itself from your placements and client contacts.
- **A check you approve**: the count and the price first, a spending cap on every run, and nothing checked again until it's due (every 30 days by default).
- **Moves the provider misses**: people often leave their old job listed after they move. The skill reads the whole work history, so a new director role elsewhere still counts as a move when the old company now lists them as an advisor.
- **Alerts that mean something to a recruiter**: a hiring manager who moved is a new account to win. A placement who left means a backfill to offer and guarantee dates to check. A promotion is a congratulations note and maybe a bigger team.
- **Drafts only**: nothing is sent, and nothing is written to your ATS without your yes.

## What it costs

Checks run through [Deepline](https://deepline.com)'s job change check, paid from your Deepline balance. On 28 Dec 2026 Deepline put it at $0.006 per person on average and $0.199 at most. Our own test on 20 people cost $0.27 and found 5 who had moved, 1 with a new role elsewhere and 5 promotions or new titles.

## Quick start

You need Claude Code, Python 3.9 or later, and a Deepline account.

```bash
mkdir -p ~/.claude/skills && cp -R skills/job-change-watch ~/.claude/skills/
```

Then, in Claude Code:

1. `/job-change-watch setup`
2. `/job-change-watch check`
3. `/job-change-watch review`

## Your data

The watchlist and alerts live in `~/.job-change-watch` on your machine, outside this repository. LinkedIn profile links and the companies on record go to Deepline for each check. Claude reads the results to judge and draft, so that text goes to your model provider.

## Status

Tested on 28 Dec 2026 against 20 real profiles (10 hiring managers and 10 candidates from one recruiting desk). The skill classified all 20 the way a person reading the profiles did, including one move the provider's status missed. The script's rules are covered by tests built on invented people. The Kith ATS write-back was run the same day: three hiring manager moves were filed as tasks in a live workspace.

---

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).
