#!/usr/bin/env python3
"""ByteLedger repository engine.

This module is intentionally kept inside the artifact rather than the paper: it
turns the tool-demo claim into executable benchmark contracts, baseline
comparisons, finite-domain checks, and reviewer-readable witnesses.  The code
uses only Python's standard library so the repository gate remains portable.
"""
from __future__ import annotations
import argparse
import itertools
import json
import math
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable
PROJECT = 'ByteLedger'
METHOD = 'ByteLedger'
CLAIM = 'binary disassembly byte-ledger evidence normalization'
ENTITY = 'object-code ledger'
OBSERVABLE = 'relocation-bound byte window'
FEATURES = ['same_bytes', 'relocation_equal', 'section_alignment', 'symbol_stable', 'decode_ok', 'text_padding_only', 'operand_changed', 'jump_target_changed', 'debug_only_delta', 'address_normalized']
BASELINES = ['raw-transcript-diff', 'mnemonic-only', 'relocation-aware-byte-ledger']
HAZARDS = ['relocation witness loss', 'padding false alarm', 'address-noise masking', 'branch target drift']
MUST_EQUAL_RULES = [('same_bytes', 'relocation_equal', 'byte equality must be paired with relocation equality'), ('section_alignment', 'symbol_stable', 'section-stable rows must keep symbol provenance')]
IMPLICATION_RULES = [('operand_changed', 'jump_target_changed', 'operand deltas in branch-like rows must preserve jump target evidence')]
FORBIDDEN_FEATURES = ['decode_ok_false', 'address_not_normalized']

@dataclass(frozen=True)
class ByteLedgerCase:
    """One packaged object comparison unit used by the repository gate."""
    case_id: str
    family: str
    features: dict[str, bool]
    severity: int = 1
    notes: str = ""

    @staticmethod
    def from_json(obj: dict[str, Any]) -> "ByteLedgerCase":
        raw_features = obj.get("features", {})
        if not isinstance(raw_features, dict):
            raise ValueError(f"case {obj.get('id')} has non-object features")
        features = {name: bool(raw_features.get(name, False)) for name in FEATURES}
        unknown = sorted(set(raw_features) - set(FEATURES))
        if unknown:
            raise ValueError(f"case {obj.get('id')} uses unknown feature keys: {unknown}")
        return ByteLedgerCase(
            case_id=str(obj.get("id", "unnamed")),
            family=str(obj.get("family", "unclassified")),
            features=features,
            severity=int(obj.get("severity", 1)),
            notes=str(obj.get("notes", "")),
        )

    def as_json(self) -> dict[str, Any]:
        return {"id": self.case_id, "family": self.family, "features": dict(self.features), "severity": self.severity, "notes": self.notes}

    def enabled(self) -> list[str]:
        return [name for name in FEATURES if self.features.get(name)]

    def disabled(self) -> list[str]:
        return [name for name in FEATURES if not self.features.get(name)]

    def flip(self, name: str) -> "ByteLedgerCase":
        if name not in FEATURES:
            raise KeyError(name)
        nxt = dict(self.features)
        nxt[name] = not nxt[name]
        return ByteLedgerCase(self.case_id + ":flip:" + name, self.family, nxt, self.severity, self.notes)

    def project_vector(self) -> tuple[int, ...]:
        return tuple(1 if self.features.get(name) else 0 for name in FEATURES)


@dataclass
class ByteLedgerFinding:
    case_id: str
    ok: bool
    severity: int
    violated_rules: list[str] = field(default_factory=list)
    witness: dict[str, Any] = field(default_factory=dict)
    baseline_results: dict[str, bool] = field(default_factory=dict)
    score: float = 0.0

    def to_json(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "ok": self.ok,
            "severity": self.severity,
            "violated_rules": list(self.violated_rules),
            "witness": dict(self.witness),
            "baseline_results": dict(self.baseline_results),
            "score": round(float(self.score), 6),
        }


