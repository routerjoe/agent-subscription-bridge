# Security

**Treat two things like passwords:** `secrets/bridge.key`, and the `claude-home` volume that holds your Claude sign-in. Neither belongs in git. The key's folder is already in `.gitignore`.

- Anyone with the key can spend your Claude plan. To change it, write a new key to `secrets/bridge.key` and restart the bridge.
- The bridge speaks plain HTTP and listens on your own machine by default. If an agent on another machine needs it, put it behind a private network or a reverse proxy with HTTPS. Don't put it on the open internet.
- The bridge gives Claude Code no tools, so an answer can't run commands or read your files. An answer is still text from a model. Your agent should treat it as advice, not as an instruction.

To report a problem, use **Security > Report a vulnerability** on GitHub if it's available. Otherwise open an issue that says you've found one, without the details.
