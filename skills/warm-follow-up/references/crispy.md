# Collecting and sending through Crispy

[Crispy](https://crispy.sh) is an MCP server for LinkedIn. It acts on the user's own account.

## One time setup

```bash
claude mcp add --transport http crispy https://crispy.sh/api/mcp
```

Then run `/mcp` in Claude Code and approve in the browser. The user connects their LinkedIn account
in the Crispy dashboard first.

Tool names below come from [Crispy's reference](https://crispy.sh/docs/reference). Before calling
any of them, read the tool's input schema in this session and use those parameter names. If a tool
is missing or does something different, stop and say so.

## Collecting

1. `get_profile` with no identifier returns the user's own profile.
2. `list_posts` for that identifier. Keep posts inside the lookback window and written by the user.
3. `list_post_comments` and `list_post_reactions` for each.
4. `get_profile_viewers` for named viewers.
5. Convert everything to the import format in `collect.md` and run
   `SCRIPT import ~/.warm-follow-up/work/import.json --source crispy`. Use Crispy's member id as
   `actor_id` only if it's the LinkedIn internal id that starts `ACoA`.

If a response lacks a field, leave it empty. Don't make one up.

## Sending

Only in a session where the user is present.

1. `SCRIPT plan` shows approved people and the room left under today's caps.
2. Show the list and get a yes to send this batch.
3. For anyone whose action is `check`, find out whether they're connected, using a read tool, then
   `SCRIPT connected <id> yes|no`. If you can't tell, ask the user.
4. One person at a time:
   1. `SCRIPT claim <id>` reserves the send and prints the action and the exact text. If it
      refuses, skip that person.
   2. `invite`: use `send_invitation`, with the printed text as the note. `message`: use
      `send_message`. Send the text exactly as printed.
   3. If Crispy returns a preview and asks for confirmation, compare it with the printed text and
      recipient. Confirm only if both match.
   4. Success: `SCRIPT mark <id> sent --mode crispy`. A clear refusal where nothing went:
      `SCRIPT mark <id> failed --mode crispy`. Anything unclear, including a timeout:
      `SCRIPT mark <id> unknown --mode crispy`.
5. Stop the whole batch at the first failure, limit or unclear result.

Later, when a request is accepted: `SCRIPT mark <id> accepted --mode crispy`. The message goes back
into the queue for a fresh yes.

Crispy has its own daily caps. This skill's caps are lower on purpose. Neither one makes
automation allowed under LinkedIn's terms.
