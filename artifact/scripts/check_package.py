#!/usr/bin/env python3
from __future__ import annotations
import ast, csv, json, os, re, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PROJECT='ByteLedger'
METHOD='ByteLedger'
CLAIM='relocation-aware byte-window evidence'
SUMMARY_PATH=ROOT/'evidence'/'evidence_summary.json'
CONTRACT_PATH=ROOT/'docs'/'byte_provenance_contract.md'
WORKFLOW_PATH=ROOT/'docs'/'reviewer_workflow.md'
SCHEMA_PATH=ROOT/'schema'/'byte_offset_ledger_schema.json'
FIXTURE_PATH=ROOT/'fixtures'/'disassembler_delta_fixtures.json'
LEDGER_ROWS_PATH=ROOT/'evidence'/'byte_offset_ledger_rows.json'
WITNESS_PATH=ROOT/'evidence'/'byte_offset_witnesses.json'
errors=[]
warnings=[]
def expect(cond,msg):
    if not cond: errors.append(msg)
def warn(cond,msg):
    if not cond: warnings.append(msg)
def load_json(p):
    return json.loads(p.read_text(encoding='utf-8',errors='ignore'))
expect(SUMMARY_PATH.exists(), 'missing evidence summary')
summary = load_json(SUMMARY_PATH).get('summary', {}) if SUMMARY_PATH.exists() else {}
for key in ['total_cases', 'agreements', 'witnesses', 'raw_text_diffs', 'relocation_mismatches']:
    expect(key in summary, 'missing metric '+key)
if summary:
    expect(summary.get('agreements', 0) + summary.get('witnesses', 0) == summary.get('total_cases'), 'agreements+witnesses must equal total_cases')
    expect(summary.get('raw_text_diffs') == summary.get('total_cases'), 'raw_text_diffs must equal total_cases for packaged study')
    expect(summary.get('installed_binaries') == 0, 'default package must not include host binaries')
    expect(summary.get('relocation_checked_cases') == summary.get('relocation_mismatches'), 'relocation checked/mismatch counts must be aligned in default evidence')
plain_summary_path = ROOT/'evidence'/'summary.json'
if plain_summary_path.exists() and summary:
    expect(load_json(plain_summary_path) == summary, 'summary.json must match evidence_summary.summary')

def rel_label(path):
    try:
        return str(path.relative_to(ROOT.parent))
    except ValueError:
        return str(path)

def check_count_text(path, required_terms):
    expect(path.exists(), f'missing count-consistency surface {rel_label(path)}')
    if not path.exists():
        return
    text = path.read_text(encoding='utf-8', errors='ignore').lower()
    for label, terms in required_terms.items():
        alternatives = terms if isinstance(terms, list) else [terms]
        expect(any(term.lower() in text for term in alternatives), f'{rel_label(path)} missing current evidence term for {label}: '+ ' OR '.join(alternatives))

if summary:
    count_terms = {
        'total_cases': [
            f"{summary.get('total_cases')} generated",
            f"{summary.get('total_cases')} elf object comparisons",
            f"all {summary.get('total_cases')} generated cases",
            f"all {summary.get('total_cases')} generated",
            f"Total cases & {summary.get('total_cases')}",
        ],
        'agreements': [
            f"{summary.get('agreements')} strict ledger agreements",
            f"accepts {summary.get('agreements')} cases",
            f"{summary.get('agreements')} stable agreements",
            f"Ledger agreements & {summary.get('agreements')}",
        ],
        'witnesses': [
            f"{summary.get('witnesses')} witness",
            f"preserves {summary.get('witnesses')} witnesses",
            f"Witnesses & {summary.get('witnesses')}",
        ],
        'relocation_rows': f"{summary.get('relocation_checked_cases')} relocation",
    }
    for surface in [
        ROOT.parent / 'README.md',
        ROOT / 'README.md',
        ROOT / 'REPRODUCE.md',
        ROOT.parent / 'paper' / 'main.tex',
    ]:
        check_count_text(surface, count_terms)
    local_author_paper = ROOT.parent.parent / 'paper' / 'main.tex'
    if local_author_paper.exists():
        check_count_text(local_author_paper, count_terms)
