"""PDF parsing service with proper encoding handling for Chinese PDFs."""
import re
from pathlib import Path
from typing import Optional
import fitz

DOI_PATTERN = re.compile(r"10\.\d{4,}/[-._;()/:A-Za-z0-9]+", re.IGNORECASE)

SECTION_NAMES = [
    "Abstract", "Introduction", "Background", "Related Work",
    "Literature Review", "Methodology", "Methods", "Research Design",
    "Results", "Findings", "Experiments", "Evaluation",
    "Discussion", "Conclusion", "Conclusions", "References",
    "Bibliography", "Appendix", "Acknowledgments",
    # Chinese
    "\u6458\u8981", "\u5f15\u8a00", "\u7efc\u8ff0", "\u65b9\u6cd5",
    "\u7ed3\u679c", "\u8ba8\u8bba", "\u7ed3\u8bba", "\u53c2\u8003\u6587\u732e",
]


def _fix_encoding(text: str) -> str:
    """Try to fix garbled text by testing different encodings."""
    if not text:
        return text
    # Check if it's already valid by seeing if it has replacement chars
    if "\ufffd" in text:
        # Try to re-encode as latin-1 then decode as gbk
        try:
            raw = text.encode("latin-1")
            decoded = raw.decode("gbk")
            return decoded
        except:
            pass
    return text


def extract_doi(text: str) -> Optional[str]:
    match = DOI_PATTERN.search(text)
    if match:
        return match.group(0).rstrip(".,;)")
    return None



def _norm_fullwidth(text: str) -> str:
    """Convert full-width ASCII variants to normal ASCII."""
    table = str.maketrans(
        "\uff10\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18\uff19\uff21\uff22\uff23\uff24\uff25\uff26\uff27\uff28\uff29\uff2a\uff2b\uff2c\uff2d\uff2e\uff2f\uff30\uff31\uff32\uff33\uff34\uff35\uff36\uff37\uff38\uff39\uff3a\uff41\uff42\uff43\uff44\uff45\uff46\uff47\uff48\uff49\uff4a\uff4b\uff4c\uff4d\uff4e\uff4f\uff50\uff51\uff52\uff53\uff54\uff55\uff56\uff57\uff58\uff59\uff5a\uff0d\uff0e\uff0f\uff08\uff09\uff1a\uff1b\uff0c\uff1f\uff01\uff5b\uff5d\uff5f\uff20\uff3b\uff3d\u3002",
        "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-/:();,.?!{}_@[].",
    )
    return text.translate(table)


