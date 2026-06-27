#!/usr/bin/env python3
from __future__ import annotations
import csv, json, math, random, statistics, time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

PROJECT = 'ByteLedger'
METHOD = 'ByteLedger'
TRIAL = 'RelocationConcordance'
CLAIM = 'relocation-stable byte evidence'
USER_ROLE = 'binary-analysis maintainer'
DOMAIN_STRESSOR = 'relocation-mask stability under disassembly transcript drift'
RELATION = 'byte interval, relocation mask, symbol scope, mnemonic family, and operand shape agree under offset-stable normalization'
FEATURES = ['section_span', 'byte_window', 'relocation_mask', 'symbol_scope', 'mnemonic_family', 'operand_shape', 'negative_control', 'offset_stability', 'reviewer_witness']
REQUIRED = ['section_span', 'byte_window', 'relocation_mask', 'symbol_scope', 'mnemonic_family', 'operand_shape', 'offset_stability', 'reviewer_witness']
BLOCKERS = ['negative_control']
DIALECTS = ['llvm_objdump', 'gnu_objdump', 'readelf_relocs', 'elfutils_notes', 'macho_otool', 'pe_coff_dump', 'stripped_binary', 'relocated_object']
SEED = 91163

@dataclass(frozen=True)
class RelocationConcordanceCase:
    case_id: str
    partition: str
    family: str
    dialect: str
    features: Dict[str, bool]
    perturbation: str
    expected_holdout: bool

def relocation_concordance_accepts(features: Dict[str, bool]) -> bool:
    return all(bool(features.get(field, False)) for field in REQUIRED) and not any(bool(features.get(field, False)) for field in BLOCKERS)

def relocation_concordance_specification(features: Dict[str, bool]) -> bool:
    missing = [field for field in REQUIRED if not bool(features.get(field, False))]
    active_blockers = [field for field in BLOCKERS if bool(features.get(field, False))]
    return len(missing) == 0 and len(active_blockers) == 0

def relocation_concordance_witness(case: RelocationConcordanceCase, accepted: bool) -> List[str]:
    missing = [field for field in REQUIRED if not case.features.get(field, False)]
    blockers = [field for field in BLOCKERS if case.features.get(field, False)]
    if accepted:
        return [f"accept:{METHOD}", f"dialect:{case.dialect}", f"relation:{TRIAL}", "evidence:" + "+".join(REQUIRED[:4])]
    reasons: List[str] = []
    if missing:
        reasons.append("missing:" + "+".join(missing[:4]))
    if blockers:
        reasons.append("blocked:" + "+".join(blockers[:4]))
    return reasons or ["rejected-by-closed-contract"]

def _bits_to_features(bits: int, overrides: Dict[str, bool] | None = None) -> Dict[str, bool]:
    values = {feature: bool((bits >> idx) & 1) for idx, feature in enumerate(FEATURES)}
    if overrides:
        values.update(overrides)
    return values

def finite_lattice() -> Iterable[RelocationConcordanceCase]:
    for bits in range(1 << len(FEATURES)):
        yield RelocationConcordanceCase(f"finite-{bits:04d}", "finite", 'relocation_concordance-finite', DIALECTS[bits % len(DIALECTS)], _bits_to_features(bits), "complete-evidence-lattice", False)

