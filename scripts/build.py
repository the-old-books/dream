#!/usr/bin/env python3
"""Build the parallel reading edition from the checked-in chapter sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZH_DIR = ROOT / "zh" / "github-huangtuzhi"
EN_DIR = ROOT / "en" / "bencraft"
PLAN = ROOT / "data" / "concordance.json"
COLLATION = ROOT / "data" / "chinese-collation.json"
OUTPUT = ROOT / "build"
CHAPTERS = range(1, 121)
JOLY_CHAPTERS = range(1, 57)
ROMAN = dict(I=1, V=5, X=10, L=50, C=100)
CHAPTER_TITLE = re.compile(r"^\s*(?:\[\()?第\s*(\d+)\s*章\s*(.*?)\s*(?:\)\])?\s*$")
EN_CHAPTER = re.compile(r"(?m)^CHAPTER\s+([IVXLC]+)\.?[ \t]*$")
BOOK_END = re.compile(r"(?m)^\s*(?:END OF BOOK [IVXLC]+\.?|ERRATA(?:\s*\[.*\])?)\s*$")
ZH_END = re.compile(r"""[。！？!?]+[”’』」》）\])]*""")
EN_END = re.compile(r"""[.!?]+["')\]}”’]*(?=\s|$)""")
ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "st", "etc", "no", "vol", "prof", "rev",
    "e.g", "i.e", "h.b.m", "viz", "cf", "vs", "a.m", "p.m",
}
TEX_REPLACEMENTS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


@dataclass(frozen=True)
class Segment:
    text: str
    poetry: bool = False


@dataclass(frozen=True)
class Chapter:
    title: str
    text: str
    segments: tuple[Segment, ...]


def roman_number(text: str) -> int:
    values = [ROMAN[character] for character in text]
    return sum(-value if index + 1 < len(values) and value < values[index + 1] else value
               for index, value in enumerate(values))


def normalized(text: str) -> str:
    return re.sub(r"\s+", "", text)


def sentence_segments(text: str, chinese: bool) -> list[Segment]:
    pattern = ZH_END if chinese else EN_END
    pieces = []
    start = 0
    for match in pattern.finditer(text):
        if not chinese and match[0] == ".":
            previous = re.search(r"([A-Za-z.]+)$", text[:match.start()])
            if previous and (len(previous[1]) == 1 or previous[1].lower() in ABBREVIATIONS):
                continue
        piece = text[start:match.end()].strip()
        if piece:
            pieces.append(Segment(piece))
        start = match.end()
    if tail := text[start:].strip():
        pieces.append(Segment(tail))
    return pieces


def metrical_lines(line: str) -> list[str]:
    if line.startswith((" ", "\u3000", "\t")):
        return []
    pieces = re.findall(r"[^，。；！？!?]+[，。；！？!?]?", line.strip())
    if len(pieces) < 2:
        return []
    meters = [sum("\u3400" <= character <= "\u9fff" for character in piece) for piece in pieces]
    if meters[0] in (4, 5, 6, 7) and len(set(meters)) == 1:
        return pieces
    return []


def chinese_segments(text: str) -> list[Segment]:
    pieces = []
    prose = []

    def finish_paragraph() -> None:
        pieces.extend(sentence_segments("".join(prose), chinese=True))
        prose.clear()

    for line in text.splitlines():
        if poetry := metrical_lines(line):
            finish_paragraph()
            pieces.extend(Segment(verse, poetry=True) for verse in poetry)
        elif stripped := line.strip():
            if line.startswith("\u3000"):
                finish_paragraph()
            prose.append(stripped)
        else:
            finish_paragraph()
    finish_paragraph()
    return pieces


def english_segments(text: str) -> list[Segment]:
    pieces = []
    for paragraph in re.split(r"\n[ \t]*\n", text):
        lines = [line for line in paragraph.splitlines() if line.strip()]
        if len(lines) > 1 and all(line.startswith(("  ", "\t")) for line in lines):
            base = min(len(line) - len(line.lstrip()) for line in lines)
            verse_lines = []
            for line in lines:
                if len(line) - len(line.lstrip()) > base and verse_lines:
                    verse_lines[-1] += " " + line.strip()
                else:
                    verse_lines.append(line.strip())
            pieces.extend(Segment(line, poetry=True) for line in verse_lines)
        else:
            pieces.extend(sentence_segments(" ".join(line.strip() for line in lines), chinese=False))
    return pieces


