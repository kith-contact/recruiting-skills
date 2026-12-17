# Reading and recording in Kith ATS

Use the connector's `query` and `mutate`. Page every list with `after` until `hasNextPage` is false. If a query is refused, find the right name with `search_schema` and `describe`. Never guess.

## People on open jobs who may be due

```graphql
query Due($before: DateTime!, $after: String) {
  jobCandidates(first: 50, after: $after, filter: { jobStatuses: [OPEN], stages: [CONTACTED, REPLIED, SCREENED, SHORTLISTED, INTERVIEWING, OFFERED], lastContactBefore: $before }) {
    edges { node {
      id stage nextAction nextActionDueAt
      job { id title }
      candidate { id name email isArchived lastContact { occurredAt channel isAwaitingReply } person { id } }
    } }
    pageInfo { hasNextPage endCursor }
  }
}
```

For people waiting on an answer, use `isAwaitingReply: true` in place of `lastContactBefore`. For a next step that's due, use `nextActionDueBefore`.

## Who must not be emailed

```graphql
query DoNotMessage($after: String) {
  restrictions(first: 200, after: $after, filter: { isInForce: true, kinds: [DO_NOT_MESSAGE] }) {
    edges { node { person { id } company { id } } }
    pageInfo { hasNextPage endCursor }
  }
}
```

A rule on a company covers everyone who works there. Compare it with `person { company { id } }`.

## What was said

```graphql
query Said($person: ID!) {
  touches(first: 50, filter: { personIds: [$person] }) {
    edges { node { channel direction occurredAt body } }
  }
}
```

## Choosing by a custom field

The API saves custom fields on people but has no filter for them. Read them and choose here. Narrow the list first with a filter the API has, such as `titleContains` or `location`.

```graphql
query WithFields($after: String) {
  candidates(first: 50, after: $after, filter: { isArchived: false, hasEmail: true }) {
    edges { node {
      id name email currentTitle source salary tags
      person { id company { id } fieldValues(first: 50) { edges { node { field { key } value { text number selected isChecked } } } } }
    } }
    pageInfo { hasNextPage endCursor }
  }
}
```

## Recording a sent or received email

Record an email only once you've seen it in Sent or the inbox. A draft isn't contact. The message id makes it safe to repeat.

```graphql
mutation RecordEmail($input: RecordTouchInput!) {
  recordTouch(input: $input) { wasCreated touch { id } }
}
```

The input is `personId`, `channel: EMAIL`, `direction` (`OUTGOING` or `INCOMING`), `occurredAt`, `body`, `externalSource`, `externalId`, `externalThreadId`, and `jobId` when it was about a job. Record mail only for people already in Kith ATS, matched on their exact address. Leave personal mail alone.

Ask once whether the user wants emails recorded. Each record is a change to their workspace.

## Adding a do not message rule

```graphql
mutation StopMessaging($person: ID!, $reason: String) {
  addRestriction(input: { personId: $person, kind: DO_NOT_MESSAGE, source: PERSON_ASKED, reason: $reason }) { restriction { id } }
}
```
