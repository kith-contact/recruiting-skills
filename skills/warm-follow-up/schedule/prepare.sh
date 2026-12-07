#!/bin/bash
# Morning job: collect and draft, so the queue is waiting. It can't approve or send.
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${WARM_HOME:-$HOME/.warm-follow-up}"
SCRIPT="python3 $SKILL_DIR/scripts/followup.py"
case "$SKILL_DIR$DATA" in *" "*) echo "Put the skill and data folders on paths without spaces." >&2; exit 1 ;; esac

export WARM_HOME="$DATA"
export WARM_NO_SEND=1
mkdir -p "$DATA/work"
cd "$DATA/work"

# Collect outside Claude. Skipped when there's no HarvestAPI key.
if grep -qE '^HARVESTAPI_KEY=.+' "$DATA/.env" 2>/dev/null; then
  $SCRIPT collect || echo "collect failed, drafting from what's already there"
fi

# --strict-mcp-config with no config file means no MCP servers, so no Crispy in this run.
claude -p "Read $SKILL_DIR/SKILL.md and do the prepare step, but skip collecting. \
Use this exact script command: $SCRIPT. Write the decisions file to $DATA/work/decisions.json. \
Never approve, claim, mark or send anything." \
  --strict-mcp-config \
  --add-dir "$DATA" "$SKILL_DIR" \
  --permission-mode default \
  --allowedTools "Edit(/$DATA/work/**)" "Bash($SCRIPT candidates:*)" \
                 "Bash($SCRIPT decide:*)" "Bash($SCRIPT review:*)" "Bash($SCRIPT status:*)" \
  --disallowedTools "Read(/$DATA/.env)" "WebFetch" "WebSearch" "Task" "Agent" \
  < /dev/null
