# Security

This library is experimental. Send reports for the current `main` branch, or include the older revision where you found the problem.

## Report a vulnerability

Use [GitHub's private vulnerability reporting form](https://github.com/magimetal/blood-codemode/security/advisories/new). If the form is not available, open an issue asking for a private contact. Do not include the vulnerability details in that issue.

Include the affected commit, Blood version, operating system and steps to reproduce the problem with synthetic data. Remove credentials and private content from logs.

## Known limits

- Code Mode starts a child process to run each script. This isolates JavaScript engine crashes. It is not an operating system sandbox.
- The child starts with an empty environment. The caller owns the host functions, their permissions and any approval prompts.
- Report problems in the vendored PsychoScript engine here too. See the [vendor notes](vendor/psychoscript/VENDOR.md) for its upstream revision and local changes.