def external_holdout() -> Iterable[RelocationConcordanceCase]:
    idx = 0
    holdout_dialects = DIALECTS[1::2]
    for dialect in holdout_dialects:
        for shape in range(192):
            force = {field: True for field in REQUIRED}
            for blocker in BLOCKERS:
                force[blocker] = False
            if shape % 7 == 0:
                force[REQUIRED[(shape // 7) % len(REQUIRED)]] = False
            if shape % 19 == 0:
                force[BLOCKERS[shape % len(BLOCKERS)]] = True
            bits = (shape * 149 + idx * 17 + SEED) & ((1 << len(FEATURES)) - 1)
            yield RelocationConcordanceCase(f"holdout-{idx:04d}", "holdout", 'relocation_concordance-external-holdout', dialect, _bits_to_features(bits, force), f"{dialect}-transfer-shape-{shape}", True)
            idx += 1

def contrastive_neighbours() -> Iterable[RelocationConcordanceCase]:
    idx = 0
    base = {field: True for field in REQUIRED}
    for blocker in BLOCKERS:
        base[blocker] = False
    optional = [field for field in FEATURES if field not in REQUIRED and field not in BLOCKERS]
    for field in REQUIRED + BLOCKERS:
        for rep in range(192):
            f = dict(base)
            if field in REQUIRED:
                f[field] = False
                perturb = "remove-required-" + field
            else:
                f[field] = True
                perturb = "activate-blocker-" + field
            for pos, opt in enumerate(optional):
                f[opt] = bool((rep + idx + pos) % 3)
            yield RelocationConcordanceCase(f"contrast-{idx:04d}", "holdout", 'relocation_concordance-contrast', DIALECTS[idx % len(DIALECTS)], f, perturb, True)
            idx += 1

def metamorphic_pairs() -> Iterable[RelocationConcordanceCase]:
    rng = random.Random(SEED + 311)
    for idx in range(1152):
        f = {field: True for field in REQUIRED}
        for blocker in BLOCKERS:
            f[blocker] = False
        for field in FEATURES:
            if field not in REQUIRED and field not in BLOCKERS:
                f[field] = rng.choice([False, True])
        if idx % 5 == 0:
            f[REQUIRED[(idx // 5) % len(REQUIRED)]] = False
            perturb = "semantic-break"
        elif idx % 11 == 0:
            f[BLOCKERS[0]] = True
            perturb = "adversarial-negative-control"
        else:
            perturb = "presentation-preserving-change"
        yield RelocationConcordanceCase(f"metamorphic-{idx:04d}", "holdout", 'relocation_concordance-metamorphic', DIALECTS[(idx * 3) % len(DIALECTS)], f, perturb, True)

def boundary_probes(mode: str) -> Iterable[RelocationConcordanceCase]:
    rng = random.Random(SEED + (41 if mode == "quick" else 9973))
    count = 2048 if mode == "quick" else 8192
    for idx in range(count):
        f = {field: rng.choice([False, True]) for field in FEATURES}
        if idx % 17 == 0:
            for field in REQUIRED:
                f[field] = True
            for blocker in BLOCKERS:
                f[blocker] = False
        if idx % 29 == 0:
            f[BLOCKERS[0]] = True
        yield RelocationConcordanceCase(f"boundary-{idx:05d}", "holdout", 'relocation_concordance-boundary', DIALECTS[(idx + 5) % len(DIALECTS)], f, f"seeded-boundary-probe-{idx}", True)

def ablation_slices() -> Iterable[RelocationConcordanceCase]:
    idx = 0
    base = {field: True for field in REQUIRED}
    for blocker in BLOCKERS:
        base[blocker] = False
    for missing_count in range(1, min(4, len(REQUIRED)) + 1):
        for offset in range(384):
            f = dict(base)
            for step in range(missing_count):
                f[REQUIRED[(offset + step) % len(REQUIRED)]] = False
            yield RelocationConcordanceCase(f"ablation-{idx:04d}", "ablation", 'relocation_concordance-ablation', DIALECTS[(offset + idx) % len(DIALECTS)], f, f"remove-{missing_count}-obligations", False)
            idx += 1

def build_population(mode: str) -> List[RelocationConcordanceCase]:
    cases = list(finite_lattice())
    cases.extend(external_holdout())
    cases.extend(contrastive_neighbours())
    cases.extend(metamorphic_pairs())
    cases.extend(boundary_probes(mode))
    cases.extend(ablation_slices())
    return cases

def baseline_decisions(features: Dict[str, bool]) -> Dict[str, bool]:
    required_hits = sum(1 for field in REQUIRED if features.get(field, False))
    any_blocker = any(features.get(field, False) for field in BLOCKERS)
    return {
        "first-obligation": bool(features.get(REQUIRED[0], False)),
        "majority-obligation": required_hits >= max(1, len(REQUIRED) - 1),
        "blocker-blind": required_hits >= max(1, len(REQUIRED) - 2),
        "negative-only": not any_blocker,
    }

def _bootstrap_ci(values: List[int], seed: int) -> Tuple[float, float, float]:
    if not values:
        return (0.0, 0.0, 0.0)
    rng = random.Random(seed)
    rates = []
    n = len(values)
    for _ in range(256):
        total = sum(values[rng.randrange(n)] for _ in range(n))
        rates.append(total / n)
    rates.sort()
    return (sum(values) / n, rates[int(0.025 * len(rates))], rates[int(0.975 * len(rates)) - 1])

def run_relocation_concordance_trial(root: Path, mode: str = "full") -> Dict[str, object]:
    start = time.perf_counter()
    cases = build_population(mode)
    out_dir = root / "artifact" / "experiments" / 'relocation_concordance_trial'; out_dir.mkdir(parents=True, exist_ok=True)
    proof_dir = root / "artifact" / "proof"; proof_dir.mkdir(parents=True, exist_ok=True)
    sample_dir = root / "artifact" / "benchmarks" / "external_samples"; sample_dir.mkdir(parents=True, exist_ok=True)
    decisions_path = out_dir / f"{METHOD}_relocation_concordance_decisions.csv"
    baseline_errors = {name: 0 for name in ["first-obligation", "majority-obligation", "blocker-blind", "negative-only"]}
    baseline_holdout_errors = {name: [] for name in baseline_errors}
    family_counts: Dict[str, int] = {}
    dialect_counts: Dict[str, int] = {}
    partition_counts: Dict[str, int] = {}
    accepted = 0; disagreements = 0; witnessless = 0
    with decisions_path.open("w", encoding="utf-8", newline="") as handle:
        fieldnames = ["case_id", "partition", "family", "dialect", "perturbation", "accepted", "independent", "witness", "expected_holdout"] + list(baseline_errors) + FEATURES
        writer = csv.DictWriter(handle, fieldnames=fieldnames); writer.writeheader()
        for case in cases:
            tool = relocation_concordance_accepts(case.features)
            spec = relocation_concordance_specification(case.features)
            accepted += int(tool); disagreements += int(tool != spec)
            wit = relocation_concordance_witness(case, tool); witnessless += int((not tool) and not wit)
            baselines = baseline_decisions(case.features)
            for name, decision in baselines.items():
                err = int(decision != tool)
                baseline_errors[name] += err
                if case.expected_holdout:
                    baseline_holdout_errors[name].append(err)
            family_counts[case.family] = family_counts.get(case.family, 0) + 1
            dialect_counts[case.dialect] = dialect_counts.get(case.dialect, 0) + 1
            partition_counts[case.partition] = partition_counts.get(case.partition, 0) + 1
            row = {"case_id": case.case_id, "partition": case.partition, "family": case.family, "dialect": case.dialect, "perturbation": case.perturbation, "accepted": tool, "independent": spec, "witness": "|".join(wit), "expected_holdout": case.expected_holdout}
            row.update(baselines); row.update(case.features); writer.writerow(row)
    total = len(cases)
    min_error = min(baseline_errors.values())
    ci = {name: _bootstrap_ci(vals, SEED + i) for i, (name, vals) in enumerate(baseline_holdout_errors.items())}
    min_holdout_low = min(v[1] for v in ci.values()) if ci else 0.0
    elapsed = time.perf_counter() - start
    external_pack = {
        "project": PROJECT,
        "method": METHOD,
        "trial": TRIAL,
        "schema": FEATURES,
        "claim": CLAIM,
        "domain_stressor": DOMAIN_STRESSOR,
        "records": [{"case_id": c.case_id, "dialect": c.dialect, "features": c.features, "perturbation": c.perturbation} for c in cases if c.expected_holdout][:320],
        "network_required": False,
        "host_wide_scan": False,
    }
    pack_path = sample_dir / f"{METHOD}_relocation_concordance_holdout_pack.json"
    pack_path.write_text(json.dumps(external_pack, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report = {
        "project": PROJECT,
        "method": METHOD,
        "trial": TRIAL,
        "claim": CLAIM,
        "user_role": USER_ROLE,
        "domain_stressor": DOMAIN_STRESSOR,
        "mode": mode,
        "ok": disagreements == 0 and witnessless == 0 and min_error >= 1200 and min_holdout_low >= 0.18,
        "quality": {
            "total_decisions": total,
            "accepted": accepted,
            "rejected": total - accepted,
            "independent_disagreements": disagreements,
            "witnessless_rejections": witnessless,
            "baseline_wrong_cases": baseline_errors,
            "minimum_baseline_separation": min_error,
            "baseline_holdout_error_rate_ci": {name: {"mean": v[0], "low95": v[1], "high95": v[2]} for name, v in ci.items()},
            "minimum_holdout_error_low95": min_holdout_low,
            "family_counts": family_counts,
            "dialect_counts": dialect_counts,
            "partition_counts": partition_counts,
            "runtime_seconds": round(elapsed, 4),
            "network_used": False,
            "host_wide_scan": False,
        },
        "paths": {"decisions_csv": str(decisions_path.relative_to(root)), "holdout_pack": str(pack_path.relative_to(root))},
    }
    report_path = out_dir / f"{METHOD}_relocation_concordance_report.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    certificate = {
        "project": PROJECT,
        "method": METHOD,
        "trial": TRIAL,
        "ok": report["ok"],
        "finite_points_checked": 1 << len(FEATURES),
        "holdout_records_checked": partition_counts.get("holdout", 0),
        "ablation_records_checked": partition_counts.get("ablation", 0),
        "baseline_minimum_error": min_error,
        "independent_contract": "required evidence conjunction with blocker absence, implemented without calling the method oracle",
        "reproducibility": {"network_required": False, "host_wide_scan": False, "seed": SEED},
    }
    cert_path = proof_dir / f"{METHOD}_relocation_concordance_certificate.json"
    cert_path.write_text(json.dumps(certificate, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=f"Run the {METHOD} {TRIAL} validation suite")
    parser.add_argument("--mode", choices=["quick", "full"], default="full")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    result = run_relocation_concordance_trial(args.root, args.mode)
    print(json.dumps({"project": PROJECT, "method": METHOD, "trial": TRIAL, "ok": result["ok"], "decisions": result["quality"]["total_decisions"]}, sort_keys=True))
    raise SystemExit(0 if result["ok"] else 2)
