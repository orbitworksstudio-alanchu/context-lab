# Security policy

Only the latest commit on `main` is supported. This is a small student
project; fixes are best-effort.

## Reporting a vulnerability

Use GitHub's **Security → Report a vulnerability** form on this repository.
Please do not open a public issue for a vulnerability, and never include real
credentials in a report.

Relevant reports include a way to make the toolkit read files outside the
manifest root, a pack id that stays the same when the context changed, or
output that includes files the selection excluded.

## Things to know

- context-lab reads the files a manifest includes and copies selected ones
  into the rendered prompt. **Exclude secrets and personal data in the
  manifest** (for example `.env`, credentials, customer data). The toolkit
  does not scan for secrets.
- Pack files contain paths and hashes, not file contents. Rendered prompts
  (`--prompt-out`) contain file contents: treat them like the source files.
- No network access is made. Nothing is sent to an AI service.
