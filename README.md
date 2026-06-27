# ByteLedger

ByteLedger is a tool demonstration for relocation-aware byte-window ledger. It is intended for binary-analysis maintainers who need to review a concrete software-engineering boundary: textual disassembly differences mix true binary drift with symbol and relocation formatting noise.

## What is in this repository

- `paper/` contains the ACM Tool Demonstration paper source and the single compiled paper PDF (`main.pdf`).
- `artifact/` contains the executable tool artifact, packaged evidence, reproduction entry points, the video recording script, and the archive guide.

## Reviewer quick path

```bash
bash artifact/RUN_ARTIFACT.sh
```

## Full recomputation path

```bash
bash artifact/RUN_FULL_ARTIFACT.sh
```

The default quick path is offline and project-local. It does not scan host-wide paths and does not require network access. The full recomputation path regenerates the extended validation report and is intended for a clean reviewer or cloud environment, not for local authoring-machine evidence generation.

## Evidence summary

The paper-facing packaged evidence contains 384 ELF object comparisons: 30 strict ledger agreements and 354 witness-bearing differences, with 140 relocation-sensitive rows. The packaged extended report under `artifact/experiments/relocation_concordance_trial/` contains 13,888 validation decisions: 1,935 accepted and 11,953 rejected. These are two evidence layers, not competing counts.

## Main contribution

a byte-window witness that lets reviewers compare object-code evidence without treating disassembler text as ground truth.


## External asset fields

The paper contains three release fields that must be replaced after the public assets exist:

- [BYTELEDGER-REPOSITORY-URL] -> https://github.com/Haoyi-Zhang/ByteLedger or the public mirror used for review.
- [BYTELEDGER-YOUTUBE-DEMO-URL] -> the direct YouTube video for this tool.
- [BYTELEDGER-ARCHIVE-DOI-OR-URL] -> the Zenodo DOI or stable archive URL for this repository snapshot.

The recording plan is in `artifact/demo/RECORDING.md`. The archive plan is in `artifact/archive/ARCHIVE.md`.
