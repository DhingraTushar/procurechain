# checks .env + key actually work.  usage: python -m scripts.smoke_llm

from pydantic import BaseModel

from procure.common.llm import MODEL, ask_json


class Ping(BaseModel):
    ok: bool


if not MODEL:
    raise SystemExit("LLM_MODEL not set, check your .env")

reply, meta = ask_json("You are a health check.", 'Return {"ok": true}.', Ping)
print(reply, meta)
