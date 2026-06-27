from __future__ import annotations

import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from byte_ledger_engine import ByteLedgerSuite
from byteledger import ledger, parse
from relocation_concordance_trial import (
    BLOCKERS,
    REQUIRED,
    RelocationConcordanceCase,
    relocation_concordance_accepts,
    relocation_concordance_witness,
)


class EvidencePackageTests(unittest.TestCase):
    def test_packaged_evidence_summary_and_rows_match(self) -> None:
        data = json.loads((ROOT / "evidence" / "evidence_summary.json").read_text())
        summary = data["summary"]
        self.assertEqual(data["method"], "ByteLedger")
        self.assertTrue(data["default_offline"])
        self.assertFalse(data["host_wide_scan"])
        self.assertEqual(summary["total_cases"], 384)
        self.assertEqual(summary["agreements"] + summary["witnesses"], summary["total_cases"])
        self.assertEqual(summary["raw_text_diffs"], summary["total_cases"])
        self.assertEqual(summary["installed_binaries"], 0)

        with (ROOT / "evidence" / "results.csv").open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), summary["total_cases"])
        self.assertTrue({"agreement", "witness"} <= {row["status"] for row in rows})
        for column in ["family", "id", "ledger_fields", "raw_diff", "reloc_agree", "status"]:
            self.assertIn(column, rows[0])

    def test_schema_conforming_rows_and_witnesses_are_packaged(self) -> None:
        schema = json.loads((ROOT / "schema" / "byte_offset_ledger_schema.json").read_text())
        row_required = set(schema["row_required"])
        witness_required = set(schema["witness_required"])
        ledger_rows = json.loads((ROOT / "evidence" / "byte_offset_ledger_rows.json").read_text())
        witnesses = json.loads((ROOT / "evidence" / "byte_offset_witnesses.json").read_text())

        self.assertEqual(ledger_rows["project"], "ByteLedger")
        self.assertGreaterEqual(len(ledger_rows["rows"]), 8)
        for row in ledger_rows["rows"]:
            self.assertTrue(row_required <= set(row))
            self.assertIn(row["disassembler"], {"gnu_objdump", "llvm_objdump"})
            self.assertIsInstance(row["offset"], int)
            self.assertGreater(row["byte_length"], 0)

        self.assertEqual(witnesses["project"], "ByteLedger")
        self.assertGreaterEqual(len(witnesses["witnesses"]), 2)
        for witness in witnesses["witnesses"]:
            self.assertTrue(witness_required <= set(witness))
            self.assertEqual(witness["verdict"], "witness")
            self.assertTrue(row_required <= set(witness["gnu_row"]))
            self.assertTrue(row_required <= set(witness["llvm_row"]))
            self.assertTrue(witness["raw_text_diff"])

    def test_disassembler_parser_binds_relocation_to_byte_window(self) -> None:
        transcript = """
Disassembly of section .text:
0000000000000000 <f_0>:
   0: 48 8b 05 00 00 00 00    mov    rax,QWORD PTR [rip+0x0]
                        3: R_X86_64_PC32 .data-0x4
   7: c3                      ret
"""
        rows, reloc_map, relocs = parse(transcript)
        result = ledger(rows, reloc_map)
        self.assertEqual(relocs, [(".text", 0, "R_X86_64_PC32")])
        self.assertEqual(result[0][0:3], (".text", 0, 7))
        self.assertEqual(result[0][5], ("R_X86_64_PC32",))

    def test_relocation_concordance_validator_requires_all_disassembler_facts(self) -> None:
        good = {field: True for field in REQUIRED}
        for blocker in BLOCKERS:
            good[blocker] = False
        self.assertTrue(relocation_concordance_accepts(good))

        missing_relocation = dict(good)
        missing_relocation["relocation_mask"] = False
        case = RelocationConcordanceCase(
            "unit-missing-relocation",
            "unit",
            "byteledger-unit",
            "llvm_objdump",
            missing_relocation,
            "remove relocation evidence",
            False,
        )
        self.assertFalse(relocation_concordance_accepts(case.features))
        self.assertIn("missing:relocation_mask", "|".join(relocation_concordance_witness(case, False)))

        blocked = dict(good)
        blocked["negative_control"] = True
        self.assertFalse(relocation_concordance_accepts(blocked))

    def test_extended_report_schema_is_packaged_not_regenerated(self) -> None:
        report_path = ROOT / "experiments" / "relocation_concordance_trial" / "ByteLedger_relocation_concordance_report.json"
        report = json.loads(report_path.read_text())
        quality = report["quality"]
        self.assertTrue(report["ok"])
        self.assertEqual(quality["total_decisions"], 13888)
        self.assertEqual(quality["accepted"] + quality["rejected"], quality["total_decisions"])
        self.assertFalse(quality["network_used"])
        self.assertFalse(quality["host_wide_scan"])
        for rel_path in report["paths"].values():
            self.assertTrue((ROOT.parent / rel_path).exists())

    def test_repository_engine_loads_packaged_holdout_pack(self) -> None:
        pack = ROOT / "benchmarks" / "external_samples" / "ByteLedger_relocation_concordance_holdout_pack.json"
        suite = ByteLedgerSuite.from_path(pack)
        report = suite.report()
        suite.assert_gate()
        self.assertEqual(report["project"], "ByteLedger")
        self.assertGreaterEqual(report["cases"], 320)
        self.assertGreater(report["accepted"], 0)
        self.assertGreater(report["rejected"], 0)
        self.assertGreater(report["false_accepts_by_weaker_baselines"], 0)

    def test_reviewer_surfaces_define_byte_offset_contract(self) -> None:
        contract = (ROOT / "docs" / "byte_provenance_contract.md").read_text(encoding="utf-8")
        workflow = (ROOT / "docs" / "reviewer_workflow.md").read_text(encoding="utf-8")
        schema = json.loads((ROOT / "schema" / "byte_offset_ledger_schema.json").read_text())
        fixtures = json.loads((ROOT / "fixtures" / "disassembler_delta_fixtures.json").read_text())

        for token in ["byte-ledger", "section", "offset", "relocation", "witness"]:
            self.assertIn(token, contract)
        self.assertIn("RUN_FULL_ARTIFACT.sh", workflow)
        self.assertEqual(schema["project"], "ByteLedger")
        for field in ["section", "offset", "byte_length", "mnemonic_family", "operand_shape", "relocation_class"]:
            self.assertIn(field, schema["row_required"])
        self.assertIn("ledger_row_samples", schema["evidence_links"])
        self.assertIn("witness_samples", schema["evidence_links"])

        self.assertEqual(fixtures["project"], "ByteLedger")
        fixture_rows = fixtures["fixtures"]
        self.assertGreaterEqual(len(fixture_rows), 4)
        self.assertTrue({"C1", "C2", "C3"} <= {item["claim_id"] for item in fixture_rows})
        self.assertTrue({"agreement", "witness"} <= {item["expected_verdict"] for item in fixture_rows})
        for item in fixture_rows:
            for field in ["section", "offset", "byte_length", "mnemonic_family", "operand_shape", "relocation_class"]:
                self.assertIn(field, item["ledger_fields"])


if __name__ == "__main__":
    unittest.main()
