from types import SimpleNamespace as NS

from pydantic import BaseModel

from procure.common import llm
from procure.common.docs import load_table, table_for_prompt


class Ping(BaseModel):
    ok: bool


def fake_client(replies):
    replies = iter(replies)

    def create(**kwargs):
        return NS(
            usage=NS(prompt_tokens=10, completion_tokens=5),
            choices=[NS(message=NS(content=next(replies)))],
        )

    return NS(chat=NS(completions=NS(create=create)))


def test_row_numbers_match_excel(tmp_path):
    f = tmp_path / "po.csv"
    f.write_text("item_id,vendor\nGEN-01,Acme\nSWBD-01,Volt\n")
    df = load_table(str(f))
    assert list(df["_row"]) == [2, 3]
    assert "po.csv row 3: item_id=SWBD-01" in table_for_prompt(df, str(f))


def test_ask_json(monkeypatch):
    monkeypatch.setattr(llm, "_client", fake_client(['{"ok": true}']))
    reply, meta = llm.ask_json("s", "u", Ping)
    assert reply.ok
    assert meta["input_tokens"] == 10


def test_bad_json_gets_one_retry(monkeypatch):
    monkeypatch.setattr(llm, "_client", fake_client(['{"nope": 1}', '{"ok": false}']))
    reply, meta = llm.ask_json("s", "u", Ping)
    assert reply.ok is False
    assert meta["input_tokens"] == 20  # both calls counted
