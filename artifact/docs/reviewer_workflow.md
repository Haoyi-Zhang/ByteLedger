# ByteLedger Reviewer Workflow

This workflow is for a reviewer who wants to inspect ByteLedger without running
a local benchmark or regenerating disassembler data.

## Quick Package Check

From the repository root on a POSIX shell:

```bash
bash artifact/RUN_ARTIFACT.sh
```

On Windows, run the same underlying package checks with the reviewer-selected
Python interpreter:

```powershell
python -B artifact\package_health.py
python -B artifact\scripts\check_package.py
python -B -m unittest discover -s artifact\tests -v
```

Expected result: package health succeeds. Until public release assets are
provided, the Tool Availability fields may warn that repository, video, and DOI
links are still pending.

## Inspect The Byte-Ledger Evidence

1. Open `artifact/evidence/evidence_summary.json` and confirm the packaged
   384-case summary.
2. Open `artifact/evidence/results.csv` and inspect the aggregate campaign rows
   with `status=witness`.
3. Open `artifact/evidence/byte_offset_ledger_rows.json` for schema-conforming
   GNU/LLVM row samples and `artifact/evidence/byte_offset_witnesses.json` for
   side-by-side disagreement witnesses.
4. For each witness, read `ledger_fields` as byte-offset provenance rather than
   as a raw transcript diff.
5. Compare the schema in `artifact/schema/byte_offset_ledger_schema.json` with
   the contract in `artifact/docs/byte_provenance_contract.md`.
6. Use `artifact/fixtures/disassembler_delta_fixtures.json` to see small
   reviewer-facing examples of agreement, relocation witness, mnemonic witness,
   and interval witness cases.

## Inspect The Extended Report

Open
`artifact/experiments/relocation_concordance_trial/ByteLedger_relocation_concordance_report.json`.
This packaged report records 13,888 validation decisions and must be treated as
archival evidence unless the reviewer is using a clean cloud/reviewer machine.

Do not run `artifact/RUN_FULL_ARTIFACT.sh`,
`artifact/src/byteledger.py`, or
`artifact/scripts/run_relocation_concordance_trial.py` on the local authoring
machine. Full regeneration belongs in an isolated environment with repo, env,
data, runs, artifacts, and scratch directories separated for ByteLedger. The
full path regenerates the 384 generated-object campaign, checks it with
`artifact/scripts/verify_campaign.py`, then regenerates the extended validator
report.

## Reviewer Questions

| Question | Where to look |
|---|---|
| Does raw text differ even when byte evidence agrees? | `results.csv`, `byte_offset_ledger_rows.json`, agreement fixtures. |
| Are relocation facts bound to byte windows? | provenance contract, schema, `byte_offset_witnesses.json`, relocation fixture. |
| Can a missing disassembler fact become a witness? | unit tests and interval/mnemonic fixtures. |
| Are packaged and extended counts distinct? | artifact README, evidence summary, extended report. |
