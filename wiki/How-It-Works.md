# How it works

1. Your agent sends a question to `/v1/chat/completions` and shows its key.
2. The bridge checks the key, the daily cap and how many questions are already running.
3. It turns the conversation into one block of text. If that's too long, the oldest messages are dropped first and the instructions are kept.
4. It makes an empty folder, runs Claude Code there once, and deletes the folder.
5. It checks whether Claude Code returned an answer or an error, and sends back the right one.

## Why the unmodified tool

Anthropic lets you sign in to Claude Code with your own plan. It doesn't let other apps use that sign-in directly. So the bridge never touches your sign-in. It starts Anthropic's own program, and that program does the talking.

## Think, don't act

Claude Code is a full coding agent. The bridge starts it with these flags so that it can only answer:

| Flag | Why |
|---|---|
| `--tools ""` | No commands, files or web |
| `--max-turns 1` | One answer, then stop |
| `--strict-mcp-config` | No outside tool servers |
| `--safe-mode` | No hooks, skills, plugins or `CLAUDE.md` files |
| `--no-session-persistence` | Doesn't save the conversation |

Your agent framework stays in charge of tools. Otherwise two agents are trying to drive.

## Errors stay errors

"You've hit your limit" is a sentence, and an agent will act on a sentence. The bridge looks at Claude Code's own error flag and turns failures into standard codes: 429 for "try someone else" and 503 for "get a person."

It decides between the codes by looking for words in the error message. If Anthropic changes the wording, you may see a 502 instead. You still won't get an error dressed up as an answer.

## The cap

The default is 10 questions a day. It lives in the bridge, so an agent stuck in a loop can't argue with it. The count is kept in memory, so restarting the bridge resets it.
