# Tesseract and OCRmyPDF

- Text from a picture: `tesseract page.png out` writes `out.txt`. Add `-l deu` for German.
- Languages installed: `tesseract --list-langs` (English, Arabic, German, French, Spanish, Turkish).
- A scanned PDF that can be searched: `ocrmypdf scan.pdf searchable.pdf`. Add `-l tur` for Turkish.
- Text of a PDF afterwards: `pdftotext searchable.pdf -`.
