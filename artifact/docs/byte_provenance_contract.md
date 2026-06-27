# ByteLedger Byte Provenance Contract

This contract defines the reviewer-visible evidence surface for ByteLedger. A
byte-ledger row is a provenance record for one disassembler-observed instruction
window, not a pretty-printed transcript line. The row keeps the byte interval as
the primary identity and treats GNU objdump and LLVM objdump text as witnesses
that can disagree while still describing the same bytes.

## Evidence Identity

Each row is identified by:

| Field | Meaning |
|---|---|
| `artifact_id` | Stable object identifier from the packaged evidence table or holdout pack. |
| `disassembler` | Producer of the view, normally `gnu_objdump` or `llvm_objdump`. |
| `section` | Binary section containing the instruction window, such as `.text`. |
| `offset` | Zero-based byte offset within `section`. |
| `byte_length` | Number of bytes covered by the instruction window. |
| `byte_hex` | Canonical lowercase hex bytes with whitespace removed. |
| `mnemonic_family` | Normalized operation family, for example `mov`, `call`, or `ret`. |
| `operand_shape` | Normalized operand category sequence rather than raw text. |
| `relocation_class` | Relocation kind bound to the byte window, or `none`. |
| `transcript_digest` | Digest of the normalized source transcript view used for replay. |

The identity rule is: two disassembler rows can be compared only when they bind
the same `section`, `offset`, and `byte_length`. ByteLedger then checks whether
the byte interval, mnemonic family, operand shape, and relocation class agree.

## Witness Semantics

ByteLedger emits an `agreement` when byte-ledger fields agree even if raw
transcript text differs. It emits a `witness` when a reviewer-relevant field
differs or when a required disassembler fact is absent. Witness rows preserve
both views so the reviewer can inspect the GNU and LLVM evidence side by side.

The default artifact is offline. Its quick path reads aggregate packaged
evidence under `artifact/evidence/results.csv`, schema-conforming row samples
under `artifact/evidence/byte_offset_ledger_rows.json`, disagreement witnesses
under `artifact/evidence/byte_offset_witnesses.json`, the extended report under
`artifact/experiments/relocation_concordance_trial`, and the holdout pack under
`artifact/benchmarks/external_samples`. It must not scan host binaries or
regenerate the disassembler campaign on the local authoring machine. The full
cloud/reviewer path may regenerate the 384 generated-object campaign and then
checks the regenerated counts against the frozen packaged table.

## Claim Links

| Claim | Contract surface |
|---|---|
| C1: raw text is an unstable contract | `raw_text_diffs` in packaged results plus agreement fixtures. |
| C2: relocation evidence changes validation | `relocation_class` and relocation-mismatch witnesses. |
| C3: byte-offset provenance is replayable | `section`, `offset`, `byte_length`, and transcript digests. |
| C4: weaker transcript baselines over-accept | extended report quality fields and weaker-baseline counters. |

This file is checked by `artifact/scripts/check_package.py`; deleting or
genericizing it should fail package health.