def parse_citation_line(text: str) -> dict:
    """Parse a standard GB/T 7714 citation line found in Chinese journal PDFs.

    Handles [J] journal articles, [D] theses, [M] books, [C] conference papers,
    and [N] newspaper articles, with both full-width and ASCII punctuation.
    """
    if not text:
        return {}
    m = re.search(r"引文格式\s*[：:;]\s*(.+)", text)
    if not m:
        return {}
    line = m.group(1).strip()
    if not line:
        return {}

    doc = re.search(r"[\[［]\s*([A-Za-z/ＪＤＭＣＮＲ]+)\s*[\]］]", line)
    raw_type_code = doc.group(1) if doc else "J"
    type_code = raw_type_code.upper().replace("Ｊ", "J").replace("Ｄ", "D").replace("Ｍ", "M").replace("Ｃ", "C").replace("Ｎ", "N").replace("Ｒ", "R")

    marker_candidates = []
    if "[" + type_code + "]" in line:
        marker_candidates.append("[" + type_code + "]")
    if "［" + raw_type_code + "］" in line:
        marker_candidates.append("［" + raw_type_code + "］")
    marker = marker_candidates[0] if marker_candidates else None
    if not marker:
        return {}

    before, rest = line.split(marker, 1)
    before = before.strip()
    rest = rest.strip().lstrip("．").lstrip("。").lstrip(".").strip()

    # Split author part from title at the full-width period used by GB/T 7714.
    title = ""
    authors = []
    if "．" in before:
        author_part, title = before.rsplit("．", 1)
        authors = [a.strip() for a in re.split(r"[，,、]", author_part) if a.strip()]
    elif "。" in before:
        author_part, title = before.rsplit("。", 1)
        authors = [a.strip() for a in re.split(r"[，,、]", author_part) if a.strip()]
    else:
        parts = before.rsplit(".", 1)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            author_part, title = parts
            authors = [a.strip() for a in re.split(r"[，,、]", author_part) if a.strip()]
        else:
            title = before
    title = title.strip()

    journal = ""
    year = volume = issue = pages = ""
    institution = ""

    if type_code in ("D", "M", "C", "R"):
        # 作者.题名[D].学校,年份. or 作者.题名[M].出版地:出版社,年份.
        # First split off the publication item, then the year token.
        pub_parts = [p.strip() for p in re.split(r"[，,]", rest) if p.strip()]
        if pub_parts:
            inst_or_pub = pub_parts[0].strip().lstrip("：:").strip()
            if ":" in inst_or_pub or "：" in inst_or_pub:
                # 出版地:出版者
                institution = inst_or_pub.split("：")[-1].split(":")[-1].strip()
            else:
                institution = inst_or_pub
        if len(pub_parts) >= 2:
            year_norm = _norm_fullwidth(pub_parts[1])
            ym = re.search(r"(\d{4})", year_norm)
            if ym:
                year = ym.group(1)
    else:
        # Journal / newspaper: 刊名,年,卷(期):页码.
        parts = [p.strip() for p in re.split(r"[，,]", rest) if p.strip()]
        if parts:
            journal = parts[0].strip()
        if len(parts) >= 2:
            year_norm = _norm_fullwidth(parts[1])
            ym = re.match(r"(\d{4})", year_norm)
            if ym:
                year = ym.group(1)
        if len(parts) >= 3:
            tail_norm = _norm_fullwidth(parts[2])
            vm = re.match(r"\s*(\d+)\s*[\(（]\s*(\d+)\s*[\)）]\s*[：:;]\s*([\d\-–—]+)", tail_norm)
            if vm:
                volume = vm.group(1)
                issue = vm.group(2)
                pages = vm.group(3).replace("–", "-").replace("—", "-")

    return {
        "title": title,
        "authors": authors,
        "journal": journal,
        "year": int(year) if year.isdigit() else None,
        "volume": volume,
        "issue": issue,
        "pages": pages,
        "type_code": type_code,
        "institution": institution,
    }


def extract_abstract(pages: list) -> str:
    abstract_text = ""
    in_abstract = False
    for p in pages[:5]:
        for line in p["text"].split("\n"):
            line = line.strip()
            if re.match(r"^Abstract\b", line, re.IGNORECASE):
                in_abstract = True
                continue
            if in_abstract:
                if re.match(r"^(Introduction|Keywords|1\.|I\.)", line, re.IGNORECASE):
                    in_abstract = False
                    break
                abstract_text += " " + line
    return abstract_text.strip()


def extract_keywords(pages: list) -> list:
    for p in pages[:3]:
        text = p["text"]
        match = re.search(r"Keywords?\s*[:\-]\s*(.+)", text, re.IGNORECASE)
        if match:
            kw_text = match.group(1)
            keywords = [k.strip().strip(".") for k in kw_text.split(",") if k.strip()]
            return keywords
    return []


