from collections import defaultdict
from functools import cache
from pathlib import Path
import json
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build


@cache
def corpus():
    chapters = defaultdict(list)
    for line in (ROOT / "build" / "alignment.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        chapters[row["chapter"]].append(row)
    return chapters


@pytest.fixture(scope="module")
def sources():
    return build.read_zh_chapters(), build.read_en_chapters()


def test_received_chapter_sequence_and_english_extent():
    assert list(corpus()) == list(range(1, 121))
    assert [number for number, rows in corpus().items() if any(row["en"] for row in rows)] == list(range(1, 57))
    for number, rows in corpus().items():
        assert [row["id"] for row in rows] == [f"{number:03d}:{i:03d}" for i in range(1, len(rows) + 1)]
        assert all(row["zh"] or row["en"] for row in rows)


def test_every_source_segment_is_retained_once(sources):
    chinese, english = sources
    for number, rows in corpus().items():
        for key, source in (("zh", chinese[number]), ("en", english.get(number))):
            spans = [row[key + "_segments"] for row in rows if row[key + "_segments"]]
            indices = [index for first, last in spans for index in range(first, last + 1)]
            assert indices == list(range(1, len(source.segments) + 1)) if source else not indices
            result = "".join(row[key] for row in rows)
            assert build.normalized(result) == build.normalized(source.text if source else "")


def test_chapter_titles_and_apparatus_stay_outside_reading_blocks(sources):
    chinese, english = sources
    assert chinese[1].title == "甄士隐梦幻识通灵 贾雨村风尘怀闺秀"
    assert chinese[120].title.startswith("甄士隐详说太虚情")
    assert english[1].title.startswith("Chen Shih-yin, in a vision")
    assert english[1].segments[0].text.startswith("This is the opening section")
    assert not any(re.search(r"(?m)^\s*(?:ERRATA|END OF BOOK|\*\*\* END)", chapter.text)
                   for chapter in english.values())


def test_verse_boundaries_respect_sentence_and_poetry_units(sources):
    chinese, english = sources
    couplet = [segment.text for segment in chinese[1].segments if segment.poetry]
    assert couplet[:4] == ["无才可去补苍天，", "枉入红尘若许年。", "此系身前身后事，", "倩谁记去作奇传?"]
    assert any(segment.poetry and "Tears a handful" in segment.text for segment in english[1].segments)
    assert [s.text for s in build.sentence_segments('Mr. Joly paused, then said: "Yes!"', False)] == [
        'Mr. Joly paused, then said: "Yes!"',
    ]


def test_opening_returns_to_the_source_text():
    row = corpus()[1][0]
    assert row["zh"] == "――此开卷第一回也。"
    assert row["en"] == "This is the opening section; this the first chapter."
    assert row["alignment"] == "reviewed"


@pytest.mark.parametrize("chapter,chinese,english", [
    (1, "女娲", "Nü Wo"),
    (1, "青埂峰", "Ch'ing Keng"),
    (1, "贾雨村", "Yü-ts"),
    (3, "王熙凤", "Hsi-feng"),
    (3, "宝玉来了", "Pao-yü was coming"),
    (4, "葫芦庙", "Hu Lu temple"),
    (4, "薛蟠", "Hsüeh P"),
    (5, "太虚幻境", "Great Void"),
    (6, "刘老老", "goody Liu"),
    (6, "凤姐", "lady Feng"),
    (10, "秦钟", "Ch'in Chung"),
    (10, "张先生", "Chang"),
    (20, "耗子精", "rat"),
    (20, "袭人", "Hsi Jen"),
    (40, "鸳鸯", "Yüan Yang"),
    (40, "刘老老", "goody Liu"),
    (50, "宝琴", "Pao-ch"),
    (50, "湘云", "Hsiang-yün"),
    (56, "宝钗", "Pao-ch"),
])
def test_correspondence_anchors_share_a_reading_block(chapter, chinese, english):
    assert any(chinese in row["zh"] and english.casefold() in row["en"].casefold()
               for row in corpus()[chapter])


def test_a_draft_or_unpaired_span_is_explicit():
    rows = [row for chapter in corpus().values() for row in chapter]
    assert any(row["alignment"] == "uncertain" for row in rows)
    for row in rows:
        if row["alignment"] in ("reviewed", "paired-draft"):
            assert row["zh"] and row["en"]
        if row["alignment"] == "chinese-only":
            assert row["zh"] and not row["en"] and row["translator"] is None


def test_stale_concordance_does_not_silently_remap_passages(sources):
    chinese, english = sources
    with pytest.raises(ValueError, match="Source boundaries changed"):
        build.passage_rows(1, chinese[1], english[1], {"sha256": "stale", "blocks": []})
