# Closeout Desk

Project led by Shauryalok Upadhyay

Closeout Desk checks a synthetic service job before a reviewer exports it. Each reading links back to the exact note and line. Missing, invalid or conflicting readings block approval rather than being guessed away.

## Try it locally

Requires Python 3.10+ and no dependencies.

```sh
python3 closeout.py inspect fixtures/blocked.json
python3 closeout.py inspect fixtures/ready.json
```

Copy the `revision` value from the `fixtures/ready.json` report. Replace `PASTE_REVISION_HERE` with that value before running the next block.

```sh
REVISION='PASTE_REVISION_HERE'
python3 closeout.py approve fixtures/ready.json --reviewed-revision "$REVISION" --reviewer "Demo reviewer" > approval.json
python3 closeout.py export fixtures/ready.json --receipt approval.json
python3 -m unittest discover -s tests -v
```

Try the same receipt with `fixtures/conflict.json`: export must fail because the evidence changed after review. Re-inspecting that fixture cites both competing readings.

## Scope

This is a deterministic portfolio demo, not an HVAC diagnostic or an invoice system. Its example fields and ranges are demo rules, not equipment guidance. Inputs use explicit `field = number unit` lines; this version does not extract readings from prose or images, and units aren't converted. Approval receipts bind to the exact input, but are unsigned local artifacts, not authentication or tamper-proof proof of approval. Keep real work orders and customer data out of the demo.

## How the gate was checked

Run `python3 evaluate.py` to compare the evidence gate with a checklist that only
checks whether each field was mentioned. On 12 hand-labeled synthetic cases, the
checklist incorrectly cleared 5 of 7 blocked jobs; the evidence gate matched all
12 labels. The cases exercise missing readings, wrong units, conflicts, duplicate
agreement and demo boundaries. This is a regression exercise, not a field study
or a claim about real service accuracy.
