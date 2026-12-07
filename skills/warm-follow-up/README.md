# Warm follow-up

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).

You post. Someone who could hire you comments, or reads your profile, and never hears from you. This skill puts those people in a short daily queue with a first message drafted, and nothing is approved until you say so.

## Read this first

LinkedIn doesn't permit third-party software that scrapes or automates activity on its site, including sending messages, and says members using it risk having their accounts restricted or shut down ([LinkedIn Help](https://www.linkedin.com/help/linkedin/answer/a1341387)). A sending tool's daily caps don't change that. Sending by hand is the default here. If you switch on HarvestAPI, HeyReach or Crispy, you're accepting that risk.

You'll be holding personal data about real people. It's stored in `~/.warm-follow-up` on your machine, outside this repository. Claude reads headlines and comments to judge and draft, so that text goes to your model provider, and whatever you send through HeyReach or Crispy goes to them. Delete what you don't need (`purge`), honour anyone who says no (`suppress`), and check what your local privacy law asks of you.

## What you get

- **Collecting** by paste, [HarvestAPI](https://harvestapi.io) (comments and reactions) or [Crispy](https://crispy.sh) (comments, reactions and profile viewers).
- **One row per person** where a link or ID shows it's the same one, with likely duplicates flagged, and commenters at the top.
- **A fit decision with a reason**, judged against a short file you write about who you sell to and place.
- **Drafts in your voice**, with no pitch and no calendar link.
- **Three ways to send:**

| Mode | What happens | Cost |
| --- | --- | --- |
| [By hand](references/manual.md) (default) | A page with each profile link, the text and a copy button | Free |
| [HeyReach](references/heyreach.md) | Approved people go to a list, or into a running campaign, with the text attached | HeyReach subscription |
| [Crispy](references/crispy.md) | Claude Code sends each approved one from your account | Crispy subscription |

## Quick start

You need Claude Code and Python 3.9 or later, on macOS or Linux.

```bash
mkdir -p ~/.claude/skills && cp -R skills/warm-follow-up ~/.claude/skills/
```

Then, in Claude Code:

1. `/warm-follow-up setup`
2. Paste your "Who's viewed your profile" list, or the people who commented on a post.
3. `/warm-follow-up prepare`
4. `/warm-follow-up review`
5. `/warm-follow-up send`

To have the queue waiting each morning, see [schedule](schedule/README.md).

## What stops a bad send

- Approval is tied to the exact text and recipient you were shown. Change either and it needs a new yes.
- HeyReach pushes and Crispy sends are reserved before they happen. If the outcome is unclear, the person is held until you check.
- Daily caps, a suppression list, and a 90 day gap before anyone is contacted again. Records with the same name count as the same person until you say otherwise. Someone listed under two different names can slip through.
- The one follow-on is your message after they accept a request. By hand or with Crispy you approve it again. In HeyReach your campaign sends the message you already approved.
- By hand, the page only shows what fits today's caps. What you do in LinkedIn is up to you.
- HeyReach pushes are a dry run unless you add `--apply`, with a second flag for anything feeding a campaign that's past draft.
- The scheduled job is set up to draft only.

These are guard rails for a coding agent, and an agent with unrestricted shell access could get round them. Keep permission prompts on when you send.

## Status

The script is tested against stand-in HarvestAPI and HeyReach servers. Before you rely on a mode, try it on one person you know:

- HeyReach: check that your campaign sends the two variables correctly, and that internal style profile links resolve.
- Crispy: the steps follow Crispy's published tool list. Check each tool does what the guide expects.
- HarvestAPI: compare one post's results with what you see on LinkedIn.

---

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).
