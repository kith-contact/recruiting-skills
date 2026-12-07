# Run it every morning

`prepare.sh` collects (if you have a HarvestAPI key) and drafts. You then open Claude Code and run
`/warm-follow-up review` and `/warm-follow-up send`.

The script sets `WARM_NO_SEND`, starts Claude with no MCP servers, and only allows the drafting
commands. It gets no web tools. Treat it as able to read other files on your machine, apart from
the key file it's blocked from. Allow rules already in your own Claude Code settings still apply on top. If you let
Claude run any shell command without asking, tighten that before you schedule this.

## cron (macOS or Linux)

```
30 7 * * 1-5 PATH=/usr/local/bin:/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin /bin/bash $HOME/.claude/skills/warm-follow-up/schedule/prepare.sh >> $HOME/.warm-follow-up/prepare.log 2>&1
```

On macOS, a laptop that's asleep at 07:30 skips the cron run. Use a launchd agent with the same
command if you want it to run on wake.
