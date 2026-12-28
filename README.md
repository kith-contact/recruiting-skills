# Recruiting Skills

Skills, instructions, and templates for your coding agent to do recruiting.

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).

Hand this page to the agent that writes code for you. It reads the instructions, adapts the skill to your desk, and you review the result.

## What's included

Open the name for a short overview. Open Instructions for the steps your agent follows.

| Skill | What your agent can do | Instructions |
| --- | --- | --- |
| [Warm follow-up](skills/warm-follow-up/README.md) | Collects the people who comment on, react to, or view the profile behind your LinkedIn posts, drafts a short first message for the ones worth it, and waits for your yes. Send by copy and paste, HeyReach, or Crispy. | [Instructions](skills/warm-follow-up/SKILL.md) |
| [Job change watch](skills/job-change-watch/README.md) | Watches your placements, hiring managers and past candidates for job changes and promotions, tells you what each move means for your desk, and drafts a short note. Shows the price before every check. | [Instructions](skills/job-change-watch/SKILL.md) |

More to come.

## How to use them

1. Open your coding agent.
2. Share this page, or the row you want.
3. Say what you want in normal language:
   - "Install the warm follow-up skill and set it up for my desk."
   - "Draft follow-ups for everyone who engaged with my posts this week."
   - "Check which of my hiring managers changed jobs this month."

To install by hand for Claude Code, run this from a clone of this repository:

```bash
mkdir -p ~/.claude/skills && cp -R skills/warm-follow-up ~/.claude/skills/
```

Then type `/warm-follow-up setup`.

## License

[MIT](LICENSE). Your agent can copy these into your project.

Adding a skill to this list? See [AUTHORING.md](AUTHORING.md).

---

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).
