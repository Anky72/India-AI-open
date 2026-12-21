import json
from pathlib import Path

import pytest


def test_pack():
    if not all(
        Path("pack", f + ".jsonl").is_file()
        for f in ("ndr_events", "sample_conversations")
    ):
        pytest.skip("private pack absent")
    events, samples = [
        list(map(json.loads, open("pack/" + f + ".jsonl")))
        for f in ("ndr_events", "sample_conversations")
    ]
    assert (len(events), len(samples)) == (2000, 300)
    assert sum(e["customer"]["preferred_language"] is None for e in events) == 613
    assert len({tuple(s["customer_turns"]) for s in samples}) == 130
