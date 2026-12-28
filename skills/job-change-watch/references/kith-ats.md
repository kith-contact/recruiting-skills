# Kith ATS: fill the watchlist and file the alerts

Use the Kith ATS connector's `query` tool for reads and `mutate` for writes. Run `whoami` first and
tell the user which workspace you're in.

## Import

Read each list a page at a time (`first: 50`, then `after: endCursor` while `hasNextPage`).

Placements, with their guarantee dates:

```graphql
query($a: String) {
  jobCandidates(first: 50, after: $a, filter: { stages: [HIRED] }) {
    pageInfo { hasNextPage endCursor }
    edges { node { id startDate guaranteeEndDate job { title }
      candidate { person { id name linkedinUrl title company { name website } } } } }
  }
}
```

Hiring managers and other client contacts:

```graphql
query($a: String) {
  clientContacts(first: 50, after: $a) {
    pageInfo { hasNextPage endCursor }
    edges { node { id person { id name linkedinUrl title company { name website } } } }
  }
}
```

Write `~/.job-change-watch/work/import.csv` with the columns `linkedin_url,name,company,domain,title,relation,ref`:

- `relation`: `placed` for the first list, `hiring_manager` for the second.
- `ref`: the person's `id` (it's what a task is filed on).
- `domain`: the company `website` with `https://`, `www.` and any path removed. Leave it blank
  when there's no website. Don't fill it in from the company name.
- Skip anyone with no `linkedinUrl`, and say how many you skipped.

If the user wants past candidates too, ask which ones first (a job, a grade, a date range). Most
workspaces hold far more candidates than are worth paying to check.

## Write back

Only after the user says yes to that alert. Get the member id from `viewer { user { id } }`.

```graphql
mutation($input: CreateRecruitingTaskInput!) {
  createRecruitingTask(input: $input) { __typename }
}
```

with

```json
{
  "input": {
    "personId": "<ref>",
    "assigneeUserId": "<member id>",
    "title": "Moved to <company> as <title> (<start>)",
    "body": "What changed, where it came from, and the draft message."
  }
}
```

Check the mutation's answer. Anything in `errors` means nothing was saved. Fix what the first
error names and ask again before retrying.
