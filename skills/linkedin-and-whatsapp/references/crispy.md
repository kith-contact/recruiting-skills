# Crispy, for one to one messages through Claude

Crispy lets Claude read the user's LinkedIn inbox and send from their account. Facts checked on 17 December 2026 on Crispy's own pages: https://crispy.sh/integrations/claude, https://crispy.sh/pricing.

## Set up

1. The user makes a Crispy account and connects LinkedIn on Crispy's site. There's no free trial, so have them check the price and refund terms first.
2. In Claude: Customize, Connectors, Add, Custom. Name it Crispy and give it `https://crispy.sh/api/mcp`. They sign in through the browser. No key is needed.
3. Read the tool list and each tool's inputs before the first use.

## Each time

1. Read the conversation first. Someone may have replied since the last message in Kith ATS.
2. Draft, show and get a yes.
3. Send one at a time with `send_message`. If Crispy shows a preview, compare it with the approved text before confirming.
4. Stop at the first failure, limit or unclear result.
5. Record it in Kith ATS with Crispy's message id and `externalSource: "crispy"`.

Crispy lists a `schedule_message` tool that isn't in its default tool list. Use it only if you can see it in this session.

Crispy sets daily limits for each account. Stay well under them, with a much lower number for a new or quiet account.
