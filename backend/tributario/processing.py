import re
import unicodedata
import pymupdf


def segments(path):
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass:
            raise ValueError("El PDF está protegido.")
        for page_number, page in enumerate(pdf, 1):
            # Native PDF order preserves the SIN leaflet's columns. Sorting individual
            # lines by their y coordinate interleaves unrelated columns in that PDF.
            raw = unicodedata.normalize("NFC", page.get_text(sort=False))
            # Split at explicit article headings, so a chunk cannot inherit a different article.
            sections = re.split(r"(?im)(?=^\s*art[ií]culo\s+\d+\b)", raw)
            ordinal = 0
            for section in sections:
                text = " ".join(section.split())
                heading = re.match(r"(?i)art[ií]culo\s+\d+(?:\s+(?:bis|ter))?\b", text)
                words = text.split()
                for start in range(0, len(words), 64):
                    passage = words[start : start + 80]
                    yield page_number, ordinal, " ".join(passage), heading.group() if heading else ""
                    ordinal += 1
                    if start + 80 >= len(words):
                        break
