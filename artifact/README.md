# ByteLedger artifact

This artifact supports the ByteLedger Tool Demonstration. It targets binary-analysis maintainers and checks relocation-aware byte-window ledger.

## Quick check

```bash
# from the repository root
bash artifact/RUN_ARTIFACT.sh
```

## Full recomputation path

```bash
# from the repository root, in a clean reviewer/cloud environment
bash artifact/RUN_FULL_ARTIFACT.sh
```

## Optional figure regeneration

Paper figures are already packaged. To regenerate them from the frozen evidence
summary, install the optional plotting dependency and run:

```bash
python -m pip install -r artifact/requirements.txt
python -B artifact/scripts/plot.py
```

## Packaged evidence

The paper-facing packaged evidence contains 384 generated ELF object comparisons: 30 strict ledger agreements and 354 witness-bearing differences, with 140 relocation-sensitive rows. `evidence/results.csv` is the aggregate campaign table used for the paper counts. `evidence/byte_offset_ledger_rows.json` and `evidence/byte_offset_witnesses.json` provide schema-conforming row and witness examples for reviewer inspection. The packaged extended report contains 13,888 validation decisions: 1,935 accepted and 11,953 rejected. These are two evidence layers, not competing counts.

## Reviewer-facing contract surfaces

ByteLedger exposes the evidence contract directly rather than relying only on
aggregate counts:

- `docs/byte_provenance_contract.md` defines byte-ledger row identity, witness
  semantics, and claim links.
- `schema/byte_offset_ledger_schema.json` defines the byte-offset ledger row and
  witness fields checked by package health.
- `fixtures/disassembler_delta_fixtures.json` provides small
  disassembler-delta examples for text churn, relocation witnesses, mnemonic
  normalization, and byte-interval guardrails.
- `docs/reviewer_workflow.md` maps the quick package check to evidence files
  without asking reviewers to run local full experiments.

## Representative witness

a relocation-shaped difference whose byte interval and operand form are preserved even when objdump text changes.

## Network and host-scan policy

The default artifact uses packaged fixtures and local evidence only. It does not perform network access and does not scan the host outside the repository tree. The full recomputation path should be run only in a clean reviewer or cloud environment: it regenerates the 384 generated-object campaign, checks it against the frozen packaged counts, and then regenerates the extended report.
