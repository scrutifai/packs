#!/bin/bash
# Tesseract and OCRmyPDF: Reads the text in scanned pages and photos, and makes scanned PDFs searchable.
. /packs/lib.sh

# English comes with tesseract-ocr. The other lines add Arabic, German, French, Spanish and Turkish.
apt_install tesseract-ocr ocrmypdf \
    tesseract-ocr-ara tesseract-ocr-deu tesseract-ocr-fra tesseract-ocr-spa tesseract-ocr-tur

pack_done "$(apt_version tesseract-ocr)"
