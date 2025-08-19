# FILE: elza_mini/core/resources.py | TIMESTAMP: 2025-08-16T10:20:00+03:00
"""
Vienkāršs loaderis, kas nolasa CSS-līdzīgo 'elza-theme.txt' (tavs fails):
:root { --atslēga: vērtība; ... }
@strings { key: "Teksts"; ... }

Atdod:
  THEME  -> dict ar mainīgajiem (str vērtības)
  STRINGS-> dict ar lokalizētajiem tekstiem
"""
from __future__ import annotations
import pathlib, re

def load_theme_strings(path: str | pathlib.Path):
    p = pathlib.Path(path)
    if not p.exists():
        return {}, {}
    txt = p.read_text(encoding="utf-8")

    # izmetam komentārus (# ..)
    lines = []
    for ln in txt.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"): 
            continue
        lines.append(ln)
    src = "\n".join(lines)

    # izvelkam :root { .. }
    m_vars = re.search(r":root\s*\{(.*?)\}", src, re.S)
    vars_block = m_vars.group(1) if m_vars else ""
    THEME = {}
    for m in re.finditer(r"--([A-Za-z0-9_\-]+)\s*:\s*(.+?);", vars_block):
        key, val = m.group(1), m.group(2).strip()
        # noņem pēdiņas, ja ir
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        THEME[key] = val

    # izvelkam @strings { .. }
    m_str = re.search(r"@strings\s*\{(.*?)\}", src, re.S)
    strings_block = m_str.group(1) if m_str else ""
    STRINGS = {}
    # atbalstām formātu: key: "value";
    for m in re.finditer(r"([A-Za-z0-9_\-]+)\s*:\s*\"(.*?)\"\s*;", strings_block, re.S):
        STRINGS[m.group(1)] = m.group(2)

    return THEME, STRINGS

# ērti palīgi
def s(strings: dict, key: str, default: str = "") -> str:
    return strings.get(key, default)
def t(theme: dict, key: str, default: str = "") -> str:
    return theme.get(key, default)
