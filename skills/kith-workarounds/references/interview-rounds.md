# First and second interviews

The eleven stages are fixed, and one covers interviewing. A person's place on a job can hold any number of interviews, each with its own name, time, status and feedback. Use those for rounds.

1. Agree the rounds for the job, such as `Round 1: Hiring manager`, `Round 2: Panel`, `Final: CEO`. Offer them as a list when booking, so the names stay the same.
2. Book with `scheduleInterview` and that name as `label`. Move the person to `INTERVIEWING` if they aren't there.
3. Work out the current round: the interview with the latest `scheduledAt` that isn't `CANCELLED`.
4. Show it on the person's card, and split the Interviewing column by it. The split is the app's own view. Moving someone between rounds means booking the next interview.
5. After each one, save `status: COMPLETED` and `feedback` with `updateInterview` and the version last read.

```graphql
query Rounds($job: ID!, $after: String) {
  jobCandidates(first: 50, after: $after, filter: { jobIds: [$job], stages: [INTERVIEWING] }) {
    edges { node {
      id version candidate { id name }
      interviews(first: 20) { edges { node { id label scheduledAt status feedback version } } }
    } }
    pageInfo { hasNextPage endCursor }
  }
}
```

The other stages can be shown under the user's own names. Their number and order stay the same.

**What it can't do:** Kith ATS's own screens and counts show one Interviewing stage.
