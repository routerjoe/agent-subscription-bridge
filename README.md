# second-opinion-bridge

Let your AI agent ask Claude for a second opinion, using the Claude plan you already pay for.

It's one small Python file that sits in front of [Claude Code](https://code.claude.com/docs/en/overview), Anthropic's own command-line tool. Your agent sends a question in the common OpenAI chat format. The bridge asks Claude Code once, with every tool switched off, and sends back the answer.

```
your agent  ──question + key──▶  bridge  ──▶  unmodified Claude Code  ──▶  your Claude plan
            ◀──answer or a clear error──
```

## Special thanks

**This was Steve Wasko's idea.** I was struggling with how to put the plans I was already paying for to work for my agents. Steve had already solved it, and he gave me an outline of how he did it. I handed that outline to Claude, and Claude built this version.

## Why you might want it

- **Your main agent runs on another model** and sometimes gets stuck. A different model catches different mistakes.
- **You already pay for a Claude plan** and want to use it for your own agent.
- **You want limits the agent can't talk its way around.** The daily cap lives in the bridge, not in a prompt.

## Before you start

You need Docker, a paid Claude plan, and an agent framework that accepts an OpenAI-compatible endpoint.

**This is for one person, using their own plan.** Anthropic lets you sign in to its unmodified tool with your own subscription. It doesn't allow other apps to offer Claude sign-in or to route requests through a plan on behalf of their users. So don't share your bridge, sell access to it, or build it into a product. For that, use an [API key](https://platform.claude.com/). Read [Anthropic's current rules](https://code.claude.com/docs/en/legal-and-compliance) before you rely on this, because they change. This is our reading of them, not legal advice.

This project isn't made or endorsed by Anthropic.

## Set it up

**1. Get the code and make a key.** The key is a long password that your agent has to show (a "bearer token").

```sh
git clone https://github.com/routerjoe/second-opinion-bridge.git
cd second-opinion-bridge
mkdir -m 700 secrets
openssl rand -hex 32 > secrets/bridge.key
chmod 644 secrets/bridge.key   # the container has to read it; the folder keeps other users out
```

**2. Start it.**

```sh
docker compose up -d --build
```

**3. Sign in to Claude, once.** Type `/login`, choose your Claude subscription and follow the link. Type `/exit` when you're done.

```sh
docker compose exec bridge claude
```

**4. Ask it something.**

```sh
./examples/ask.sh "Is one daily backup enough for a home lab?"
```

## Point your agent at it

| Setting | Value |
|---|---|
| Base URL | `http://127.0.0.1:7731/v1` |
| API key | the contents of `secrets/bridge.key` |
| Model | `claude-plan` for your plan's default, or a Claude Code model name such as `sonnet` |

If your agent runs in its own container, `127.0.0.1` means that container. See [Connect your agent](wiki/Connect-Your-Agent.md).

## Errors

The bridge never passes an error off as an answer.

| Code | What it means | What your agent should do |
|---|---|---|
| 401 | Missing or wrong key | Fix the key |
| 429 | Out of usage, over the daily cap, or busy | Use another model |
| 503 | Not signed in | Tell a person to sign in |
| 504 | Claude took too long | Try again later |
| 502 | Something else went wrong | Check the logs |

## Settings

Put these in a `.env` file next to `compose.yml`.

| Setting | Default | What it does |
|---|---|---|
| `DAILY_LIMIT` | `10` | Questions per day, counted in UTC. `0` turns the cap off. A restart resets the count. |
| `MAX_CONCURRENCY` | `2` | Questions at the same time |
| `CLAUDE_TIMEOUT` | `300` | Seconds to wait for an answer |

The rest are at the top of [`bridge.py`](bridge.py).

## What it doesn't do

- **No tool calls.** Claude thinks and your agent acts. Tool definitions in a request are ignored.
- **No images.** Text only.
- **No live streaming.** Clients that ask for a stream get the whole answer in one piece.
- **No memory.** Each request stands alone, so send the conversation each time.

## Learn more

- [How it works](wiki/How-It-Works.md)
- [Connect your agent](wiki/Connect-Your-Agent.md)
- [Troubleshooting](wiki/Troubleshooting.md)
- [Security](SECURITY.md)
- The story behind it is on [RouterJoe's Adventures](https://blog.routerjoe.com/)

## Work on it

The tests use a stand-in for Claude, so they need no account and no network:

```sh
python3 -m unittest discover -s tests
```

They need Python 3.11 or newer. Issues and pull requests are welcome.

## License

[MIT](LICENSE)
