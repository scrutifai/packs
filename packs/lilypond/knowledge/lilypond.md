# LilyPond

- Make the PDF: `lilypond song.ly` writes `song.pdf`. Add `--png` for a picture.
- A small file:

```
\version "2.24.0"
\score {
  \relative c' { \key c \major \time 4/4 c4 d e f | g2 g | a4 a a a | g1 }
  \layout { }
  \midi { }
}
```

- The `\midi { }` line also writes `song.midi`.
