CITATION_SERVICE_VERSION = "v3_clean_title"

"""
Citation service: generates formatted citations in GB/T 7714, APA 7, MLA 9, and IEEE.
Supports journal articles ([J]) and degree theses ([D]).
"""
import re


def _is_western_name(name: str) -> bool:
    cleaned = re.sub(r"[\s\-.'\u00b7]", "", name)
    if not cleaned:
        return False
    return all(c.isascii() and c.isalpha() for c in cleaned)


def _is_valid_author(name: str) -> bool:
    if not name or not name.strip():
        return False
    name = name.strip()
    if re.fullmatch(r"\d[\d\s\-.,:;()]*", name):
        return False
    if len(name) < 2:
        return False
    noise = {"and", "the", "of", "et", "al", "pp", "vol", "no", "doi", "university", "null", "none"}
    if name.lower() in noise:
        return False
    # Metadata labels accidentally extracted as author names
    if re.search(r"题目|标题|作者|摘要|关键词|学位|单位代码|学号|密级|分类|年月|届|指导", name, re.IGNORECASE):
        return False
    return True


def _clean_title(title: str) -> str:
    """Strip common metadata labels accidentally left in the title."""
    if not title:
        return ""
    t = str(title).strip()
    for prefix in ("题目：", "题目:", "论文题目：", "论文题目:", "论文题目 :", "题　目：", "题目 ：", "Title：", "Title:"):
        if t.startswith(prefix):
            t = t[len(prefix):].strip()
            break
    while t and t[0] in "：:。.":
        t = t[1:].strip()
    return t


def _split_name(name: str) -> tuple:
    name = name.strip()
    if not name:
        return name, ""
    if re.search(r"[\u4e00-\u9fff]", name):
        return name, ""
    parts = [p for p in re.split(r"\s+", name) if p]
    if not parts:
        return name, ""
    if len(parts) == 1:
        return parts[0], ""
    return " ".join(parts[:-1]), parts[-1]


def _clean_authors(authors) -> list:
    """Return a cleaned list of author dicts, dropping obvious noise."""
    cleaned = []
    for a in authors or []:
        if isinstance(a, str):
            name = a
            affiliation = ""
        elif isinstance(a, dict):
            name = a.get("name", "") or ""
            affiliation = a.get("affiliation", "") or ""
        else:
            continue
        if _is_valid_author(name):
            cleaned.append({"name": name.strip(), "affiliation": affiliation})
    return cleaned


def _initials(given: str) -> str:
    return "".join(p[0].upper() for p in given.split() if p)


def _initials_dotted(given: str) -> str:
    return " ".join(p[0].upper() + "." for p in given.split() if p)


def _gb7714_author(authors: list) -> str:
    """GB/T 7714-2015: Chinese names as-is (comma no space); Western names surname ALL CAPS + initials."""
    names = []
    any_western = False
    for a in authors:
        name = a["name"]
        if _is_western_name(name):
            given, family = _split_name(name)
            if family and given:
                initials = " ".join(p[0].upper() for p in given.split() if p)
                names.append(f"{family.upper()} {initials}")
                any_western = True
            else:
                names.append(name)
                any_western = True
        else:
            names.append(name)
    if not names:
        return ""
    if any_western:
        if len(names) <= 3:
            return ", ".join(names)
        return ", ".join(names[:3]) + ", et al."
    if len(names) <= 3:
        return ",".join(names)
    return ",".join(names[:3]) + ",等"


def _apa_author(authors: list) -> str:
    names = []
    for a in authors:
        name = a["name"]
        if _is_western_name(name):
            given, family = _split_name(name)
            if family and given:
                names.append(f"{family}, {_initials_dotted(given)}")
            else:
                names.append(name)
        else:
            names.append(name)
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) <= 20:
        return ", ".join(names[:-1]) + ", & " + names[-1]
    return ", ".join(names[:19]) + ", ... " + names[-1]


def _mla_author(authors: list) -> str:
    formatted = []
    for i, a in enumerate(authors):
        name = a["name"]
        if _is_western_name(name):
            given, family = _split_name(name)
            if family and given:
                formatted.append(f"{family}, {given}" if i == 0 else f"{given} {family}")
            else:
                formatted.append(name)
        else:
            formatted.append(name)
    if not formatted:
        return ""
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]}, and {formatted[1]}"
    return f"{formatted[0]}, et al."


def _ieee_author(authors: list) -> str:
    names = []
    for a in authors:
        name = a["name"]
        if _is_western_name(name):
            given, family = _split_name(name)
            if family and given:
                names.append(f"{_initials_dotted(given)} {family}")
            else:
                names.append(name)
        else:
            names.append(name)
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) <= 6:
        return ", ".join(names[:-1]) + " and " + names[-1]
    return ", ".join(names[:6]) + " et al."


def _meta(paper: dict, key: str, default: str = "") -> str:
    metadata = paper.get("metadata") or {}
    value = metadata.get(key) or paper.get(key) or ""
    return str(value).strip() or default


def _is_thesis(paper: dict) -> bool:
    ptype = _meta(paper, "type").lower()
    return ptype in ("thesis", "master_thesis", "doctor_thesis", "master", "phd", "dissertation")


def _thesis_label(paper: dict) -> str:
    ptype = _meta(paper, "type").lower()
    if ptype in ("doctor_thesis", "phd", "dissertation"):
        return "博士论文"
    return "硕士论文"


