# Security policy

The tracker is a static website on GitHub Pages. It has no server, no accounts, no logins and no forms, and it doesn't collect any information from visitors. The main risks are:

- a script injected through the data files or page code (cross-site scripting)
- a link in the data that points somewhere harmful, or a short link (such as `bit.ly`) that now redirects somewhere it shouldn't
- tampering with the published data, or with the repository's automation once it has some

## Reporting a problem

**Please don't open a public issue for a security problem.** Report it privately instead:

- On GitHub: the repository's **Security** tab → **Report a vulnerability** (private vulnerability reporting)
- Or by email: [alpermnyc@gmail.com](mailto:alpermnyc@gmail.com)

Please include what you found, where (file, line or page link) and how to reproduce it. You'll get a reply within 7 days. Once it's fixed, we're glad to credit you in the fix, unless you'd rather stay anonymous.

## Supported versions

Only the live site and the `main` branch are supported. Fixes go to `main` and are published from there.

## Not a security problem

Wrong or out-of-date data isn't a security issue. Please report it with a **Data correction** issue (see [CONTRIBUTING.md](CONTRIBUTING.md)).
