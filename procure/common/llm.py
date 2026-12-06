"""All model calls go through ask_json(). Config lives in .env."""

import json
import os
import time
from typing import TypeVar

from dotenv import load_dotenv
from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam
from pydantic import BaseModel, ValidationError

load_dotenv()

MODEL = os.getenv("LLM_MODEL", "")
PRICE_IN = float(os.getenv("PRICE_IN_PER_MTOK") or 0)
PRICE_OUT = float(os.getenv("PRICE_OUT_PER_MTOK") or 0)

T = TypeVar("T", bound=BaseModel)

_client = None


def _get_client():
    # lazy so tests/CI can import this without a key
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=os.getenv("LLM_BASE_URL") or None,
            api_key=os.getenv("LLM_API_KEY") or "missing",
            timeout=90,  # free tier can hang; fail loudly instead
            max_retries=2,
        )
    return _client


def ask_json(system: str, user: str, schema: type[T], retries: int = 1) -> tuple[T, dict]:
    """Returns (parsed, meta). meta has the same fields as RunMeta."""
    system += "\n\nReply with only a JSON object matching this schema:\n"
    system += json.dumps(schema.model_json_schema())
    messages: list[ChatCompletionMessageParam] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    tok_in = tok_out = 0
    t0 = time.time()

    for attempt in range(retries + 1):
        resp = _get_client().chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
        if resp.usage:
            tok_in += resp.usage.prompt_tokens or 0
            tok_out += resp.usage.completion_tokens or 0

        text = resp.choices[0].message.content or ""
        try:
            parsed = schema.model_validate_json(text)
        except ValidationError as e:
            if attempt == retries:
                raise
            # give it one chance to fix its own output
            messages.append({"role": "assistant", "content": text})
            messages.append(
                {
                    "role": "user",
                    "content": f"Invalid JSON for the schema: {e}. Try again, JSON only.",
                }
            )
            continue

        cost = tok_in / 1e6 * PRICE_IN + tok_out / 1e6 * PRICE_OUT
        meta = {
            "model": MODEL,
            "latency_s": round(time.time() - t0, 2),
            "input_tokens": tok_in,
            "output_tokens": tok_out,
            "est_cost_usd": round(cost, 5),
        }
        return parsed, meta

    raise RuntimeError("unreachable")  # loop always returns or raises
