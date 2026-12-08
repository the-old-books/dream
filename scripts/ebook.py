#!/usr/bin/env python3
"""Export the aligned reading text and chapter illustrations for EPUB."""

from html import escape
from itertools import groupby
import json
from operator import itemgetter
import subprocess

from build import OUTPUT, chapter_images, read_commentary, read_en_chapters, read_zh_chapters


def paragraph(text, language):
    lines = "<br />".join(map(escape, text.splitlines()))
    print(f'<p><span lang="{language}">{lines}</span></p>')


def main():
    chinese = read_zh_chapters()
    english = read_en_chapters()
    images = chapter_images()
    with (OUTPUT / "alignment.jsonl").open(encoding="utf-8") as source:
        for number, blocks in groupby(map(json.loads, source), key=itemgetter("chapter")):
            rows = list(blocks)
            commentary = read_commentary(number, len(rows))
            print(f'<h1 id="chapter-{number}">第{number}回 {escape(chinese[number].title)}</h1>')
            if number in english:
                paragraph(english[number].title, "en")
            for image in images[number]:
                print(f'<p><img src="{escape(image.as_posix())}" alt="{escape(image.stem)}" /></p>')
            for row in rows:
                verse = row["verse"]
                anchor = row["id"].replace(":", "-")
                print(f'<div class="passage" id="passage-{anchor}">')
                if row["zh"]:
                    paragraph(row["zh"], "zh-Hant")
                if row["en"]:
                    paragraph(row["en"], "en")
                if commentary.get(verse):
                    rendered = subprocess.run(
                        ["pandoc", "--from=latex", "--to=html"],
                        input=commentary[verse], text=True, capture_output=True, check=True,
                    )
                    print(rendered.stdout)
                print("</div>")


if __name__ == "__main__":
    main()