def checked_chapter(title: str, text: str, segments: list[Segment]) -> Chapter:
    if not title.strip() or not segments:
        raise ValueError(f"Empty chapter heading or text: {title!r}")
    if normalized(text) != normalized("".join(segment.text for segment in segments)):
        raise ValueError(f"Segmentation changed source text: {title}")
    return Chapter(title, text, tuple(segments))


def read_zh_chapters() -> dict[int, Chapter]:
    repairs = json.loads(COLLATION.read_text(encoding="utf-8"))
    chapters = {}
    for number in CHAPTERS:
        title, _, body = (ZH_DIR / f"chapter-{number}").read_text(encoding="utf-8-sig").partition("\n")
        match = CHAPTER_TITLE.fullmatch(title)
        if not match or int(match[1]) != number:
            raise ValueError(f"Unexpected Chinese heading for chapter {number}: {title!r}")
        heading = match[2].removesuffix(")]")
        for before, after, count in repairs.get(str(number), []):
            if body.count(before) != count:
                raise ValueError(f"Collation no longer matches chapter {number}: {before!r}")
            body = body.replace(before, after)
        chapters[number] = checked_chapter(heading, body, chinese_segments(body))
    return chapters


def read_en_chapters() -> dict[int, Chapter]:
    chapters = {}
    for volume in (1, 2):
        path = EN_DIR / f"gutenberg-bencraft-{volume}.txt"
        text = path.read_text(encoding="utf-8-sig")
        matches = list(EN_CHAPTER.finditer(text))
        for index, match in enumerate(matches):
            number = roman_number(match[1])
            if number in chapters:
                raise ValueError(f"Duplicate Joly chapter {number}")
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            entry = BOOK_END.split(text[match.end():end], maxsplit=1)[0].strip("\n")
            title, separator, body = re.split(r"(\n[ \t]*\n)", entry, maxsplit=1)
            if not separator:
                raise ValueError(f"Missing chapter title separator: {path}, chapter {number}")
            body = re.sub(r"_([^_\n]+)_", r"\1", body).strip("\n")
            heading = " ".join(title.split())
            chapters[number] = checked_chapter(heading, body, english_segments(body))
    if sorted(chapters) != list(JOLY_CHAPTERS):
        raise ValueError("Joly source must contain exactly chapters 1–56")
    return chapters


def chapter_fingerprint(chinese: Chapter, english: Chapter | None) -> str:
    h = hashlib.sha256()
    for chapter in (chinese, english):
        if chapter:
            for segment in chapter.segments:
                h.update(("v" if segment.poetry else "p").encode())
                h.update(segment.text.encode())
                h.update(b"\0")
        h.update(b"\0")
    return h.hexdigest()


def passage_text(segments: tuple[Segment, ...], chinese: bool) -> str:
    parts = []
    for index, segment in enumerate(segments):
        if index:
            if segment.poetry or segments[index - 1].poetry:
                parts.append("\n")
            elif not chinese:
                parts.append(" ")
        parts.append(segment.text)
    return "".join(parts)


def passage_rows(number: int, chinese: Chapter, english: Chapter | None, pairing: dict | None) -> list[dict]:
    if english:
        if not pairing or pairing["sha256"] != chapter_fingerprint(chinese, english):
            raise ValueError(f"Source boundaries changed in chapter {number}. Review data/concordance.json.")
        blocks = pairing["blocks"]
    else:
        blocks = [(1, 0, "chinese-only")] * len(chinese.segments)
    zh_start = en_start = 0
    rows = []
    for verse, (zh_count, en_count, status) in enumerate(blocks, 1):
        if (zh_count < 0 or en_count < 0 or not (zh_count or en_count)
                or status not in {"reviewed", "paired-draft", "uncertain", "chinese-only"}):
            raise ValueError(f"Invalid passage span: {number}:{verse}")
        if status in {"reviewed", "paired-draft"} and not (zh_count and en_count):
            raise ValueError(f"Paired passage lacks a witness: {number}:{verse}")
        zh_end, en_end = zh_start + zh_count, en_start + en_count
        rows.append({
            "id": f"{number:03d}:{verse:03d}",
            "chapter": number,
            "verse": verse,
            "zh": passage_text(chinese.segments[zh_start:zh_end], chinese=True),
            "en": passage_text(english.segments[en_start:en_end], chinese=False) if english else "",
            "zh_segments": [zh_start + 1, zh_end] if zh_count else [],
            "en_segments": [en_start + 1, en_end] if en_count else [],
            "alignment": status,
            "translator": "H. Bencraft Joly" if english else None,
        })
        zh_start, en_start = zh_end, en_end
    if zh_start != len(chinese.segments) or en_start != (len(english.segments) if english else 0):
        raise ValueError(f"Concordance does not cover chapter {number}")
    if normalized("".join(row["zh"] for row in rows)) != normalized(chinese.text):
        raise ValueError(f"Concordance changed Chinese text in chapter {number}")
    if english and normalized("".join(row["en"] for row in rows)) != normalized(english.text):
        raise ValueError(f"Concordance changed Joly text in chapter {number}")
    return rows


