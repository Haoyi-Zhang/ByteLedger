# ByteLedger YouTube demonstration script

Target length: 4 to 5 minutes. Record as an unlisted YouTube video unless you prefer a public video. The link placed in the paper should open directly to this tool's video, not only to a playlist.

## Before recording

1. Open a terminal at the repository root.
2. Set the font large enough for reviewers to read in 1080p.
3. Close unrelated windows and disable notifications.
4. Run `bash artifact/RUN_ARTIFACT.sh` once before recording to ensure the environment is ready.

## Scene-by-scene script

### 0:00-0:25 - Problem statement

Screen: repository root and the title of the paper.

Narration: "This demonstration presents ByteLedger, a tool for binary-analysis maintainers. The problem is that textual disassembly differences mix true binary drift with symbol and relocation formatting noise. The tool turns that situation into a concrete evidence object that a reviewer can inspect."

### 0:25-0:55 - Repository orientation

Screen: show `README.md`, then expand `paper/` and `artifact/`.

Narration: "The repository has two user-facing parts. The paper describes the method and evidence. The artifact contains the executable checker, packaged fixtures, reproduction commands, and the evidence files used by the paper. The default path is offline and stays inside this repository."

Command to show:

```bash
ls
find artifact -maxdepth 2 -type f | sort | sed -n '1,40p'
```

### 0:55-1:35 - Quick reproduction

Screen: terminal running the quick gate.

Command:

```bash
bash artifact/RUN_ARTIFACT.sh
```

Narration: "I now run the reviewer quick path. This command checks the packaged evidence, validates the artifact structure, and confirms that the paper-facing summary is backed by local files. It does not download external corpora and it does not scan my host."

### 1:35-2:25 - Evidence object

Screen: open the evidence summary and a few rows from the CSV.

Commands:

```bash
python -m json.tool artifact/evidence/summary.json | sed -n '1,80p'
head -n 8 artifact/evidence/results.csv
```

Narration: "The evidence used in the paper is not a screenshot. It is a structured result. For this tool, the paper-facing packaged evidence is 384 ELF object comparisons: 30 strict ledger agreements and 354 witness-bearing differences, including 140 relocation-sensitive rows. The packaged extended report separately records 13,888 validation decisions. The important part is the witness shape: a relocation-shaped difference whose byte interval and operand form are preserved even when objdump text changes."

### 2:25-3:15 - Accepted case versus witness case

Screen: filter one accepted row and one witness/failure row from the evidence. If the exact column names differ, use the nearest status/verdict column shown in the CSV header.

Suggested commands:

```bash
python artifact/scripts/verify.py
python - <<'PY'
import csv
rows=list(csv.DictReader(open('artifact/evidence/results.csv')))
print('columns:', rows[0].keys())
for r in rows[:5]: print(r)
PY
```

Narration: "The demo is most useful as a contrast. I first show a row that the tool accepts, and then a row that carries a witness. The witness is what makes this a review tool rather than a summary statistic. It names the precise boundary where the candidate behavior diverges from the expected relation."

### 3:15-4:05 - Why the baseline is weaker

Screen: show the paper figure or evidence summary.

Narration: "A weaker baseline would treat the problem as a simpler equality or counting task. ByteLedger instead checks the project-specific relation: a byte-window witness that lets reviewers compare object-code evidence without treating disassembler text as ground truth. That relation is what catches the representative witness shown in this demo."

### 4:05-4:35 - What to inspect after the video

Screen: show `paper/main.pdf` and `artifact/REPRODUCE.md`.

Narration: "After this video, a reviewer can read the four-page tool paper, run the quick command, and inspect the evidence files. The archived package fixes the exact artifact used for the paper, while the repository can continue to evolve after review."

## After recording

1. Upload the video to YouTube.
2. Set visibility to unlisted or public.
3. Verify the link in a private browser window.
4. Replace `[BYTELEDGER-YOUTUBE-DEMO-URL]` in `paper/main.tex` with the video URL.
5. Recompile `paper/main.pdf` and confirm it is still five pages.
