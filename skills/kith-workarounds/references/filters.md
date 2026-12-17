# Filtering by a custom field

`candidates` and `people` have no filter for custom fields, source, salary or tags. The app reads people and filters them itself.

1. **Narrow in the API first** with what it does filter: `titleContains`, `location`, `currentCompany`, `ownerIds`, `availability`, `isFavourite`, `lastContactBefore`, `hasEmail`, `isArchived`.
2. **Ask for less.** Read only what the list and the filter show. Open the rest when a person is clicked.
3. **Read pages one after another**, 200 rows at most, and show rows as they arrive with a count of how many are read.
4. **Keep them in memory** while the app is open, so a second filter is instant. Read again on a refresh button. Don't save people to the browser's storage or another database.
5. **After an edit**, change that one row in memory.

```graphql
query PeopleToFilter($after: String, $title: String) {
  candidates(first: 200, after: $after, filter: { isArchived: false, titleContains: $title }) {
    edges { node {
      id name currentTitle currentCompany source salary tags
      person { id fieldValues(first: 20) { edges { node { field { key } value { text number selected isChecked } } } } }
    } }
    pageInfo { hasNextPage endCursor }
  }
}
```

If the API answers that a query is too complex, ask for fewer rows a page. `salary` and `source` on a candidate are free text. To filter on a range or a fixed list, keep them in a `CURRENCY` or `SELECT` custom field.

**What it can't do:** the first load still reads everyone the API filter lets through, so it slows as the workspace grows.
