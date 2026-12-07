# Sending through HeyReach

HeyReach runs the sequence. This skill hands it approved people with their text attached.

## One time setup

1. In HeyReach, create an API key in the workspace you want to use and add it as
   `HEYREACH_API_KEY` in `~/.warm-follow-up/.env`.
2. Run `SCRIPT heyreach check`. Show the sender names and ask the user to confirm it's the right
   workspace. A key only ever acts on the workspace it was made in.
3. Create a list: `SCRIPT heyreach create-list "Warm follow-up" --apply`. Put its id in
   `settings.json` under `heyreach.list_id`.
4. The user builds a campaign on that list in the HeyReach app:
   - If connected: send message `{WARM_MESSAGE}`.
   - If not connected: connection request with note `{WARM_NOTE}`, then after they accept, wait at
     least a few hours and send `{WARM_MESSAGE}`.
   - The two variables show up in the campaign editor once the list has a lead carrying them, so
     push one approved person to the list first.
   - Leave fallback text that you'd be happy for a real person to receive.
5. The user starts the campaign themselves. The skill has no command that starts one.

## Each day

1. `SCRIPT heyreach push` prints a dry run: who goes, the exact text, and who's held and why.
2. Show it. When the user says yes: `SCRIPT heyreach push --apply`.
3. If it warns that the target feeds a campaign that's running, paused or otherwise past draft, explain that these people may be contacted
   without any further step. Only add `--into-running` after the user agrees to that.

## Adding straight into a running campaign

Set `heyreach.campaign_id` and `heyreach.sender_id` (`SCRIPT heyreach campaigns` and
`check` show the ids), then `SCRIPT heyreach push --campaign` for the dry run, and
`--campaign --apply --into-running` once the user agrees.

Check after the first push whether your campaign picks up new people from its list on its own. If
it doesn't, use this route.

## Things that bite

- A person with no last name can be dropped without an error, so the script holds them.
- If HeyReach confirms fewer people than were sent, they're all marked `unknown`. Look in HeyReach,
  then `SCRIPT mark <id> sent --mode heyreach` or `SCRIPT mark <id> failed --mode heyreach`.
- People found only through reactions often have an internal style profile link
  (`/in/ACoA...`). Push one first and check HeyReach resolves it.
- Replies live in HeyReach. Record them with `SCRIPT mark <id> replied --mode heyreach`, and
  suppress anyone who says no.
- `suppress` only changes this skill's records. Stop or delete the person in HeyReach too.
