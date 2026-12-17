---
name: kith-workarounds
description: "Add custom field filters, a reason a job closed, or separate interview rounds to an app built on Kith ATS, where the API has no direct support. Use when building or changing your own ATS on Kith and you need to filter by a custom field, source, salary or folder, record why a job closed, or track first and second interviews within the fixed stages."
---

# Working round gaps in Kith ATS

Three patterns for an app on the Kith ATS API. Each keeps every record in Kith ATS.

**Check first.** The API changes. These gaps were checked on 17 December 2026. Before building, read https://docs.kith.contact/schemas/ats.graphql, or use the connector's `search_schema` and `describe`. If the API now supports it directly, use that and tell the user.

| The user wants | Read | In short |
| --- | --- | --- |
| Filter by a custom field, source or salary | `references/filters.md` | Narrow in the API, then filter in the app |
| Say why a job closed | `references/close-reason.md` | A completed task on the job, with a fixed title |
| First and second interviews | `references/interview-rounds.md` | Several interviews on one person, with agreed names |

## How to work

1. Ask which of the three they need and what they'd do with it. Build only that.
2. Read the app's own instructions and existing screens, and follow their patterns.
3. Ask before writing practice records to a real workspace.
4. Tell the user what the pattern can't do. Each file lists it.
