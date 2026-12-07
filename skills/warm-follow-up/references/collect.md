# Collecting people

Pick any mix. They all land in the same list. Records merge where a link or ID shows it's the same
person, and likely duplicates are flagged.

## Paste (no keys)

Ask the user to open **Who's viewed your profile**, or the reactions and comments on a post,
select the list, and paste it. Turn the paste into JSON and save it to
`~/.warm-follow-up/work/import.json`:

```json
[{"name": "Sam Example", "headline": "Head of Talent at Example Co",
  "profile_url": "", "signal": "viewed", "post_url": "", "text": ""}]
```

`signal` is `viewed`, `reacted` or `commented`. Put the comment in `text`. Leave `profile_url`
empty if the paste has no link. Never guess one. Add `"connected": true` only when the paste shows
a first degree connection. Skip anonymous viewers.

Then run `SCRIPT import ~/.warm-follow-up/work/import.json`.

Free accounts see only a few profile viewers. Premium sees up to 365 days
([LinkedIn Help](https://www.linkedin.com/help/linkedin/answer/a548046)).

## HarvestAPI (comments and reactions)

Needs `HARVESTAPI_KEY` in `~/.warm-follow-up/.env`, from [harvestapi.io](https://harvestapi.io).
It's pay as you go and doesn't use the user's LinkedIn login. It can't see profile viewers.

- `SCRIPT collect` reads your own posts from the lookback window.
- `SCRIPT collect --post <post url>` reads one post.
- If the user turns up in their own queue (it can happen with `--post`), run `SCRIPT suppress <id>`
  on that record, after checking `find` shows no real contact with the same name.
- Each run stops at `max_requests_per_collect`. If it says the result is partial, tell the user and
  ask before raising it, because requests are billed.

## Crispy (comments, reactions and viewers)

See `crispy.md`. Fetch with its read tools, convert to the same JSON, then run
`SCRIPT import <file> --source crispy`.
