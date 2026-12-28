# Journal release workflow

- Commit and push each feature or feature update separately to the configured GitHub remote, even within one request. Keep unrelated user changes, local data, credentials and build outputs out of commits.
- Put Windows and Android installers in the installers directory under this repository.
- After each prompt install the latest Windows journal on this PC, preserve the database, and verify the installed executable. Rebuild first when the application changed.
