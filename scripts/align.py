#!/usr/bin/env python3
"""Project the existing China Dream concordance onto this reading text.

This editorial command uses OpenCC and RapidFuzz to map the two reading texts
to their respective witnesses before selecting whole-sentence intervals.
It writes offsets and review states only. Building the edition needs neither
the China checkout nor these optional editorial dependencies.
"""

from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict
from functools import cache
import gzip
import json
import math
from pathlib import Path

from build import JOLY_CHAPTERS, PLAN, chapter_fingerprint, read_en_chapters, read_zh_chapters

# Collated against the Chinese chapter and Joly directly. Each entry consumes
# the specified number of whole sentences from both opening sequences.
REVIEWED_OPENINGS = {1: [(1, 1), (1, 2), (1, 2), (2, 3), (1, 2), (2, 2), (2, 1)]}


@cache
def traditional_to_simplified():
    from opencc import OpenCC
    return OpenCC("t2s")


def normalized(text: str, chinese: bool) -> str:
    if chinese:
        text = traditional_to_simplified().convert(text)
    return "".join(character.casefold() for character in text if character.isalnum())


def stream(texts, chinese: bool):
    parts = [normalized(text, chinese) for text in texts]
    offsets = [0]
    for part in parts:
        offsets.append(offsets[-1] + len(part))
    return "".join(parts), offsets


def projection(source: str, target: str) -> tuple[list[int], list[int]]:
    """Map boundaries and cumulative matched characters between editions."""
    from rapidfuzz.distance import Levenshtein

    mapping = [0] * (len(source) + 1)
    matches = [0] * (len(source) + 1)
    retained = 0
    for op, source_start, source_end, target_start, target_end in Levenshtein.opcodes(source, target):
        width = source_end - source_start
        for offset in range(width + 1):
            mapping[source_start + offset] = target_start + round((target_end - target_start) * offset / max(1, width))
            matches[source_start + offset] = retained + (offset if op == "equal" else 0)
        if op == "equal":
            retained += width
    mapping[-1] = len(target)
    return mapping, matches


def interpolate(source_offsets: list[int], target_offsets: list[int], position: int) -> float:
    index = bisect_right(source_offsets, position) - 1
    if index < 0:
        return target_offsets[0]
    if index >= len(source_offsets) - 1:
        return target_offsets[-1]
    first, last = source_offsets[index:index + 2]
    return target_offsets[index] + (target_offsets[index + 1] - target_offsets[index]) * (position - first) / (last - first)


def reference_anchors(chinese, english, reference_rows):
    zh, zh_offsets = stream((segment.text for segment in chinese.segments), chinese=True)
    en, en_offsets = stream((segment.text for segment in english.segments), chinese=False)
    ref_zh, ref_zh_offsets = stream((row["ot"] for row in reference_rows), chinese=True)
    ref_en, ref_en_offsets = stream((row["nt"] for row in reference_rows), chinese=False)
    zh_map, _ = projection(ref_zh, zh)
    en_map, _ = projection(ref_en, en)
    _, zh_matches = projection(zh, ref_zh)
    _, en_matches = projection(en, ref_en)

    eligible = [index for index, row in enumerate(reference_rows, start=1)
                if (row.get("alignment_score") or 0) >= .49]
    anchors = {0: 0, len(zh): len(en)}
    for index in eligible:
        z = zh_map[ref_zh_offsets[index]]
        e = en_map[ref_en_offsets[index]]
        if 0 < z < len(zh):
            anchors[z] = e
    expected = [interpolate(list(anchors_sorted := sorted(anchors)), [anchors[z] for z in anchors_sorted], z)
                for z in zh_offsets]
    coverage = zh_matches[-1] / len(zh), en_matches[-1] / len(en)
    return zh_offsets, en_offsets, expected, zh_matches, en_matches, coverage


def choose_blocks(number, chinese, english, reference_rows):
    z, e, expected, zmatch, ematch, coverage = reference_anchors(chinese, english, reference_rows)
    n, m = len(z) - 1, len(e) - 1
    if coverage[0] < .58 or coverage[1] < .90:
        raise ValueError(f"Chapter {number} witnesses diverge too far for transferred pairing: {coverage}")
    reviewed = [[a, b, "reviewed"] for a, b in REVIEWED_OPENINGS.get(number, [])]
    zi, ei = sum(block[0] for block in reviewed), sum(block[1] for block in reviewed)
    previous = {}
    band = max(20, round(m * .09))
    scores = { (zi, ei): 0.0 }
    ratio = z[-1] / e[-1]
    for i in range(zi, n + 1):
        center = bisect_left(e, expected[i])
        for j in range(max(ei, center - band), min(m, center + band) + 1):
            position = i, j
            if position not in scores:
                continue
            for a, b in ((1, 0), (0, 1), *((a, b) for a in range(1, 5) for b in range(1, 6))):
                ni, nj = i + a, j + b
                if ni > n or nj > m:
                    continue
                if not a or not b:
                    cost = 2.85
                else:
                    zh_length = z[ni] - z[i]
                    en_length = e[nj] - e[j]
                    cost = .68 * abs(math.log((zh_length + 5) / ((en_length + 9) * ratio)))
                    cost += .19 * (a + b - 2) ** 1.25
                    # Prose and short quoted responses may group. Contiguous
                    # metrical lines also group without erasing line breaks.
                    if any(segment.poetry for segment in chinese.segments[i:ni]):
                        if not any(segment.poetry for segment in english.segments[j:nj]):
                            cost += .24
                    if en_length > 600:
                        cost += (en_length - 600) / 200
                cost += abs(e[nj] - expected[ni]) / 72
                candidate = scores[position] + cost
                if candidate < scores.get((ni, nj), math.inf):
                    scores[ni, nj] = candidate
                    previous[ni, nj] = position
    if (n, m) not in previous:
        raise ValueError(f"Could not transfer both complete witnesses for chapter {number}")

    result = []
    i, j = n, m
    while i != zi or j != ei:
        a, b = previous[i, j]
        zshare = (zmatch[z[i]] - zmatch[z[a]]) / max(1, z[i] - z[a])
        eshare = (ematch[e[j]] - ematch[e[b]]) / max(1, e[j] - e[b])
        residual = max(abs(e[j] - expected[i]), abs(e[b] - expected[a]))
        reliable = a < i and b < j and zshare >= .62 and eshare >= .83 and residual <= 100
        result.append([i - a, j - b, "paired-draft" if reliable else "uncertain"])
        i, j = a, b
    return reviewed + list(reversed(result))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="the China Dream corpus.json.gz")
    parser.add_argument("--output", type=Path, default=PLAN)
    args = parser.parse_args()
    with gzip.open(args.reference, "rt", encoding="utf-8") as file:
        source = json.load(file)
    reference = defaultdict(list)
    for record in source["records"]:
        number = int(record["chapter"])
        if number in JOLY_CHAPTERS:
            reference[number].append(record)

    chinese, english = read_zh_chapters(), read_en_chapters()
    chapters = {}
    for number in JOLY_CHAPTERS:
        chapters[str(number)] = {
            "sha256": chapter_fingerprint(chinese[number], english[number]),
            "blocks": choose_blocks(number, chinese[number], english[number], reference[number]),
        }
        if number % 5 == 0:
            print(f"Checked complete source coverage through chapter {number}", flush=True)
    result = {"schema": 1, "chapters": chapters}
    args.output.write_text(json.dumps(result, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
