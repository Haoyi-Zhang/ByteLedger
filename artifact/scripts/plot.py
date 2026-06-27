#!/usr/bin/env python3
from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ARTIFACT_ROOT = Path(__file__).resolve().parents[1]
RELEASE_ROOT = ARTIFACT_ROOT.parent
PROJECT_ROOT = RELEASE_ROOT.parent
PROJECT = "ByteLedger"


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/timesbd.ttf" if bold else "C:/Windows/Fonts/times.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], value: str, font, fill=(20, 20, 20)) -> None:
    draw.text(xy, value, font=font, fill=fill)


def _right_text(draw: ImageDraw.ImageDraw, x: int, y: int, value: str, font, fill=(20, 20, 20)) -> None:
    box = draw.textbbox((0, 0), value, font=font)
    draw.text((x - (box[2] - box[0]), y), value, font=font, fill=fill)


def load_summary() -> dict[str, int]:
    data = json.loads((ARTIFACT_ROOT / "evidence" / "evidence_summary.json").read_text(encoding="utf-8"))
    return {key: int(value) for key, value in data["summary"].items() if isinstance(value, int)}


def draw_summary(summary: dict[str, int], out: Path) -> None:
    labels = [
        ("total cases", summary["total_cases"]),
        ("raw text diffs", summary["raw_text_diffs"]),
        ("witnesses", summary["witnesses"]),
        ("agreements", summary["agreements"]),
        ("relocation rows", summary["relocation_checked_cases"]),
        ("mnemonic mismatches", summary["mnemonic_mismatches"]),
    ]
    width, height = 1200, 590
    margin_left, margin_right = 360, 120
    top, row_h, bar_h = 46, 68, 34
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    label_font = _font(30)
    tick_font = _font(24)
    value_font = _font(26)
    axis_font = _font(24)
    max_value = max(value for _, value in labels)
    chart_w = width - margin_left - margin_right
    axis_y = top + len(labels) * row_h + 16
    for tick in [0, 100, 200, 300, 400]:
        x = margin_left + int(chart_w * tick / 400)
        draw.line((x, top - 8, x, axis_y), fill=(232, 232, 232), width=2)
        _right_text(draw, x + 12, axis_y + 8, str(tick), tick_font, fill=(80, 80, 80))
    for idx, (label, value) in enumerate(labels):
        y = top + idx * row_h
        _right_text(draw, margin_left - 24, y + 2, label, label_font)
        bar_w = int(chart_w * value / max_value) if max_value else 0
        fill = (181, 181, 181) if idx < 2 else (130, 146, 165) if label == "witnesses" else (204, 204, 204)
        draw.rounded_rectangle((margin_left, y, margin_left + bar_w, y + bar_h), radius=3, fill=fill, outline=(30, 30, 30), width=2)
        _text(draw, (margin_left + bar_w + 12, y + 1), str(value), value_font)
    draw.line((margin_left, axis_y, width - margin_right, axis_y), fill=(40, 40, 40), width=2)
    _text(draw, (margin_left + 210, axis_y + 48), "location-bound ledger cases", axis_font, fill=(70, 70, 70))
    img.save(out)


def draw_breakdown(summary: dict[str, int], out: Path) -> None:
    width, height = 1100, 300
    margin_left, margin_right = 100, 100
    top = 92
    bar_h = 72
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    label_font = _font(30)
    small_font = _font(24)
    value_font = _font(28, bold=True)
    axis_font = _font(24)
    total = summary["total_cases"]
    agreements = summary["agreements"]
    witnesses = summary["witnesses"]
    chart_w = width - margin_left - margin_right
    split = margin_left + int(chart_w * agreements / total)
    draw.rounded_rectangle((margin_left, top, width - margin_right, top + bar_h), radius=4, fill=(255, 255, 255), outline=(30, 30, 30), width=2)
    draw.rectangle((margin_left, top, split, top + bar_h), fill=(219, 219, 219), outline=(30, 30, 30))
    draw.rectangle((split, top, width - margin_right, top + bar_h), fill=(146, 163, 184), outline=(30, 30, 30))
    _text(draw, (margin_left + 20, top + 18), f"agreements {agreements}", value_font)
    _right_text(draw, width - margin_right - 20, top + 18, f"witnesses {witnesses}", value_font)
    for tick in [0, 100, 200, 300, 400]:
        x = margin_left + int(chart_w * tick / 400)
        draw.line((x, top - 12, x, top - 3), fill=(60, 60, 60), width=2)
        _right_text(draw, x + 12, top - 46, str(tick), small_font, fill=(70, 70, 70))
    _text(draw, (margin_left + 260, top + bar_h + 42), "ledger verdicts in packaged generated corpus", axis_font, fill=(70, 70, 70))
    _text(draw, (margin_left, 18), "generated objects", label_font)
    _right_text(draw, width - margin_right, 18, str(total), label_font)
    img.save(out)


def main() -> int:
    summary = load_summary()
    figure_dir = ARTIFACT_ROOT / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    summary_path = figure_dir / "summary.png"
    breakdown_path = figure_dir / "breakdown.png"
    draw_summary(summary, summary_path)
    draw_breakdown(summary, breakdown_path)
    copies = {
        summary_path: [PROJECT_ROOT / "paper" / "byteledger-summary.png", RELEASE_ROOT / "paper" / "byteledger-summary.png"],
        breakdown_path: [PROJECT_ROOT / "paper" / "byteledger-breakdown.png", RELEASE_ROOT / "paper" / "byteledger-breakdown.png"],
    }
    for src, destinations in copies.items():
        for dst in destinations:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    figs = sorted(str(p.relative_to(ARTIFACT_ROOT)) for p in figure_dir.glob("*.png"))
    print(json.dumps({"project": PROJECT, "figures": figs, "paper_copies_updated": True}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
