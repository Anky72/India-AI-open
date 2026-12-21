# Multilingual regression report

The 50 new customer messages in eval/unseen.tsv were written before changing the parser. None matched a turn in the supplied 300 conversations or 94 harder cases after trimming and case folding. The first run used the original application from 79f918a. Commit 27ec535 contains the tests before the fixes. Both runs used the same messages, expectations, offline PIN stub and 24 December 2026 calendar, with the model disabled.

|Language|Before|After|
|---|---:|---:|
|English|2/14|14/14|
|Hinglish|4/12|12/12|
|Hindi|4/12|12/12|
|Tamil|4/12|12/12|
|Total|14/50 (28%)|50/50 (100%)|

Each row checks one customer turn. Confirmation and correction rows start with an existing proposal for tomorrow morning. Tests check the proposed action, the presence or absence of a write, and relevant fields such as date, slot and landmark. These are now regression cases. The final score does not estimate unseen production accuracy or native-language quality.

## Reproduction

Run from the project root with requirements installed. The supplied pilot data stays outside the archive. Put the original JSONL files under pack/ to run the supplied suite.

```sh
python -m pytest -q tests/test_unseen.py
python -m pytest -q
python eval/run.py --errors
```

The full local run passed 142 tests with two dependency warnings. Replay passed 300/300 supplied conversations and 94/94 harder cases. Model tests captured the redacted request and simulated the response using a mocked HTTP transport. No live model key was configured.

## Smoke test

With a fresh sandbox tenant and isolated SQLite database, the updated FastAPI server returned HTTP 200 locally. The smoke script exercised the real sandbox TMS. It exited with code 0.

```text
PASS: opener, confirm, repeated yes, one live schedule
```

This run did not change the public deployment or use the live Neon database.