def parse_pdf(file_path: str | Path) -> dict:
    doc = fitz.open(file_path)

    pdf_meta = doc.metadata or {}

    # Fix metadata encoding
    meta_title = _fix_encoding(pdf_meta.get("title", "") or "")
    meta_author = _fix_encoding(pdf_meta.get("author", "") or "")

    pages = []
    full_text = ""
    toc = []

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        text = page.get_text("text")
        text = text.strip()
        pages.append({"index": page_idx + 1, "text": text, "char_count": len(text)})
        full_text += f"\n\n--- PAGE {page_idx + 1} ---\n\n{text}"

    # Extract year from creation date
    year = None
    cd = pdf_meta.get("creationDate", "")
    year_match = re.search(r"D:(\d{4})", cd)
    if year_match:
        year = int(year_match.group(1))

    # Extract DOI
    doi = ""
    if pages:
        doi = extract_doi(pages[0]["text"]) or ""

    # Build TOC from document outline
    raw_toc = doc.get_toc()
    if raw_toc:
        for item in raw_toc:
            level, title_text, page_num = item
            toc.append({"level": level, "title": title_text, "page": page_num})

    # Title extraction: prioritize first page content over PDF metadata
    title = ""
    if pages:
        first_text = pages[0]["text"]
        first_lines = [l.strip() for l in first_text.split("\n") if l.strip()]
        
        # CNKI format: look for 论文题目： or 题目：
        cnki_title_markers = ["\u8bba\u6587\u9898\u76ee\uff1a", "\u8bba\u6587\u9898\u540d\uff1a",
                              "Title\u000d", "\u9898\u76ee\uff1a", "文\u7ae0\u6807\u9898\uff1a"]
        for marker in cnki_title_markers:
            for line in first_lines:
                if marker in line:
                    title = line.split(marker, 1)[-1].strip()
                    break
            if title:
                break
        
        # If not found, try to find the longest line that's not metadata
        if not title:
            skip_prefixes = ["\u5206\u7c7b\u7f16\u53f7", "\u5355\u4f4d\u4ee3\u7801", 
                            "\u5bc6\u7ea7", "\u5b66\u53f7", "\u7814\u7a76\u751f", 
                            "\u5b66\u4f4d\u8bba\u6587", "DOI", "doi", "http", "ISSN", "vol\.",
                            "\u5e74\u7b2c", # 年第 = 年第 (年第)
                            "\u603b\u7b2c"] # 总第 = 总第 (总第)
            for line in first_lines:
                if len(line) < 10:
                    continue
                if any(line.startswith(p) for p in skip_prefixes):
                    continue
                if any(p in line for p in ["\u5e74\u7b2c", "\u603b\u7b2c", "ISSN", "DOI", "doi"]):
                    continue
                if re.match(r"^\d{1,4}$", line.strip()):
                    continue
                if re.match(r"^\d{4}\.", line.strip()):
                    continue
                if re.match(r"^\d{4}\u5e74", line.strip()):
                    continue
                if re.match(r"^[A-Z\s]{3,30}$", line.strip()):
                    continue
                if not any(line.lower().startswith(s.lower()[:5]) for s in SECTION_NAMES):
                    title = line
                    break
        
        # Fallback: use longest line (often the title in many PDFs)
        if not title:
            candidates = [l for l in first_lines if len(l) >= 10 and 
                         not any(l.startswith(p) for p in skip_prefixes)]
            if candidates:
                title = max(candidates, key=len)
    
    # Fallback to metadata title
    if not title and meta_title:
        title = meta_title


    # Detect thesis type from first page (Chinese/English master/PhD dissertation)
    thesis_type = ""
    institution = ""
    first_page_text_lower = (pages[0]["text"] if pages else "").lower()
    first_page_norm = (pages[0]["text"] if pages else "").replace("\u3000", " ").replace("\ufeff", " ")
    if any(k in first_page_text_lower for k in ["dissertation", "doctoral thesis", "ph.d", "phd", "doctor of philosophy", "doctorate"]):
        thesis_type = "doctor_thesis"
    elif any(k in first_page_norm for k in ["\u535a\u58eb\u5b66\u4f4d\u8bba\u6587", "\u535a\u58eb\u7814\u7a76\u751f\u5b66\u4f4d\u8bba\u6587", "\u535a\u58eb\u8bba\u6587"]):
        thesis_type = "doctor_thesis"
    elif any(k in first_page_norm for k in ["\u7855\u58eb\u5b66\u4f4d\u8bba\u6587", "\u7855\u58eb\u7814\u7a76\u751f", "\u7814\u7a76\u751f\u5b66\u4f4d\u8bba\u6587", "\u5b66\u4f4d\u8bba\u6587"]):
        thesis_type = "master_thesis"
    if not thesis_type:
        if re.search(r"university|college|institute|\u5927\u5b66|\u5b66\u9662", first_page_norm, re.IGNORECASE):
            for kw in ["\u6bd5\u4e1a\u8bba\u6587", "\u5b66\u4f4d\u8bba\u6587", "\u8bba\u6587"]:
                if kw in first_page_norm:
                    thesis_type = "master_thesis"
                    break

    # Extract institution name for theses
    if thesis_type:
        cn_uni = re.search(r"(?:[\u4e00-\u9fff]{2,10}(?:\u5927\u5b66|\u5b66\u9662))", first_page_norm)
        if cn_uni:
            institution = cn_uni.group(0)
        else:
            en_uni = re.search(r"((?:[A-Z][a-zA-Z&.\- ]+?(?:University|College|Institute|School)[A-Za-z&.\- ]*))", first_page_norm)
            if en_uni:
                institution = en_uni.group(1).strip()

    # Author extraction: try first page, fallback to metadata
    authors = []
    
    # CNKI format: author name usually appears after 作者：
    if pages:
        first_text = pages[0]["text"]
        first_lines = [l.strip() for l in first_text.split("\n") if l.strip()]
        for i, line in enumerate(first_lines):
            if "\u5b66" in line and "\u53f7" in line:
                # Line with student number - skip to next line
                continue
            # Clean author lines have no spaces between characters
            stripped = line.replace(" ", "")
            if 2 <= len(stripped) <= 6 and sum(1 for c in stripped if "\u4e00" <= c <= "\u9fff") >= 2:
                # This might be just a name
                if i > 0 and len(first_lines[i-1]) > 5:
                    authors = [{"name": stripped, "affiliation": ""}]
                    break

    if not authors and meta_author and meta_author not in ("CNKI", "Administrator", "TTKN"):
        for a in meta_author.replace(";", ",").split(","):
            a = a.strip()
            if a and len(a) > 1:
                authors.append({"name": a, "affiliation": ""})

    # If no authors from metadata, try to extract from first page
    if not authors and pages:
        text = pages[0]["text"]
        # Look for author patterns (lines with commas between names)
        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue
            # Common Chinese author pattern: Name1 Name2 Name3
            parts = [p.strip() for p in line.replace("  ", " ").split()]
            if 1 <= len(parts) <= 5 and all(len(p) >= 2 for p in parts):
                # Check it's not a section header
                if not any(line.lower().startswith(s.lower()[:4]) for s in SECTION_NAMES):
                    if len(line) < 80:  # Not too long to be a paragraph
                        authors = [{"name": a, "affiliation": ""} for a in parts]
                        break

    doc.close()

    sections_found = []
    for p in pages[:20]:
        for line in p["text"].split("\n"):
            line = line.strip()
            if len(line) < 3 or len(line) > 200:
                continue
            if any(line.lower().startswith(s.lower()[:5]) for s in SECTION_NAMES):
                if line not in sections_found:
                    sections_found.append(line)

    # TOC fallback from sections
    if not toc:
        for p in pages[:30]:
            for line in p["text"].split("\n"):
                line = line.strip()
                if any(line.lower().startswith(s.lower()[:5]) for s in SECTION_NAMES):
                    toc.append({"level": 1, "title": line, "page": p["index"]})

    return {
        "metadata": {
            "title": title or meta_title or Path(str(file_path)).stem,
            "author": meta_author,
            "year": year,
            "type": thesis_type,
            "institution": institution,
        },
        "pages": pages,
        "toc": toc,
        "doi": doi,
        "authors": authors,
        "sections_detected": sections_found,
        "page_count": len(pages),
        "full_text": full_text,
    }


def chunk_text(pages: list[dict], chunk_size: int = 1500, overlap: int = 200) -> list[dict]:
    chunks = []
    buffer = ""
    buffer_page_start = 0
    buffer_page_end = 0
    for page in pages:
        text = page["text"]
        if not text:
            continue
        if len(buffer) + len(text) < chunk_size:
            if buffer:
                buffer += "\n" + text
            else:
                buffer = text
                buffer_page_start = page["index"]
            buffer_page_end = page["index"]
        else:
            if buffer:
                chunks.append({"content": buffer, "page_start": buffer_page_start, "page_end": buffer_page_end, "section": ""})
            buffer = text
            buffer_page_start = page["index"]
            buffer_page_end = page["index"]
    if buffer:
        chunks.append({"content": buffer, "page_start": buffer_page_start, "page_end": buffer_page_end, "section": ""})
    
    result = []
    for i, chunk in enumerate(chunks):
        content = chunk["content"]
        if i > 0 and overlap > 0:
            prev = chunks[i - 1]["content"]
            overlap_text = prev[-overlap:] if len(prev) > overlap else prev
            content = overlap_text + "\n" + content
        result.append({"content": content, "page_start": chunk["page_start"], "page_end": chunk["page_end"], "section": chunk["section"]})
    return result
