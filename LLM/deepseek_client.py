# LLM/deepseek_client.py
import requests

from .base_client import BaseClient


class DeepSeekClient(BaseClient):
    MODEL_ALIASES = {
        # The old UI used "deepseek-v4", but the current API only accepts the
        # explicit pro/flash variants. Keep the alias so saved configs still run.
        "deepseek-v4": "deepseek-v4-pro",
    }

    def __init__(self, api_key, model="deepseek-chat"):
        self.api_key = api_key
        self.model = self.MODEL_ALIASES.get(model, model)

    def send_request(
        self,
        messages,
        temperature=0.8,
        top_p=0.8,
        max_tokens=None,
        stream=False,
        *args,
        **kwargs,
    ):
        url = "https://api.deepseek.com/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "stream": stream,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        response = requests.post(url, headers=headers, json=payload, timeout=120)
        if not response.ok:
            raise RuntimeError(
                f"DeepSeek API request failed: status={response.status_code}, body={response.text}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise RuntimeError(f"DeepSeek API returned invalid JSON: {response.text}") from exc

        choices = data.get("choices", [])
        if not choices:
            raise ValueError(f"DeepSeek API returned no choices: {data}")

        message = choices[0].get("message", {})
        content = message.get("content")
        if content is None:
            raise ValueError(f"DeepSeek API returned no message content: {data}")

        return content
