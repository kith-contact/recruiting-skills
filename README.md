# Recruiting Skills

Skills, instructions, and templates for your coding agent to do recruiting.

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).

Hand this page to the agent that writes code for you. It reads the instructions, adapts the skill to your desk, and you review the result.

## What's included

Open the name for a short overview. Open Instructions for the steps your agent follows.

| Skill | What your agent can do | Instructions |
| --- | --- | --- |
| [Warm follow-up](skills/warm-follow-up/README.md) | Collects the people who comment on, react to, or view the profile behind your LinkedIn posts, drafts a short first message for the ones worth it, and waits for your yes. Send by copy and paste, HeyReach, or Crispy. | [Instructions](skills/warm-follow-up/SKILL.md) |
| [Email candidates](skills/email-candidates/README.md) | Drafts, schedules and sends from your own Gmail or Outlook, one to one or to a group, with approval first. Records it in Kith ATS. | [Instructions](skills/email-candidates/SKILL.md) |
| [LinkedIn and WhatsApp](skills/linkedin-and-whatsapp/README.md) | Helps you choose between sending by hand, HeyReach, Crispy and Unipile, sets it up, and drafts from your Kith ATS records. | [Instructions](skills/linkedin-and-whatsapp/SKILL.md) |
| [Job move alerts](skills/job-move-alerts/README.md) | Sends you a weekday digest of job moves and promotions Kith ATS has spotted, with messages drafted. | [Instructions](skills/job-move-alerts/SKILL.md) |
| [Interview calendar](skills/interview-calendar/README.md) | Puts Kith ATS interviews and reminders on Google Calendar or Outlook, and keeps interview rounds apart. | [Instructions](skills/interview-calendar/SKILL.md) |
| [Kith workarounds](skills/kith-workarounds/README.md) | For your own ATS on Kith: custom field filters, close reasons and interview rounds. | [Instructions](skills/kith-workarounds/SKILL.md) |

More to come.

## How to use them

1. Open your coding agent.
2. Share this page, or the row you want.
3. Say what you want in normal language:
   - "Install the warm follow-up skill and set it up for my desk."
   - "Draft follow-ups for everyone who engaged with my posts this week."

**The five for Kith ATS install together.** In the Claude app, go to Customize, Plugins, Add, Add marketplace, enter `kith-contact/recruiting-skills` and install **kith-ats**. In Claude Code:

```
/plugin marketplace add kith-contact/recruiting-skills
/plugin install kith-ats@recruiting-skills
```

They need the [Kith ATS connector](https://docs.kith.contact/workflows/build-in-claude).

To install the warm follow-up skill by hand for Claude Code, run this from a clone of this repository:

```bash
mkdir -p ~/.claude/skills && cp -R skills/warm-follow-up ~/.claude/skills/
```

Then type `/warm-follow-up setup`.

## License

[MIT](LICENSE). Your agent can copy these into your project.

Adding a skill to this list? See [AUTHORING.md](AUTHORING.md).

---

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).
