# Two ways to use it

You already pay for a Claude plan. The bridge lets your agents use it, either as their main model or as a second opinion.

| | Main model | Second opinion |
|---|---|---|
| **What it is** | Claude answers every request the agent makes | Another model does the work and asks Claude when it's stuck |
| **Good for** | Writing, summarizing, sorting, planning, answering questions | Agents that run commands or use other tools |
| **Your plan's usage** | Adds up quickly | Stays small |
| **Daily cap** | Raise it to fit the job | The default of 10 is a good start |
| **You also need** | A backup model for when your plan runs out | A main model |

**Know this before you pick.** The bridge returns text. It doesn't pass tool calls back and forth, so an agent whose main model is the bridge can think and write, but it can't ask for its tools through the bridge. If your agent has to run things, use a tool-capable main model and make Claude the second opinion.

## Main model

**1. Raise the cap.** Put this in `.env` next to `compose.yml`, then run `docker compose up -d`. Pick a number that fits one person's work.

```sh
DAILY_LIMIT=100
```

**2. Point the agent at the bridge** as its default model: base URL `http://127.0.0.1:7731/v1`, model `claude-plan`, and your key.

**3. Set a backup.** When your plan or the cap runs out, the bridge answers with a 429. A framework with a fallback setting can then switch to another model by itself.

In [Hermes Agent](https://hermes-agent.nousresearch.com/docs/integrations/providers), that looks like this:

```yaml
model:
  provider: claude-plan
  default: claude-plan
fallback_model:
  provider: openrouter          # any provider you've already set up
  model: your-backup-model
providers:
  claude-plan:
    base_url: http://127.0.0.1:7731/v1
    key_env: BRIDGE_KEY         # the variable that holds your bridge key
    transport: chat_completions
    default_model: claude-plan
    discover_models: false
    request_timeout_seconds: 320
    models: [claude-plan]
```

**Good first jobs:** a morning summary, sorting an inbox you paste in, turning notes into a draft, or reviewing a plan.

## Second opinion

**1. Leave the cap alone.** Ten a day stops a stuck agent from asking the same thing all night.

**2. Keep your main model** and add the bridge as something the agent can ask. If your framework can call a second model or a script, use that. [`examples/ask.sh`](https://github.com/routerjoe/agent-subscription-bridge/blob/main/examples/ask.sh) is the simplest version.

**3. Tell the agent when to ask.** For example:

> If the same fix has failed twice, stop. Describe the problem and what you've tried to the second opinion. Compare its answer with yours before you act.

**Good first jobs:** a repair that keeps failing, a check before a risky change, or two answers that disagree.

## Stay within one person's use

Both ways draw on your own plan's limits, and Anthropic sets those for ordinary, individual use. If you hit them every week, or if other people depend on the agent, move to an [API key](https://platform.claude.com/).
