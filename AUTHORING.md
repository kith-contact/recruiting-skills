# Adding a skill

[README.md](README.md) is the page recruiters see. Keep it in plain language.

## Layout

```
index.json               # catalog of skills
skills/
  <name>/
    SKILL.md             # the workflow the agent follows
    README.md            # short overview for people
    references/          # detail the agent reads only when needed
    scripts/             # anything that must behave the same every time
    templates/           # files copied into the user's own folder
tests/                   # one test file per skill
```

## Rules

1. Add the skill to `index.json` and to the table in `README.md`.
2. Keep the email call to action at the top and bottom of the root README and each skill README.
3. Personal data and keys live in the user's home folder, never in this repository.
4. Anything that contacts a person or changes an outside system waits for an explicit yes, and is a
   dry run by default.
5. Examples use invented people and companies.
6. Say what has and hasn't been tested.
7. A skill for Kith ATS also goes in `.claude-plugin/marketplace.json`, so it installs with the others. Use only
   `name` and `description` in its front matter: the Claude app refuses most other keys.
8. Run `python3 -m unittest discover -s tests` before you commit.
