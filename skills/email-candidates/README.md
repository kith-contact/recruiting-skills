# Email candidates

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).

Kith ATS drafts messages but doesn't send email. This skill uses your own Gmail or Outlook through Claude to draft, schedule and send, and records it in Kith ATS.

It asks you a few questions, then follows one of two routes:

- **One to one:** each person gets a message that picks up from your last conversation. Start here.
- **Group:** one piece of news to a list, sent as separate emails.

Drafts are the default. You can have Claude send at a set time, for messages you have approved word for word.

**Cost:** works on every Claude plan, including the free one. The daily drafts and timed sends use scheduled tasks, which need a paid plan.

## Install

**Claude app or claude.ai:** go to Customize, Plugins, Add, Add marketplace. Enter `kith-contact/recruiting-skills` and install **kith-ats**. It holds this skill and the four others for Kith ATS.

**Claude Code:** `/plugin marketplace add kith-contact/recruiting-skills`, then `/plugin install kith-ats@recruiting-skills`.

You also need the [Kith ATS connector](https://docs.kith.contact/workflows/build-in-claude).

Then say: "Set up email for my candidates."

## Status

The Kith ATS queries are checked against the published API schema. The skill hasn't been run from start to finish on a live desk. Send the first one to yourself.

---

> **Want this, or any other custom agent built for your recruiting org?** Email [hello@kith.contact](mailto:hello@kith.contact).