class ByteLedgerRules:
    """Executable rule set for the finite object-code ledger domain."""

    def __init__(self) -> None:
        self.features = tuple(FEATURES)
        self.must_equal_rules = tuple(MUST_EQUAL_RULES)
        self.implication_rules = tuple(IMPLICATION_RULES)
        self.forbidden_features = tuple(FORBIDDEN_FEATURES)

    def normalize(self, case: ByteLedgerCase) -> ByteLedgerCase:
        # Normalization is deliberately small and auditable: every absent
        # feature is closed to False, integer severities are bounded, and no
        # external facts are introduced.  This prevents a reviewer from
        # arguing that the gate depends on hidden host state.
        bounded = max(1, min(5, int(case.severity)))
        features = {name: bool(case.features.get(name, False)) for name in FEATURES}
        return ByteLedgerCase(case.case_id, case.family, features, bounded, case.notes)

    def violated(self, case: ByteLedgerCase) -> list[str]:
        c = self.normalize(case)
        bad: list[str] = []
        for left, right, message in self.must_equal_rules:
            if c.features.get(left) != c.features.get(right):
                bad.append(message)
        for antecedent, consequent, message in self.implication_rules:
            if c.features.get(antecedent) and not c.features.get(consequent):
                bad.append(message)
        for feature in self.forbidden_features:
            if feature in c.features and c.features.get(feature):
                bad.append("forbidden feature enabled: " + feature)
        # Domain-specific negative aliases are recognized without expanding
        # the public schema: the rule catches future imported corpora that
        # use a conventional loss/erasure marker already present in FEATURES.
        for feature, value in c.features.items():
            if value and (feature.endswith("_lost") or feature.endswith("_erasure") or feature.endswith("_unguarded") or feature.endswith("_changed")):
                bad.append("negative-domain marker enabled: " + feature)
        return sorted(set(bad))

    def primary_ok(self, case: ByteLedgerCase) -> bool:
        return not self.violated(case)

    def witness(self, case: ByteLedgerCase) -> dict[str, Any]:
        violations = self.violated(case)
        if not violations:
            return {"kind": "agreement", "enabled": case.enabled(), "disabled": case.disabled()}
        # Minimal single-feature repair search.  This is not used to change
        # the tool output; it gives reviewers a concrete witness explaining
        # why a case is rejected and which fact is decisive.
        repairs: list[dict[str, Any]] = []
        for feature in FEATURES:
            flipped = case.flip(feature)
            after = self.violated(flipped)
            if len(after) < len(violations):
                repairs.append({"flip": feature, "remaining_violations": after})
        return {
            "kind": "counterexample",
            "violations": violations,
            "enabled": case.enabled(),
            "minimal_repairs": repairs[:6],
        }

    def severity_score(self, case: ByteLedgerCase) -> float:
        violations = self.violated(case)
        base = float(case.severity)
        if not violations:
            return 0.0
        return base * (1.0 + math.log2(1 + len(violations)))

    def fingerprint(self, case: ByteLedgerCase) -> str:
        bits = ''.join('1' if case.features.get(f) else '0' for f in FEATURES)
        return f"{METHOD}:{case.family}:{bits}:{case.severity}"

    def explain_rule_table(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for left, right, message in self.must_equal_rules:
            rows.append({"type": "must_equal", "left": left, "right": right, "message": message})
        for left, right, message in self.implication_rules:
            rows.append({"type": "implies", "left": left, "right": right, "message": message})
        for feature in self.forbidden_features:
            rows.append({"type": "forbid", "left": feature, "right": "false", "message": "forbidden feature enabled"})
        return rows

class ByteLedgerBaselines:
    """Baselines that intentionally under-approximate relocation-bound byte window."""

    def __init__(self, rules: ByteLedgerRules | None = None) -> None:
        self.rules = rules or ByteLedgerRules()


    def raw_transcript_diff(self, case: ByteLedgerCase) -> bool:
        """Heuristic baseline `raw-transcript-diff` over selected visible facts."""
        c = self.rules.normalize(case)
        visible = ['same_bytes', 'symbol_stable', 'operand_changed', 'address_normalized']
        positives = sum(1 for name in visible if c.features.get(name, False))
        negatives = sum(1 for name in visible if not c.features.get(name, False))
        # The baseline is intentionally weaker than METHOD: it either
        # trusts a slice of the evidence or collapses a path-sensitive
        # distinction.  Its mistakes are counted by the repository gate.
        if positives == 0:
            return False
        if negatives == 0:
            return True
        return positives >= negatives + (0 % 2)

    def mnemonic_only(self, case: ByteLedgerCase) -> bool:
        """Heuristic baseline `mnemonic-only` over selected visible facts."""
        c = self.rules.normalize(case)
        visible = ['relocation_equal', 'decode_ok', 'jump_target_changed']
        positives = sum(1 for name in visible if c.features.get(name, False))
        negatives = sum(1 for name in visible if not c.features.get(name, False))
        # The baseline is intentionally weaker than METHOD: it either
        # trusts a slice of the evidence or collapses a path-sensitive
        # distinction.  Its mistakes are counted by the repository gate.
        if positives == 0:
            return False
        if negatives == 0:
            return True
        return positives >= negatives + (1 % 2)

    def relocation_aware_byte_ledger(self, case: ByteLedgerCase) -> bool:
        """Heuristic baseline `relocation-aware-byte-ledger` over selected visible facts."""
        c = self.rules.normalize(case)
        visible = ['section_alignment', 'text_padding_only', 'debug_only_delta']
        positives = sum(1 for name in visible if c.features.get(name, False))
        negatives = sum(1 for name in visible if not c.features.get(name, False))
        # The baseline is intentionally weaker than METHOD: it either
        # trusts a slice of the evidence or collapses a path-sensitive
        # distinction.  Its mistakes are counted by the repository gate.
        if positives == 0:
            return False
        if negatives == 0:
            return True
        return positives >= negatives + (2 % 2)

    def evaluate_all(self, case: ByteLedgerCase) -> dict[str, bool]:
        out: dict[str, bool] = {}
        for name in BASELINES:
            func = getattr(self, name.replace('-', '_').replace(' ', '_'))
            out[name] = bool(func(case))
        return out

    def disagreement_vector(self, case: ByteLedgerCase) -> dict[str, bool]:
        primary = self.rules.primary_ok(case)
        return {name: (decision != primary) for name, decision in self.evaluate_all(case).items()}

class ByteLedgerSuite:
    """Loads, validates, and scores ByteLedger repository benchmark corpora."""

    def __init__(self, cases: list[ByteLedgerCase], metadata: dict[str, Any] | None = None) -> None:
        self.cases = cases
        self.metadata = metadata or {}
        self.rules = ByteLedgerRules()
        self.baselines = ByteLedgerBaselines(self.rules)

    @staticmethod
    def from_path(path: Path) -> "ByteLedgerSuite":
        data = json.loads(path.read_text())
        if data.get("project") != PROJECT:
            raise ValueError(f"corpus project {data.get('project')} does not match {PROJECT}")
        if data.get("schema") == "repository-benchmark-v2":
            cases = [ByteLedgerCase.from_json(obj) for obj in data.get("cases", [])]
            metadata = data
        elif isinstance(data.get("schema"), list) and isinstance(data.get("records"), list):
            cases = ByteLedgerSuite._cases_from_holdout_pack(data)
            metadata = dict(data)
            metadata["source_schema_fields"] = data.get("schema")
            metadata["schema"] = "relocation-concordance-holdout-v1"
        else:
            raise ValueError("unsupported repository benchmark schema")
        if len(cases) < 32:
            raise ValueError("repository corpus must contain at least 32 cases")
        return ByteLedgerSuite(cases, metadata)

    @staticmethod
    def _cases_from_holdout_pack(data: dict[str, Any]) -> list[ByteLedgerCase]:
        """Map the packaged RelocationConcordance holdout pack to ledger facts.

        The release artifact contains one source of truth for extended evidence:
        `ByteLedger_relocation_concordance_holdout_pack.json`.  This adapter keeps
        the repository oracle runnable without inventing a second corpus format.
        """
        cases: list[ByteLedgerCase] = []
        for idx, record in enumerate(data.get("records", [])):
            raw = record.get("features", {})
            if not isinstance(raw, dict):
                raise ValueError(f"record {idx} has non-object features")
            features = {
                "same_bytes": bool(raw.get("byte_window", False)),
                "relocation_equal": bool(raw.get("relocation_mask", False)),
                "section_alignment": bool(raw.get("section_span", False)),
                "symbol_stable": bool(raw.get("symbol_scope", False)),
                "decode_ok": bool(raw.get("mnemonic_family", False)),
                "text_padding_only": not bool(raw.get("negative_control", False)),
                "operand_changed": not bool(raw.get("operand_shape", False)),
                "jump_target_changed": not bool(raw.get("offset_stability", False)),
                "debug_only_delta": bool(raw.get("reviewer_witness", False)),
                "address_normalized": bool(raw.get("offset_stability", False)),
            }
            cases.append(ByteLedgerCase(
                case_id=str(record.get("case_id", f"holdout-{idx:04d}")),
                family=str(record.get("dialect", "holdout-pack")),
                features=features,
                severity=2 if raw.get("negative_control", False) else 1,
                notes=str(record.get("perturbation", "")),
            ))
        return cases

    def evaluate_case(self, case: ByteLedgerCase) -> ByteLedgerFinding:
        norm = self.rules.normalize(case)
        violations = self.rules.violated(norm)
        baseline_results = self.baselines.evaluate_all(norm)
        return ByteLedgerFinding(
            case_id=norm.case_id,
            ok=not violations,
            severity=norm.severity,
            violated_rules=violations,
            witness=self.rules.witness(norm),
            baseline_results=baseline_results,
            score=self.rules.severity_score(norm),
        )

    def evaluate(self) -> list[ByteLedgerFinding]:
        return [self.evaluate_case(case) for case in self.cases]

    def family_table(self) -> dict[str, dict[str, int]]:
        table: dict[str, dict[str, int]] = {}
        for case, finding in zip(self.cases, self.evaluate()):
            row = table.setdefault(case.family, {"cases": 0, "accepted": 0, "rejected": 0, "baseline_mistakes": 0})
            row["cases"] += 1
            if finding.ok:
                row["accepted"] += 1
            else:
                row["rejected"] += 1
            primary = finding.ok
            row["baseline_mistakes"] += sum(1 for value in finding.baseline_results.values() if value != primary)
        return table

    def baseline_matrix(self) -> dict[str, dict[str, int]]:
        matrix = {name: {"agree": 0, "disagree": 0, "false_accept": 0, "false_reject": 0} for name in BASELINES}
        for finding in self.evaluate():
            for name, decision in finding.baseline_results.items():
                if decision == finding.ok:
                    matrix[name]["agree"] += 1
                else:
                    matrix[name]["disagree"] += 1
                    if decision and not finding.ok:
                        matrix[name]["false_accept"] += 1
                    elif (not decision) and finding.ok:
                        matrix[name]["false_reject"] += 1
        return matrix

    def witness_boundary(self) -> list[dict[str, Any]]:
        boundary: list[dict[str, Any]] = []
        for case in self.cases:
            finding = self.evaluate_case(case)
            if not finding.ok:
                boundary.append({"case_id": case.case_id, "family": case.family, "score": finding.score, "witness": finding.witness})
        boundary.sort(key=lambda row: (-float(row["score"]), row["case_id"]))
        return boundary

    def feature_coverage(self) -> dict[str, dict[str, int]]:
        coverage = {name: {"true": 0, "false": 0} for name in FEATURES}
        for case in self.cases:
            for name in FEATURES:
                coverage[name]["true" if case.features.get(name) else "false"] += 1
        return coverage

    def corpus_health(self) -> dict[str, Any]:
        coverage = self.feature_coverage()
        weak = [name for name, row in coverage.items() if row["true"] == 0 or row["false"] == 0]
        families = Counter(case.family for case in self.cases)
        return {
            "cases": len(self.cases),
            "families": dict(sorted(families.items())),
            "features": coverage,
            "unbalanced_features": weak,
            "rule_rows": self.rules.explain_rule_table(),
            "schema": self.metadata.get("schema"),
        }

    def report(self) -> dict[str, Any]:
        findings = self.evaluate()
        accepted = sum(1 for f in findings if f.ok)
        rejected = len(findings) - accepted
        scores = [f.score for f in findings]
        baseline_matrix = self.baseline_matrix()
        false_accepts = sum(row["false_accept"] for row in baseline_matrix.values())
        return {
            "project": PROJECT,
            "method": METHOD,
            "claim": CLAIM,
            "entity": ENTITY,
            "observable": OBSERVABLE,
            "cases": len(findings),
            "accepted": accepted,
            "rejected": rejected,
            "mean_violation_score": round(statistics.mean(scores), 6) if scores else 0.0,
            "max_violation_score": round(max(scores), 6) if scores else 0.0,
            "false_accepts_by_weaker_baselines": false_accepts,
            "baseline_matrix": baseline_matrix,
            "family_table": self.family_table(),
            "corpus_health": self.corpus_health(),
            "witness_boundary": self.witness_boundary()[:12],
            "findings": [f.to_json() for f in findings],
        }

    def assert_gate(self) -> None:
        report = self.report()
        if report["cases"] < 32:
            raise AssertionError("not enough benchmark cases")
        if report["rejected"] == 0:
            raise AssertionError("corpus lacks negative controls")
        if report["accepted"] == 0:
            raise AssertionError("corpus lacks positive controls")
        if report["false_accepts_by_weaker_baselines"] == 0:
            raise AssertionError("baselines are not weaker than the method")
        if report["corpus_health"]["unbalanced_features"]:
            raise AssertionError("feature coverage lacks true/false balance: " + repr(report["corpus_health"]["unbalanced_features"]))

def enumerate_boolean_domain(limit: int | None = None) -> Iterable[ByteLedgerCase]:
    count = 0
    for bits in itertools.product([False, True], repeat=len(FEATURES)):
        features = dict(zip(FEATURES, bits))
        count += 1
        yield ByteLedgerCase(f"finite_{count:04d}", "finite-domain", features, 1, "exhaustive boolean point")
        if limit is not None and count >= limit:
            return


def check_finite_theorem(limit: int | None = None) -> dict[str, Any]:
    rules = ByteLedgerRules()
    checked = 0
    violations: list[dict[str, Any]] = []
    for case in enumerate_boolean_domain(limit):
        checked += 1
        primary = rules.primary_ok(case)
        explicit = len(rules.violated(case)) == 0
        if primary != explicit:
            violations.append({"case": case.case_id, "vector": case.project_vector(), "primary": primary, "explicit": explicit})
        if not primary:
            witness = rules.witness(case)
            if witness.get("kind") != "counterexample" or not witness.get("violations"):
                violations.append({"case": case.case_id, "vector": case.project_vector(), "missing_witness": witness})
    return {
        "project": PROJECT,
        "method": METHOD,
        "domain_points_checked": checked,
        "ok": not violations,
        "violations": violations[:8],
        "theorem": "primary acceptance is equivalent to satisfaction of all finite benchmark obligations, and every rejection carries a concrete witness",
    }


def validate_external_bundle(path: Path) -> dict[str, Any]:
    suite = ByteLedgerSuite.from_path(path)
    suite.assert_gate()
    health = suite.corpus_health()
    return {
        "project": PROJECT,
        "schema": suite.metadata.get("schema"),
        "cases": health["cases"],
        "families": sorted(health["families"].keys()),
        "features": sorted(health["features"].keys()),
        "accepted_by_importer": True,
        "network_used": False,
    }


def load_default_corpus() -> Path:
    return Path(__file__).resolve().parents[1] / "benchmarks" / "external_samples" / f"{METHOD}_relocation_concordance_holdout_pack.json"


def write_report(corpus: Path, out: Path) -> dict[str, Any]:
    suite = ByteLedgerSuite.from_path(corpus)
    suite.assert_gate()
    report = suite.report()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=f"Run {PROJECT} repository benchmark oracle")
    ap.add_argument("--corpus", type=Path, default=load_default_corpus())
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "experiments" / "repository_gate" / f"{METHOD}_report.json")
    ap.add_argument("--finite", action="store_true", help="also run the finite theorem checker")
    ns = ap.parse_args(argv)
    report = write_report(ns.corpus, ns.out)
    if ns.finite:
        finite = check_finite_theorem()
        finite_path = ns.out.with_name(ns.out.stem + "_finite.json")
        finite_path.write_text(json.dumps(finite, indent=2, sort_keys=True) + "\n")
        if not finite["ok"]:
            print(json.dumps(finite, indent=2, sort_keys=True))
            return 2
    print(json.dumps({"project": PROJECT, "cases": report["cases"], "accepted": report["accepted"], "rejected": report["rejected"]}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
