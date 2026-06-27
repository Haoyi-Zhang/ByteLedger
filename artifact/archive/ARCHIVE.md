# ByteLedger archive guide

The archive should freeze the repository state that corresponds to the paper PDF. The GitHub link is useful for browsing and maintenance; the Zenodo DOI or stable archive URL fixes the artifact that reviewers can reproduce.

## Archive workflow

1. Push this repository to `https://github.com/Haoyi-Zhang/ByteLedger`.
2. Create a tag named `paper-artifact` from the commit that matches the PDF.
3. Create a ZIP snapshot from that tag.
4. Upload the ZIP to Zenodo or another stable archive.
5. Replace `[BYTELEDGER-ARCHIVE-DOI-OR-URL]` in `paper/main.tex` with the DOI or stable archive URL.

## Local ZIP and checksum

```bash
zip -r ByteLedger.zip README.md LICENSE CITATION.cff paper artifact
sha256sum ByteLedger.zip
```

The archived ZIP should not contain build caches, LaTeX auxiliary files, Python bytecode, or unrelated editor files.
