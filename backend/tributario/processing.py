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
            article = ""
            ordinal = 0
            pending = []
            paragraphs = []
            for block in page.get_text("blocks", sort=False):
                if block[6] != 0:
                    continue
                raw = unicodedata.normalize("NFC", block[4])
                for part in re.split(r"(?im)(?=^\s*art[ií]culo\s+\d+\b)", raw):
                    words = part.split()
                    if not words:
                        continue
                    title = re.match(r"(?i)art[ií]culo\s+\d+(?:\s+(?:bis|ter))?\b", " ".join(words))
                    if title:
                        if pending:
                            paragraphs.append((article, pending))
                            pending = []
                        article = title.group()
                    pending.extend(words)
                    # Retain short captions with their explanatory text. Separate
                    # independent PDF paragraphs before applying the size limit.
                    if len(words) >= 9 or len(pending) >= 64:
                        paragraphs.append((article, pending))
                        pending = []
            if pending:
                paragraphs.append((article, pending))
            for article, words in paragraphs:
                for start in range(0, len(words), 64):
                    yield page_number, ordinal, " ".join(words[start : start + 80]), article
                    ordinal += 1
                    if start + 80 >= len(words):
                        break
