# Why a job closed

`setJobStatus` takes a status and nothing else, and custom fields exist on people, companies and opportunities but not on jobs. Keep the reason as a completed task on the job.

1. Offer a fixed list: Filled by us, Filled by client, Filled by another agency, Role cancelled, On hold, We stopped working it. Ask the user for theirs.
2. On Close, create the task, complete it, then close the job.

```graphql
mutation SaveReason($job: ID!, $me: ID!, $title: String!, $detail: String) {
  createRecruitingTask(input: { jobId: $job, assigneeUserId: $me, title: $title, body: $detail }) {
    recruitingTask { id version }
  }
}
```

```graphql
mutation FinishReason($task: ID!, $version: String!) {
  resolveRecruitingTask(input: { recruitingTaskId: $task, expectedVersion: $version, outcome: DONE }) {
    recruitingTask { id status }
  }
}
```

```graphql
mutation CloseJob($job: ID!) {
  setJobStatus(input: { jobId: $job, status: CLOSED }) { job { id status } }
}
```

The title is `Close reason: Filled by client`, always with the same start. `$me` is `viewer { user { id } }`.

3. If a later step fails, keep the task id and carry on from there, so a second press doesn't make a second task.
4. To read it back, take the newest `DONE` task on the job whose title starts `Close reason: `.

```graphql
query Reasons($jobs: [ID!]!, $after: String) {
  recruitingTasks(first: 200, after: $after, filter: { jobIds: $jobs, statuses: [DONE] }) {
    edges { node { id title body resolvedAt job { id } } }
    pageInfo { hasNextPage endCursor }
  }
}
```

5. Leave these tasks out of the app's lists of finished work.

**What it can't do:** a job closed in Kith ATS itself has no reason. Show "No reason given" for those.
