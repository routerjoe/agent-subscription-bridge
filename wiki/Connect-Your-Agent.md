# Connect your agent

Any framework that accepts an OpenAI-compatible endpoint should work. It needs three things: the base URL, the key, and the model name `claude-plan`.

## Same machine

Use `http://127.0.0.1:7731/v1`.

## Agent in another container

Inside a container, `127.0.0.1` is that container. Put both on a shared Docker network instead:

```sh
docker network create agents
```

Then create `compose.override.yml` next to `compose.yml`:

```yaml
services:
  bridge:
    networks: [default, agents]
networks:
  agents:
    external: true
```

Run `docker compose up -d`, add your agent's container to the `agents` network, and use `http://bridge:7731/v1`.

## Python

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:7731/v1", api_key=open("secrets/bridge.key").read().strip())
answer = client.chat.completions.create(
    model="claude-plan",
    messages=[{"role": "user", "content": "Here's my plan. What am I missing?"}],
)
print(answer.choices[0].message.content)
```

The OpenAI library retries a 429 on its own. Pass `max_retries=0` if you'd rather go straight to your backup model.

## Use it as a second opinion

This works best as something your agent asks when it's stuck, not as the model behind every step. Tell your agent when to ask, for example: "If the same fix has failed twice, describe the problem to the second opinion and compare its answer with yours before you act."
