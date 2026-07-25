# Privacy and data handling

InsightDispatch is designed to make every external data transfer deliberate.

## Default local workflow

Without `--ai` or `--slack`, the selected CSV stays on the machine. pandas reads it locally, Matplotlib renders the chart locally, and the Markdown report is written to the selected output directory.

The generated local report may contain leading categorical values. Treat the report and chart with the same sensitivity as the source dataset.

## Groq boundary

`--ai` sends an aggregate JSON profile to Groq. It includes:

- the source filename;
- column names and inferred data types;
- processed row, column, duplicate, and missing-value counts;
- per-column missing and distinct-value counts; and
- mean, median, standard deviation, minimum, and maximum for numeric columns.

Raw CSV rows are never placed in the prompt. Leading categorical labels are excluded unless `--share-category-values` is also supplied. Category labels can contain names, email addresses, customer IDs, or other personal data, so use that option only after reviewing the dataset and applicable policy.

At most 50 column profiles are sent to limit payload size. Provider retention and processing are governed by the terms of the configured Groq account.

## Slack boundary

`--slack` sends the complete Markdown report to the configured channel. The generated chart is uploaded when one exists. Reports above the safe inline-message threshold are uploaded as a Markdown file instead.

Because the local report includes leading category labels, review it before delivery when the dataset contains sensitive information. Channel membership, workspace retention, and connected Slack apps can all affect who can access the result.

## Credential handling

- Keep `.env` untracked; it is ignored by Git.
- Prefer narrowly scoped bot credentials and dedicated channels.
- Never paste credentials into commands, issues, screenshots, datasets, or reports.
- InsightDispatch validates credentials but never prints their values or prefixes.
- If a credential is exposed, revoke and rotate it immediately.

## Operational checklist

Before using a remote integration:

1. Confirm that policy permits the data to leave the machine.
2. Review filenames and column names for sensitive content.
3. Run once locally and inspect the Markdown report and chart.
4. Verify the destination account and Slack channel.
5. Use `--share-category-values` only when its additional disclosure is acceptable.
