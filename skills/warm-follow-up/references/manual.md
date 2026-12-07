# Sending by hand (default)

1. Run `SCRIPT page`. It writes `~/.warm-follow-up/out/send.html` with as many approved people as
   today's caps allow. It's a snapshot: make a new one after any change, and don't send by hand to
   anyone who's been pushed to HeyReach.
2. The user opens it, opens each profile, copies the text and sends it. Connected people get the
   message. Everyone else gets a connection request with the note.
3. Ask who went, and whether it was the message or a request. For each:
   `SCRIPT mark <id> sent --step message` or `--step invite`. Record them the same day. If the
   script refuses but the user really did send it (from an older page, say), add `--already`.
4. When a request is accepted: `SCRIPT mark <id> accepted`. The message goes back into the queue
   for a fresh yes.

Only record what the user says they sent.