def generate_gb7714(paper: dict) -> str:
    """GB/T 7714-2015: 作者.题名[J].刊名,年,卷(期):页码. or 作者.题名[D].学校,年份."""
    author_str = _gb7714_author(_clean_authors(paper.get("authors", [])))
    title = _clean_title(paper.get("title") or "")
    year = paper.get("year")
    ref = ""
    if author_str:
        ref += f"{author_str}."
    if title:
        if _is_thesis(paper):
            ref += f"{title}[D]."
        else:
            ref += f"{title}[J]."
    if _is_thesis(paper):
        institution = _meta(paper, "institution")
        if institution:
            ref += f"{institution},"
        if year:
            ref += str(year)
        ref += "."
        return ref
    journal = (paper.get("journal") or "").strip()
    volume = _meta(paper, "volume")
    issue = _meta(paper, "issue")
    pages = _meta(paper, "pages")
    if journal:
        ref += f"{journal},"
    if year:
        ref += str(year)
        if volume and issue:
            ref += f",{volume}({issue})"
        elif volume:
            ref += f",{volume}"
        elif issue:
            ref += f"({issue})"
        if pages:
            ref += f":{pages}"
    ref += "."
    return ref


def generate_apa(paper: dict) -> str:
    author_str = _apa_author(_clean_authors(paper.get("authors", [])))
    year = paper.get("year")
    title = _clean_title(paper.get("title") or "").rstrip(".")
    ref = ""
    if author_str:
        ref += author_str
        if not author_str.endswith("."):
            ref += "."
        ref += " "
    if year:
        ref += f"({year}). "
    if title:
        ref += f"{title}. "
    if _is_thesis(paper):
        label = _thesis_label(paper)
        institution = _meta(paper, "institution")
        if institution:
            ref += f"[{label}, {institution}]."
        else:
            ref += f"[{label}]."
        return ref
    journal = (paper.get("journal") or "").strip()
    volume = _meta(paper, "volume")
    issue = _meta(paper, "issue")
    pages = _meta(paper, "pages")
    doi = (paper.get("doi") or "").strip()
    if journal:
        ref += journal
        if volume:
            ref += f", {volume}({issue})" if issue else f", {volume}"
        if pages:
            ref += f", {pages}"
    ref += "."
    if doi:
        ref += f" https://doi.org/{doi}"
    return ref


def generate_mla(paper: dict) -> str:
    author_str = _mla_author(_clean_authors(paper.get("authors", [])))
    title = _clean_title(paper.get("title") or "").rstrip(".")
    year = paper.get("year")
    ref = ""
    if author_str:
        ref += f"{author_str}. "
    if title:
        ref += f'"{title}." '
    if _is_thesis(paper):
        label = _thesis_label(paper)
        institution = _meta(paper, "institution")
        if institution:
            ref += f"{institution}, {label}"
        else:
            ref += label
        if year:
            ref += f", {year}"
        ref += "."
        return ref
    journal = (paper.get("journal") or "").strip()
    volume = _meta(paper, "volume")
    issue = _meta(paper, "issue")
    pages = _meta(paper, "pages")
    doi = (paper.get("doi") or "").strip()
    if journal:
        ref += journal
        if volume:
            ref += f", vol. {volume}" + (f", no. {issue}" if issue else "")
        if year:
            ref += f", {year}"
        if pages:
            ref += f", pp. {pages}"
        ref += "."
    else:
        if year:
            ref += f"{year}."
        else:
            ref += "."
    if doi:
        ref += f" doi:{doi}."
    return ref


def generate_ieee(paper: dict) -> str:
    author_str = _ieee_author(_clean_authors(paper.get("authors", [])))
    title = _clean_title(paper.get("title") or "").rstrip(".")
    year = paper.get("year")
    ref = ""
    if author_str:
        ref += f"{author_str}, "
    if title:
        ref += f'"{title}", '
    if _is_thesis(paper):
        label = _thesis_label(paper)
        institution = _meta(paper, "institution")
        if institution:
            ref += f"{label}, {institution}"
        else:
            ref += label
        if year:
            ref += f", {year}"
        ref += "."
        return ref
    journal = (paper.get("journal") or "").strip()
    volume = _meta(paper, "volume")
    issue = _meta(paper, "issue")
    pages = _meta(paper, "pages")
    doi = (paper.get("doi") or "").strip()
    if journal:
        ref += journal
        if volume:
            ref += f", vol. {volume}" + (f", no. {issue}" if issue else "")
        if pages:
            ref += f", pp. {pages}"
        if year:
            ref += f", {year}"
        ref += "."
    else:
        if year:
            ref += f"{year}."
        else:
            ref += "."
    if doi:
        ref += f" doi: {doi}."
    return ref


def generate_citation(paper: dict, style: str = "apa") -> str:
    style = style.lower().replace("-", "").replace(" ", "")
    generators = {
        "gb7714": generate_gb7714,
        "apa": generate_apa,
        "mla": generate_mla,
        "ieee": generate_ieee,
    }
    gen = generators.get(style, generators["apa"])
    return gen(paper)


def generate_all_styles(paper: dict) -> dict:
    return {
        "gb7714": generate_gb7714(paper),
        "apa": generate_apa(paper),
        "mla": generate_mla(paper),
        "ieee": generate_ieee(paper),
    }