def tex_escape(text: str) -> str:
    return "".join(TEX_REPLACEMENTS.get(character, character) for character in text)


def tex_passage(text: str) -> str:
    return "\n        \\VerseBreak{}\n        ".join(
        "\n        ".join(textwrap.wrap(tex_escape(line), width=84,
                                      break_long_words=False, break_on_hyphens=False))
        for line in text.splitlines()
    )


def chapter_images() -> dict[int, list[Path]]:
    images = {number: [] for number in CHAPTERS}
    for path in sorted((ROOT / "img" / "chapters").glob("*.jpg")):
        marker = re.search(r"第(\d+)(?:[-－–—]\d+)?回", path.name)
        if not marker or int(marker[1]) not in images:
            raise ValueError(f"Missing chapter marker in {path.name}")
        images[int(marker[1])].append(path.relative_to(ROOT))
    return images


def read_commentary(number: int, verse_count: int) -> dict[int, str]:
    commentary = {}
    for path in sorted((ROOT / "com" / f"{number:03d}").glob("*.tex")):
        if not path.stem.isdigit() or not 1 <= int(path.stem) <= verse_count:
            raise ValueError(f"Commentary refers to an unknown passage: {path.relative_to(ROOT)}")
        verse = int(path.stem)
        if verse in commentary:
            raise ValueError(f"Multiple commentary files for chapter {number}, verse {verse}")
        commentary[verse] = path.read_text(encoding="utf-8").strip()
    return commentary


def emit_tex(number: int, rows: list[dict], chinese: Chapter, english: Chapter | None, images: list[Path]) -> None:
    destination = OUTPUT / ("01-book-one" if number <= 80 else "02-book-two")
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / f"{number:03d}.tex"
    intervals: dict[int, list[Path]] = {}
    for index, image in enumerate(images, 1):
        after = max(1, round(len(rows) * index / (len(images) + 1)))
        intervals.setdefault(after, []).append(image)
    lines = [f"\\Chapter{{{number}}}",
             f"\\ChapterTitle{{{tex_escape(chinese.title)}}}{{{tex_escape(english.title) if english else ''}}}", ""]
    commentary = read_commentary(number, len(rows))
    for row in rows:
        command = "UnalignedVerse" if row["alignment"] == "uncertain" else "Verse"
        lines += [f"\\{command}{{{row['verse']}}}",
                  "{", f"    {tex_passage(row['zh'])}", "}",
                  "{" + tex_passage(row["en"]) + "}", "{", commentary.get(row["verse"], ""), "}", ""]
        lines.extend(f"\\ChapterImage{{{image.as_posix()}}}" for image in intervals.get(row["verse"], []))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chapter", type=int, choices=CHAPTERS, help="build a single chapter for review")
    args = parser.parse_args()
    chinese = read_zh_chapters()
    english = read_en_chapters()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    if plan["schema"] != 1 or set(plan["chapters"]) != {str(number) for number in JOLY_CHAPTERS}:
        raise ValueError("Concordance must describe all 56 Joly chapters")
    selected = [args.chapter] if args.chapter else CHAPTERS
    images = chapter_images()
    rows_by_chapter = {
        number: passage_rows(number, chinese[number], english.get(number), plan["chapters"].get(str(number)))
        for number in selected
    }
    OUTPUT.mkdir(exist_ok=True)
    output_name = f"alignment-{args.chapter:03d}.jsonl" if args.chapter else "alignment.jsonl"
    with (OUTPUT / output_name).open("w", encoding="utf-8") as output:
        for number, rows in rows_by_chapter.items():
            for row in rows:
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
            emit_tex(number, rows, chinese[number], english.get(number), images[number])
    print(f"Prepared {len(rows_by_chapter)} chapters and {sum(map(len, rows_by_chapter.values())):,} reading blocks.")


if __name__ == "__main__":
    main()
