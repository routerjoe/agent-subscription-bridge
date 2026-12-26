# agent-subscription-bridge

**You already pay for Claude. Put that plan to work for your AI agents.**

Use Claude as an agent's main model, as a second opinion when it's stuck, or both.

It's one small Python file that sits in front of [Claude Code](https://code.claude.com/docs/en/overview), Anthropic's own command-line tool. Your agent sends a question in the common OpenAI chat format. The bridge asks Claude Code once, with every tool switched off, and sends back the answer.

```
your agent  ──question + key──▶  bridge  ──▶  unmodified Claude Code  ──▶  your Claude plan
            ◀──answer or a clear error──
```

## Special thanks

**This was Steve Wasko's idea ([@sjwasko](https://github.com/sjwasko)).** I was struggling with how to put the plans I was already paying for to work for my agents. Steve had already solved it, and he gave me an outline of how he did it. I handed that outline to Claude, and Claude built this version.

## Two ways to use it

| | Main model | Second opinion |
|---|---|---|
| **What it is** | Claude answers every request the agent makes | Another model does the work and asks Claude when it's stuck |
| **Good for** | Writing, summarizing, sorting, planning, answering questions | Agents that run commands or use other tools |
| **Daily cap** | Raise it to fit the job | The default of 10 is a good start |

The bridge returns text and doesn't pass tool calls, which is why the second column exists. **[Use cases](wiki/Use-Cases.md)** has the steps for each one.

Either way, the daily cap lives in the bridge, not in a prompt, so an agent can't talk its way around it.

## Before you start

You need Docker, a paid Claude plan, and an agent framework that accepts an OpenAI-compatible endpoint.

**This is for one person, using their own plan.** Anthropic lets you sign in to its unmodified tool with your own subscription. It doesn't allow other apps to offer Claude sign-in or to route requests through a plan on behalf of their users. So don't share your bridge, sell access to it, or build it into a product. For that, use an [API key](https://platform.claude.com/). Read [Anthropic's current rules](https://code.claude.com/docs/en/legal-and-compliance) before you rely on this, because they change. This is our reading of them, not legal advice.

This project isn't made or endorsed by Anthropic.

## Set it up

**1. Get the code and make a key.** The key is a long password that your agent has to show (a "bearer token").

```sh
git clone https://github.com/routerjoe/agent-subscription-bridge.git
cd agent-subscription-bridge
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
| `DAILY_LIMIT` | `10` | Questions per day, counted in UTC. Raise it if Claude is your main model. `0` turns the cap off. A restart resets the count. |
| `MAX_CONCURRENCY` | `2` | Questions at the same time |
| `CLAUDE_TIMEOUT` | `300` | Seconds to wait for an answer |

The rest are at the top of [`bridge.py`](bridge.py).

## What it doesn't do

- **No tool calls.** Claude thinks and your agent acts. Tool definitions in a request are ignored.
- **No images.** Text only.
- **No live streaming.** Clients that ask for a stream get the whole answer in one piece.
- **No memory.** Each request stands alone, so send the conversation each time.

## Learn more

- [Use cases: main model and second opinion](wiki/Use-Cases.md)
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

## Contributors

- **Steve Wasko** ([@sjwasko](https://github.com/sjwasko)): the original idea, and the outline this was built from
- **Joe Nolan** ([@routerjoe](https://github.com/routerjoe)): brought the idea into his own setup, and maintains this project
- **Claude**: wrote the code and the docs, working from Steve's outline and Joe's direction

## License

[MIT](LICENSE)
