# Security and privacy

Use a dedicated local Chrome profile for each authorized account. The CLI opens a debugging port on the loopback interface. Local processes with access to it can control the dedicated browser. Do not forward the port or use a shared host. Close the profile after use.

Keep the state directory outside your repository and cloud sync. Profiles may contain active sessions. Receipts, screenshots, CSV files and snapshots may contain account details or unpublished content. Avoid sharing raw terminal output. The project does not require an API key or a pasted cookie.

The default publish command previews local files. Upload and submission are distinct actions. Carefully check the account, disclosure, visibility and selected media in the browser. The platform can save drafts. If a submission is interrupted, inspect the dashboard before taking another action.

For a suspected security issue, use GitHub's private vulnerability reporting feature if available or contact the maintainer privately. Do not post credentials, private screenshots or a working exploit in public issues.
