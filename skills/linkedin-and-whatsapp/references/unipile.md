# Unipile, for building your own inbox

Unipile is an API that connects a person's LinkedIn, email and WhatsApp accounts. It's the parts for a unified inbox, and someone has to build and run the app. Facts checked on 17 December 2026: https://developer.unipile.com/v2.0/docs/welcome, https://www.unipile.com/.

Before they commit, tell the user:

- It needs a developer or a coding agent, and a server that's always on.
- Unipile suggests version 2 for new work. Accounts on versions 1 and 2 are separate.
- **Text messages:** its site lists SMS on Android through Google Messages, while its version 1 guide calls SMS future work. Ask Unipile before promising it.
- It has a paid minimum and a free trial. Check both on its site.
- An app hosted by Kith's builder has no place for a Unipile key or for incoming webhooks. Run a small server beside it.

## The brief

Fill this in with the user and give it to their coding agent:

```text
Build a small service that joins Unipile to Kith ATS, and an inbox page over it.

Read first: https://developer.unipile.com/v2.0/docs/welcome and https://docs.kith.contact/llms.txt. Use Unipile v2. Never guess an endpoint or a field.

Accounts: <LinkedIn, Gmail or Outlook, WhatsApp>. People connect them on Unipile's hosted sign-in page. Never ask for a password or cookie.

1. Keep the Unipile key and the Kith ATS key on the server. Never send either to the browser.
2. Receive new messages by webhook. Refuse any call that fails the check Unipile's docs describe, or a long secret header if there's none.
3. Match each message to a person already in Kith ATS, by LinkedIn address, email or phone. Save it with recordTouch, using Unipile's message id as externalId so a repeat saves nothing twice. List the ones that match nobody. Don't create people.
4. Catch up on missed messages on a timer, in case a webhook is lost.
5. Show one inbox, newest first, with each person's job and stage beside the conversation.
6. Send only when a person presses Send. Before sending, check Kith ATS for a DO_NOT_MESSAGE rule on them or their company. Never resend after an unclear result.
7. Put the inbox behind a sign-in.
8. Build it read-only first. Add sending once a week of messages has arrived correctly.

Hosting: <where>. When you finish, say what you tested with a real account and what you didn't.
```
