# Reproducing ByteLedger

From the repository root, run:

```bash
bash artifact/RUN_ARTIFACT.sh
```

For full recomputation in a clean reviewer or cloud environment with `gcc`,
GNU `objdump`, and LLVM `llvm-objdump` available, run:

```bash
bash artifact/RUN_FULL_ARTIFACT.sh
```

Expected packaged evidence: 384 generated ELF object comparisons, 30 strict ledger agreements, 354 witness-bearing differences, and 140 relocation-sensitive rows. The full path regenerates this generated-object campaign under `artifact/experiments/campaign/` and checks its counts against the frozen packaged table.

Expected extended report: 13,888 validation decisions, 1,935 accepted and 11,953 rejected, under `artifact/experiments/relocation_concordance_trial/`. The quick path validates packaged evidence only; the full path regenerates the generated-object campaign and the extended report and should not be used as local authoring-machine evidence generation.

The packaged evidence is deterministic. Optional ecosystem experiments should be added as explicit extensions and should not replace the packaged evidence used by the paper.

If the LLVM tool is installed with a versioned executable name, ByteLedger
automatically tries common names such as `llvm-objdump-14`. Reviewers may also
set `BYTELEDGER_LLVM_OBJDUMP=/path/to/llvm-objdump` or
`BYTELEDGER_GNU_OBJDUMP=/path/to/objdump` before running the full path.