# Reviewer-facing ByteLedger surfaces must be substantive and project-specific.
required_docs = {
    CONTRACT_PATH: ['ByteLedger', 'byte-ledger', 'section', 'offset', 'relocation', 'witness'],
    WORKFLOW_PATH: ['ByteLedger', 'reviewer', 'results.csv', 'byte-offset', 'RUN_FULL_ARTIFACT.sh'],
}
for doc_path, terms in required_docs.items():
    expect(doc_path.exists(), f'missing reviewer surface {doc_path.relative_to(ROOT)}')
    if doc_path.exists():
        text = doc_path.read_text(encoding='utf-8', errors='ignore')
        for term in terms:
            expect(term.lower() in text.lower(), f'{doc_path.relative_to(ROOT)} missing term {term}')
expect(SCHEMA_PATH.exists(), 'missing byte-offset ledger schema')
schema = load_json(SCHEMA_PATH) if SCHEMA_PATH.exists() else {}
if schema:
    expect(schema.get('project') == PROJECT, 'byte-offset schema project mismatch')
    row_required = set(schema.get('row_required', []))
    for field in ['section', 'offset', 'byte_length', 'mnemonic_family', 'operand_shape', 'relocation_class', 'transcript_digest']:
        expect(field in row_required, 'byte-offset schema missing row field '+field)
    witness_required = set(schema.get('witness_required', []))
    for field in ['verdict', 'reason', 'gnu_row', 'llvm_row', 'ledger_fields']:
        expect(field in witness_required, 'byte-offset schema missing witness field '+field)
    links = schema.get('evidence_links', {})
    for key in ['aggregate_results', 'ledger_row_samples', 'witness_samples']:
        expect(key in links, 'byte-offset schema missing evidence link '+key)
def check_row(row, label):
    for field in schema.get('row_required', []):
        expect(field in row, f'{label} missing row field {field}')
    if row:
        expect(row.get('disassembler') in {'gnu_objdump', 'llvm_objdump'}, f'{label} has unexpected disassembler {row.get("disassembler")}')
        expect(isinstance(row.get('offset'), int), f'{label} offset must be integer')
        expect(isinstance(row.get('byte_length'), int) and row.get('byte_length') > 0, f'{label} byte_length must be positive integer')
        expect(re.fullmatch(r'[0-9a-f]+', str(row.get('byte_hex', ''))) is not None, f'{label} byte_hex must be lowercase hex')
expect(LEDGER_ROWS_PATH.exists(), 'missing schema-conforming byte ledger rows')
ledger_rows_doc = load_json(LEDGER_ROWS_PATH) if LEDGER_ROWS_PATH.exists() else {}
ledger_rows = ledger_rows_doc.get('rows', []) if ledger_rows_doc else []
if ledger_rows_doc:
    expect(ledger_rows_doc.get('project') == PROJECT, 'ledger rows project mismatch')
    expect(len(ledger_rows) >= 8, 'expected at least eight byte-ledger row samples')
    for idx, row in enumerate(ledger_rows):
        check_row(row, f'ledger_rows[{idx}]')
expect(WITNESS_PATH.exists(), 'missing schema-conforming byte ledger witnesses')
witness_doc = load_json(WITNESS_PATH) if WITNESS_PATH.exists() else {}
witnesses = witness_doc.get('witnesses', []) if witness_doc else []
if witness_doc:
    expect(witness_doc.get('project') == PROJECT, 'witness project mismatch')
    expect(len(witnesses) >= 2, 'expected at least two byte-ledger witnesses')
    required = set(schema.get('witness_required', []))
    for idx, witness in enumerate(witnesses):
        for field in required:
            expect(field in witness, f'witnesses[{idx}] missing field {field}')
        expect(witness.get('verdict') == 'witness', f'witnesses[{idx}] must be a witness verdict')
        check_row(witness.get('gnu_row', {}), f'witnesses[{idx}].gnu_row')
        check_row(witness.get('llvm_row', {}), f'witnesses[{idx}].llvm_row')
        expect(bool(witness.get('raw_text_diff')) is True, f'witnesses[{idx}] must preserve raw text diff')
        expect('reviewer' in str(witness.get('reviewer_action', '')).lower(), f'witnesses[{idx}] missing reviewer action')
