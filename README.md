# 紅樓夢 · Dream of the Red Chamber

The received 120-chapter novel, with paintings from the Qing album credited
to Sun Wen and Sun Yunmo. Joly’s English sits beside the Chinese in
chapters 1–56. The remaining chapters continue in Chinese.

## Build

Run `make` with Python 3.11 or later, LuaLaTeX, latexmk and qpdf. The
typesetting uses Source Han Serif TC, Libertinus Serif and Noto Sans
Cuneiform, with IM FELL English SC for the title when installed. The PDF
is `build/dream.pdf`.
`make open` opens it and `make check` verifies chapter and passage coverage
with pytest.

Run `make dream-publish` to build an outlined print PDF and a checked EPUB
in `runtime/`. Set `PUBLISH_EBOOK=0` for the PDF alone, or run `make dream-ebook`
for the EPUB alone. Print outlining needs Ghostscript, qpdf and Poppler.
EPUB generation needs Pandoc and EPUBCheck.

Reading blocks use chapter-local addresses such as `001:001`. Chinese prose
follows the punctuation and paragraph breaks of the reading text. The
layout retains metrical lines when the source makes them distinguishable.
These are editorial addresses for a prose novel with embedded poetry. The
received text provides the chapter numbers and chapter couplet headings.

The opening blocks have been checked directly against both texts. The
remaining bilingual spans are draft correspondences. They retain complete
source segments and rely on the existing semantic concordance in the China
edition. Source variation or weak boundary evidence is shown with the
languages stacked. Generate chapter files with `make data` and inspect the
segment numbers and review states in `build/alignment.jsonl`.

For original commentary on a reading block, put TeX in a file such as
`com/001/001.tex`. The final argument of every generated verse block is
reserved for this text. Update the concordance deliberately if you need to
move a passage boundary. [Concordance format](data/README.md)

## Text and illustrations

The Chinese text follows the supplied chapter transcription from
Huangtuzhi’s dataset. Its 120 chapter titles and sequence belong to the
received tradition. The reading edition repairs the listed missing
characters while preserving the source files. A full collation against a
single historical witness remains to be done. [Chinese input dataset](https://github.com/Huangtuzhi/reality-of-Dream-of-Red-Mansions) · [1791 edition at the Library of Congress](https://www.loc.gov/item/2021666448/) · [Chinese collation](data/chinese-collation.json)

The English is H. Bencraft Joly’s two historical volumes as preserved
by Project Gutenberg. Chapter couplets sit with the chapter titles, and
the translation’s end matter stays outside the narrative. Joly’s
translation ends at chapter 56. [Volume I](https://www.gutenberg.org/ebooks/9603) · [Volume II](https://www.gutenberg.org/ebooks/9604)

The illustrated chapter sequence uses the supplied scans of the Lüshun
Museum album.
[Illustrations](img/README.md)

The writing-history plate compares historical forms of 山 and 日. The
series cover uses the Logos Demos mark from We The Nameless.
[Front-matter sources](frontmatter/README.md)
