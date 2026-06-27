#!/usr/bin/env python3
"""ByteLedger disassembler comparison campaign.

This campaign compares GNU objdump and llvm-objdump through a normalized,
location-bound ledger. Raw transcript differences are preserved, but the primary
evidence is a tuple over section, offset, byte length, mnemonic family, operand
shape, and relocation attachment.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "campaign"
OBJ = OUT / "objects"
WIT = OUT / "witnesses"
SEEDS = 384
ELF_SAMPLE_LIMIT = 24

LINE_RE = re.compile(r"^\s*([0-9a-f]+):\s*((?:[0-9a-f]{2}\s)+)\s*(.*)$")
REL_RE = re.compile(r"\b(R_X86_64_[A-Z0-9_]+)\b")
SECTION_RE = re.compile(r"Disassembly of section (.+):")

FAMILIES = [
    ("callgraph", ["push rbp", "mov rbp, rsp", "call target", "add eax, 1", "pop rbp", "ret", "target:", "mov eax, 13", "ret"]),
    ("ripload", ["lea rax, [rip + slot]", "mov edx, DWORD PTR [rip + word]", "add rax, rdx", "ret"]),
    ("prefix", ["rep nop", "pause", "nop", "ret"]),
    ("bitset", ["bt edi, esi", "setc al", "movzx eax, al", "bts edi, 3", "mov eax,edi", "ret"]),
    ("cmov", ["mov eax,edi", "cmp edi,esi", "cmovl eax,esi", "cmovge edx,edi", "add eax,edx", "ret"]),
    ("sse", ["pxor xmm0,xmm0", "movd eax,xmm0", "ret"]),
    ("immediates", ["mov eax, 0x12345678", "add eax, 0x7f", "imul eax,edi,13", "bswap eax", "ret"]),
    ("stack", ["push rbx", "mov DWORD PTR [rsp-4], edi", "mov eax, DWORD PTR [rsp-4]", "pop rbx", "ret"]),
    ("relstore", ["mov QWORD PTR [rip + slot], rax", "mov rax, OFFSET FLAT:slot", "ret"]),
    ("shortbr", ["cmp edi,esi", "jg high", "mov eax,1", "jmp done", "high:", "mov eax,2", "done:", "ret"]),
    ("mask", ["and eax,0xff", "or eax,0x100", "xor eax,0x55", "ret"]),
    ("lea", ["lea rax, [rdi + rsi*4 + 8]", "lea rdx, [rax + 16]", "mov eax, edx", "ret"]),
]


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 12) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout)


def resolve_tool(env_name: str, candidates: list[str]) -> str:
    override = os.environ.get(env_name)
    if override:
        return override
    for candidate in candidates:
        found = shutil.which(candidate)
        if found:
            return found
    raise FileNotFoundError(
        f"missing required tool for {env_name}; tried " + ", ".join(candidates)
    )


def sha16(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()[:16]


def asm_for(seed: int) -> tuple[str, str]:
    rng = random.Random(seed)
    fams = [rng.choice(FAMILIES) for _ in range(rng.randint(1, 4))]
    body: list[str] = []
    touched: list[int] = []
    names: list[str] = []
    for i, (name, insns) in enumerate(fams):
        names.append(name)
        body.append(f".Lblock{i}:")
        for ins in insns:
            s = (
                ins.replace("target", f".Ltarget{i}")
                .replace("high", f".Lhigh{i}")
                .replace("done", f".Ldone{i}")
                .replace("slot", f".Lslot{i}")
                .replace("word", f".Lword{i}")
            )
            body.append(s if s.endswith(":") else " " + s)
        touched.append(i)
    asm = [".intel_syntax noprefix", ".text", ".p2align 4", f".global f_{seed}", f"f_{seed}:"] + body + [" ret", ".data"]
    for i in touched:
        asm += [f".Lslot{i}:", f" .quad {seed * 257 + i}", f".Lword{i}:", f" .long {seed + i}"]
    return "\n".join(asm) + "\n", ",".join(sorted(set(names)))


def norm_mnemonic(rest: str) -> str:
    rest = rest.lower().strip()
    if not rest:
        return ""
    rest = re.sub(r"#.*", "", rest)
    rest = re.sub(r"<[^>]+>", "<sym>", rest)
    rest = rest.replace("repz nop", "rep nop")
    return rest.split()[0].replace("repz", "rep")


def op_shape(rest: str) -> str:
    r = rest.lower()
    r = re.sub(r"#.*", "", r)
    r = re.sub(r"<[^>]+>", "sym", r)
    r = re.sub(r"0x[0-9a-f]+", "imm", r)
    r = re.sub(r"\b[0-9a-f]{4,}\b", "imm", r)
    mem = "mem" if "[" in r or "(" in r else "nomem"
    imm = "imm" if "imm" in r or "$" in r else "noimm"
    regs = len(re.findall(r"\b(r[a-z0-9]+|e[a-z]+|[abcd]l|xmm\d+)\b", r))
    return f"{mem}:{imm}:r{min(regs, 4)}"


def parse(text: str, limit: int | None = None):
    rows = []
    reloc_map: dict[tuple[str, int], list[str]] = {}
    relocs = []
    section = ""
    current_off: int | None = None
    for line in text.splitlines():
        sm = SECTION_RE.search(line)
        if sm:
            section = sm.group(1).strip()
            current_off = None
        m = LINE_RE.match(line)
        if m:
            off = int(m.group(1), 16)
            bs = m.group(2).split()
            rest = m.group(3).strip()
            current_off = off
            if rest:
                rows.append({"section": section, "off": off, "len": len(bs), "mnemonic": norm_mnemonic(rest), "shape": op_shape(rest), "rest": rest})
            if limit and len(rows) >= limit:
                break
            continue
        rm = REL_RE.search(line)
        if rm:
            rel = rm.group(1)
            relocs.append((section, current_off, rel))
            if current_off is not None:
                reloc_map.setdefault((section, current_off), []).append(rel)
    return rows, reloc_map, sorted(relocs)




def display_transcript(text: str, path: Path) -> str:
    """Remove host-specific paths before storing reviewer witnesses."""
    return text.replace(str(path), path.name).replace(str(ROOT), "<PROJECT_ROOT>")

def ledger(rows, reloc_map):
    out = []
    for r in rows:
        if not r["mnemonic"]:
            continue
        key = (r["section"], r["off"])
        out.append((r["section"], r["off"], r["len"], r["mnemonic"], r["shape"], tuple(sorted(reloc_map.get(key, [])))))
    return out


def compare(path: Path, obj_id, family: str, installed: bool = False) -> dict[str, object]:
    gnu_objdump = resolve_tool("BYTELEDGER_GNU_OBJDUMP", ["objdump", "gobjdump"])
    llvm_objdump = resolve_tool(
        "BYTELEDGER_LLVM_OBJDUMP",
        [
            "llvm-objdump",
            "llvm-objdump-18",
            "llvm-objdump-17",
            "llvm-objdump-16",
            "llvm-objdump-15",
            "llvm-objdump-14",
            "llvm-objdump-13",
        ],
    )
    g = run([gnu_objdump, "-drwC", "-Mintel", str(path)])
    l = run([llvm_objdump, "-dr", "--x86-asm-syntax=intel", str(path)])
    limit = 1600 if installed else None
    gr, grmap, grels = parse(g.stdout, limit)
    lr, lrmap, lrels = parse(l.stdout, limit)
    gleg = ledger(gr, grmap)
    lleg = ledger(lr, lrmap)
    g_text = display_transcript(g.stdout, path)
    l_text = display_transcript(l.stdout, path)
    raw_diff = g_text != l_text
    strict = gleg == lleg and grels == lrels
    interval_agree = [(x[0], x[1], x[2]) for x in gleg] == [(x[0], x[1], x[2]) for x in lleg]
    mnemonic_agree = [x[3] for x in gleg] == [x[3] for x in lleg]
    reloc_agree = grels == lrels
    status = "agreement" if strict else "witness"
    if not strict and len(list(WIT.glob("*"))) < 160:
        d = WIT / f"{obj_id}_{sha16(path)}"
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy(path, d / path.name)
        (d / "gnu.txt").write_text(g_text[:20000])
        (d / "llvm.txt").write_text(l_text[:20000])
        (d / "summary.json").write_text(json.dumps({
            "family": family,
            "installed": installed,
            "strict": strict,
            "interval_agree": interval_agree,
            "mnemonic_agree": mnemonic_agree,
            "reloc_agree": reloc_agree,
            "gnu_rows": len(gleg),
            "llvm_rows": len(lleg),
            "gnu_relocs": grels[:20],
            "llvm_relocs": lrels[:20],
            "ledger_fields": ["section", "offset", "length", "mnemonic", "shape", "relocations"],
        }, indent=2))
    return {
        "id": obj_id,
        "family": family,
        "installed": installed,
        "sha16": sha16(path),
        "raw_diff": raw_diff,
        "status": status,
        "interval_agree": interval_agree,
        "mnemonic_agree": mnemonic_agree,
        "reloc_agree": reloc_agree,
        "gnu_rows": len(gleg),
        "llvm_rows": len(lleg),
        "gnu_relocs": len(grels),
        "llvm_relocs": len(lrels),
        "ledger_fields": 6,
    }


def sample_elfs() -> list[Path]:
    out: list[Path] = []
    for root in ["/bin", "/usr/bin"]:
        for p in sorted(Path(root).glob("*")):
            if len(out) >= ELF_SAMPLE_LIMIT:
                return out
            if p.is_file() and os.access(p, os.X_OK):
                try:
                    if p.read_bytes()[:4] == b"\x7fELF":
                        out.append(p)
                except Exception:
                    pass
    return out


def generated_row(seed: int) -> tuple[int, dict[str, object]]:
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        asm, fam = asm_for(seed)
        ap = t / f"{seed}.s"
        op = OBJ / f"{seed}.o"
        ap.write_text(asm)
        cc = run(["gcc", "-x", "assembler", "-c", str(ap), "-o", str(op)])
        if cc.returncode:
            return seed, {"id": seed, "family": fam, "installed": False, "status": "compile_error", "stderr": cc.stderr[-200:]}
        return seed, compare(op, seed, fam, False)


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    OBJ.mkdir(parents=True)
    WIT.mkdir(parents=True)
    rows: list[dict[str, object]] = []
    completed: list[tuple[int, dict[str, object]]] = []
    workers = min(8, SEEDS)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for fut in as_completed(pool.submit(generated_row, seed) for seed in range(SEEDS)):
            completed.append(fut.result())
    rows.extend(row for _, row in sorted(completed, key=lambda x: x[0]))
    if os.environ.get("BYTELEDGER_HOST_SAMPLE") == "1":
        for i, p in enumerate(sample_elfs()):
            try:
                rows.append(compare(p, f"elf{i}", p.name, True))
            except Exception as e:
                rows.append({"id": f"elf{i}", "family": p.name, "installed": True, "status": "error", "error": str(e)})

    keys = sorted({k for r in rows for k in r})
    with (OUT / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "total_cases": len(rows),
        "generated_objects": SEEDS,
        "installed_binaries": sum(bool(r.get("installed")) for r in rows),
        "agreements": sum(r.get("status") == "agreement" for r in rows),
        "witnesses": sum(r.get("status") == "witness" for r in rows),
        "raw_text_diffs": sum(bool(r.get("raw_diff")) for r in rows),
        "relocation_checked_cases": sum((int(r.get("gnu_relocs") or 0) or int(r.get("llvm_relocs") or 0)) > 0 for r in rows),
        "interval_mismatches": sum(r.get("interval_agree") is False for r in rows),
        "mnemonic_mismatches": sum(r.get("mnemonic_agree") is False for r in rows),
        "relocation_mismatches": sum(r.get("reloc_agree") is False for r in rows),
        "stored_witness_dirs": len(list(WIT.glob("*"))),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
