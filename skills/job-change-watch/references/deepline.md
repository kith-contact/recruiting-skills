# Deepline: the paid steps

Every command here spends from the user's Deepline balance. Show the price first and get a yes.

## Check

```bash
deepline billing balance
deepline run prebuilt/job-change-check --input '{"csv":"<due file>"}' --dry-run
deepline run prebuilt/job-change-check --input '{"csv":"<due file>"}' \
  --max-usd <cap from settings> --csv-out <result_file printed by due>
deepline billing balance
```

`--csv-out` needs a new file, so use the `result_file` that `due` printed. Then run
`SCRIPT ingest <result_file>`.

What it costs, from Deepline's own figures on 28 Dec 2026: $0.006 average, $0.003 median and
$0.199 at most per person (an observed price, not a quote). A test on 20 people that day cost
$0.27 in all. Tell the user the worst case (people times $0.199) as well as the average.

People with no company domain come back as `missing_input` and cost nothing. `ingest` leaves them
unchecked.

## Why ingest reads the work history itself

The check returns a status (`moved`, `no_change` and others) and the person's work history. The
status misses a move when the old job is still listed as current. In testing, someone who had
moved to a director role elsewhere still listed the old company as an advisor, and the status said
`no_change`. `ingest` decides from the history: which roles are current, when each started, and
whether the role at the recorded company is now a side role.

## Domains

For people with no domain, `due` writes `~/.job-change-watch/work/needs-domain.csv`.

```bash
deepline run prebuilt/company-to-domain-batch --input '{"csv":"<file with company_name>"}' --dry-run
deepline run prebuilt/company-to-domain-batch --input '{"csv":"<file>"}' --max-usd 1 --csv-out <new file>
```

About $0.002 a company. Show the user each result beside the company name before saving any with
`SCRIPT set-domain <linkedin_url> <domain>`. A name alone can match the wrong company.

## Watching without polling

Deepline can also watch people and companies and report only when something happens:

- `deepline_native.contact_job_changes`: $0.65 per job change found, nothing per check.
- `deepline_native.company_new_hires`: $0.175 per new hire found at a company you watch, with
  department and seniority filters.

These need a monitor deployed (`deepline monitors --help`). Offer them for a short list the
user cares most about, such as their top 20 hiring managers. Keep the regular check for the rest.