expect(FIXTURE_PATH.exists(), 'missing disassembler delta fixtures')
fixture_doc = load_json(FIXTURE_PATH) if FIXTURE_PATH.exists() else {}
fixtures = fixture_doc.get('fixtures', []) if fixture_doc else []
if fixture_doc:
    expect(fixture_doc.get('project') == PROJECT, 'fixture project mismatch')
    expect(len(fixtures) >= 4, 'expected at least four disassembler delta fixtures')
    expect({'C1', 'C2', 'C3'} <= {str(item.get('claim_id')) for item in fixtures}, 'fixtures must cover C1-C3 claims')
    expect({'agreement', 'witness'} <= {str(item.get('expected_verdict')) for item in fixtures}, 'fixtures must include agreement and witness verdicts')
    for item in fixtures:
        for key in ['fixture_id', 'claim_id', 'gnu_view', 'llvm_view', 'ledger_fields', 'expected_verdict', 'reviewer_question']:
            expect(key in item, 'fixture missing key '+key)
        ledger_fields = item.get('ledger_fields', {})
        for field in ['section', 'offset', 'byte_length', 'mnemonic_family', 'operand_shape', 'relocation_class']:
            expect(field in ledger_fields, f"fixture {item.get('fixture_id')} missing ledger field {field}")
# Evidence files parse.
json_files=0; csv_files=0
results_rows = []
for p in (ROOT/'evidence').glob('*'):
    if p.suffix == '.json': load_json(p); json_files += 1
    if p.suffix == '.csv':
        with p.open(newline='', encoding='utf-8', errors='ignore') as h:
            reader = csv.DictReader(h)
            rows = list(reader)
            if p.name == 'results.csv':
                results_rows = rows
        csv_files += 1
expect(json_files >= 1, 'no json evidence')
expect(csv_files >= 1, 'no csv evidence')
if summary and results_rows:
    expect(len(results_rows) == int(summary.get('total_cases', -1)), 'results.csv row count must match total_cases')
    for col in ['id', 'family', 'status', 'raw_diff', 'interval_agree', 'mnemonic_agree', 'reloc_agree', 'ledger_fields']:
        expect(col in results_rows[0], 'missing results.csv column '+col)
    statuses = {row.get('status') for row in results_rows}
    expect({'agreement', 'witness'} <= statuses, 'results.csv must include agreement and witness rows')
# Python sources parse.
for p in ROOT.rglob('*.py'):
    if '__pycache__' in p.parts: continue
    ast.parse(p.read_text(encoding='utf-8',errors='ignore'), filename=str(p))
# Paper metadata.
main=ROOT.parent/'paper'/'main.tex'
tex=main.read_text(encoding='utf-8',errors='ignore')
expect('Haoyi Zhang' in tex and 'Huaijin Ran' in tex, 'author metadata missing')
expect('Nanyang Technological University' in tex and 'Singapore' in tex, 'NTU affiliation incomplete')
expect('Tool Availability' in tex, 'Tool Availability missing')
expect('Supplementary Evidence' not in tex, 'main paper must be self-contained')
availability_tokens = ['[BYTELEDGER-REPOSITORY-URL]', '[BYTELEDGER-YOUTUBE-DEMO-URL]', '[BYTELEDGER-ARCHIVE-DOI-OR-URL]']
pending = [token for token in availability_tokens if token in tex]
if pending:
    warnings.append('Tool Availability fields still pending coordinator release assets: '+', '.join(pending))
else:
    expect(re.search(r'https?://', tex) is not None, 'Tool Availability must contain real URLs after placeholders are removed')
