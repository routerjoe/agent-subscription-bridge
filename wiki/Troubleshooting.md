# Troubleshooting

Start with the logs. They show times, sizes and error types, never your questions or answers.

```sh
docker compose logs bridge
```

**401, wrong key.** The agent's key has to match `secrets/bridge.key` exactly. After you change the key, run `docker compose restart bridge`.

**503, not signed in.** Run `docker compose exec bridge claude`, then `/login`.

**429, right away.** You've used the daily cap (`DAILY_LIMIT`), your plan is out of usage, or two questions are already running. The message says which.

**504, timed out.** Raise `CLAUDE_TIMEOUT`, or ask a smaller question.

**502, unknown option.** Your Claude Code version doesn't know one of the flags. Use the version in the `Dockerfile`.

**The container won't start and mentions the key.** `secrets/bridge.key` has to exist before the first start. If Docker made a folder with that name, run `docker compose down`, delete the folder, create the key and start again.

## Upgrading Claude Code

Change `CLAUDE_CODE_VERSION` in the `Dockerfile` and run `docker compose up -d --build`. Test it before you rely on it. Anthropic plans to make a mode that ignores plan sign-ins the default for this kind of use, so read the release notes first.
