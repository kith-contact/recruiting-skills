# Mailboxes

Facts checked on 17 December 2026 against Claude's own connector pages. Read the tool list in this session before relying on any of it.

## Gmail and Google Workspace

https://claude.com/docs/connectors/google/gmail

- Can search, draft, send and reply. On every Claude plan, the free one included. On a Team or Enterprise plan an owner switches it on first.
- The page doesn't describe sending later. Use Gmail's own Schedule send on a draft, or `scheduled-sends.md`.
- `externalSource` for Kith ATS: `gmail`.

## Outlook and Microsoft 365

https://claude.com/docs/connectors/microsoft/365

- Can search, draft and send mail. On every Claude plan.
- A work or school account needs approval from the company's Microsoft administrator, who also chooses whether Claude may write or only read.
- A personal account (outlook.com, hotmail.com, live.com) needs no administrator, but doesn't work with a Claude Team or Enterprise plan.
- It can't attach files. Put a CV or job spec in by hand, or use a link.
- Mail Claude sends carries a hidden header that says an agent sent it. Tell the user before they choose scheduled sends.
- `externalSource` for Kith ATS: `outlook`.

## Any other mailbox

Give the user the text to copy. Don't ask for a mailbox password.