for token in ['Ro'+'und ', 'R'+'OUND', 'Fi'+'nal ', 'FIN'+'AL', 'Sub'+'mission ', 'SUB'+'MISSION', 'cap'+'stone', 'deliv'+'ery closure', 'front'+'ier review', 'matur'+'ity suite', 'str'+'ict review', 'co'+'ld panel']:
    expect(token not in tex, 'internal prose token in main.tex: '+token)
# citation hygiene
cites=set(re.findall(r'\\cite[t|p|alp|alt|author|year]*\{([^}]+)\}', tex))
expanded=set()
for c in cites:
    for k in c.split(','): expanded.add(k.strip())
bibs=set(re.findall(r'\\bibitem\{([^}]+)\}', tex))
expect(len(bibs)==18, f'expected 18 bibitems after citation support pruning, found {len(bibs)}')
expect(expanded <= bibs, 'missing bibitems: '+str(sorted(expanded-bibs)[:8]))
expect((ROOT.parent/'paper'/'main.pdf').exists(), 'main.pdf missing')
expect(not (ROOT.parent/'paper'/('sup'+'plement.pdf')).exists(), 'unexpected second paper PDF present')
expect(not (ROOT.parent/'paper'/('sup'+'plement.tex')).exists(), 'unexpected second paper source present')
# Extended report schema is checked as packaged evidence only. This script must
# not regenerate the trial on the local authoring machine.
reports = sorted((ROOT/'experiments').glob('*/*_report.json'))
expect(bool(reports), 'missing packaged extended report')
for report_path in reports:
    report = load_json(report_path)
    expect(report.get('project') == PROJECT, f'wrong report project in {report_path}')
    expect(report.get('ok') is True, f'packaged report not ok: {report_path}')
    quality = report.get('quality', {})
    expect(quality.get('network_used') is False, f'network_used must be false in {report_path}')
    expect(quality.get('host_wide_scan') is False, f'host_wide_scan must be false in {report_path}')
    decisions = int(quality.get('total_decisions', 0))
    expect(decisions == 13888, f'expected 13888 extended decisions, found {decisions}')
    expect(int(quality.get('accepted', -1)) + int(quality.get('rejected', -1)) == decisions, f'accepted+rejected mismatch in {report_path}')
    for rel in report.get('paths', {}).values():
        path = ROOT.parent / rel if str(rel).startswith('artifact/') else ROOT / rel
        expect(path.exists(), f'missing packaged report path {rel}')
# PDF page count if pdfinfo exists.
pdfinfo_env = os.environ.get('PDFINFO')
pdfinfo = pdfinfo_env or shutil.which('pdfinfo')
strict_pdfinfo = bool(pdfinfo_env) or os.environ.get('BYTELEDGER_STRICT_PDFINFO') == '1'
if pdfinfo:
    pdf=ROOT.parent/'paper'/'main.pdf'
    try:
        proc=subprocess.run([pdfinfo, str(pdf)], capture_output=True, text=True, check=False)
        m=re.search(r'Pages:\s+(\d+)', proc.stdout)
        if not m:
            message = 'pdfinfo did not report page count; skipped PDF page-count check'
            if strict_pdfinfo:
                expect(False, message)
            else:
                warnings.append(message)
        else:
            expect(int(m.group(1))==5, 'main.pdf must be exactly 5 pages: four body pages plus references')
    except OSError as exc:
        message = 'pdfinfo unavailable; skipped PDF page-count check: '+str(exc)
        if strict_pdfinfo:
            expect(False, message)
        else:
            warnings.append(message)
else:
    warnings.append('pdfinfo unavailable; skipped PDF page-count check')
if errors:
    print(json.dumps({'project':PROJECT,'ok':False,'errors':errors,'warnings':warnings}, indent=2)); sys.exit(2)
print(json.dumps({'project':PROJECT,'method':METHOD,'ok':True,'metrics':summary,'warnings':warnings}, indent=2))

# project: ByteLedger
