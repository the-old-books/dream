# Reading concordance

`concordance.json` records chapter fingerprints and sequential spans for
the 56 chapters available in both languages. Each span is a Chinese
segment count, an English segment count, and a review state:

- `reviewed` identifies a pairing checked directly in both chapter texts.
- `paired-draft` identifies a correspondence projected from the prior China
  edition onto intact sentences or metrical lines.
- `uncertain` identifies a weak correspondence or a passage without a
  counterpart in the other witness.

The build records segment ranges in `build/alignment.jsonl` and checks
that every source character is retained in order within its own chapter.
Chapter title couplets are separate from the narrative. Display
whitespace is normalized, and Joly’s Gutenberg emphasis markers are
treated as formatting.

`chinese-collation.json` contains exact original and corrected sequences,
with the expected number of occurrences. The supplied Chinese files are
the witness. The repair of `纨?` in chapter 1 and the hair-bun character
in chapter 7 are supported by the received Cheng-Yi text. Other restored
sequences use the matching context in the local China edition’s Gutenberg
transcription or the same clearly identifiable word in repeated contexts.
[Cheng-Yi chapters 1–10](https://zh.wikisource.org/wiki/紅樓夢（程乙本）/第一回_至第十回) · [Gutenberg Chinese text](https://www.gutenberg.org/ebooks/24264)

For a fresh draft, use `python3 scripts/align.py PATH/TO/corpus.json.gz`
with the China Dream edition’s corpus and the optional `rapidfuzz` and
`opencc-python-reimplemented` packages. Review affected blocks before
reassigning passage addresses. Ordinary builds use the saved spans.
