#!/usr/bin/env python3
"""Generate a clean, fillable Microsoft Word (.docx) Family Tree Starter Worksheet.

Pure Python (zipfile + Office Open XML) — zero third-party dependencies.
Outputs: <project_root>/Family_Tree_Starter_Worksheet.docx
"""

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

OUT_PATH = Path(__file__).resolve().parent.parent / "Family_Tree_Starter_Worksheet.docx"

# Palette
NAVY = "1E3A5F"
GOLD = "B08D57"
SLATE_BG = "EEF3F8"
CALLOUT_BG = "F7F4EC"
LABEL_BG = "F5F7FA"
BORDER = "C8D4E0"
TEXT_DARK = "1F2933"
TEXT_MUTED = "52606D"

# Page geometry: US Letter 8.5 x 11", 0.65" left/right margins -> 7.2" = 10368 twips content width
CONTENT_W = 10368


def _rpr(bold=False, italic=False, size_pt=9.5, color=TEXT_DARK, font="Calibri"):
    parts = [
        f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>',
        f'<w:sz w:val="{int(size_pt * 2)}"/>',
        f'<w:szCs w:val="{int(size_pt * 2)}"/>',
        f'<w:color w:val="{color}"/>',
    ]
    if bold:
        parts.append("<w:b/>")
    if italic:
        parts.append("<w:i/>")
    return f"<w:rPr>{''.join(parts)}</w:rPr>"


def _run(text, bold=False, italic=False, size_pt=9.5, color=TEXT_DARK):
    return f'<w:r>{_rpr(bold=bold, italic=italic, size_pt=size_pt, color=color)}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def _para(runs_xml="", space_before=0, space_after=40, line=240, align="left", keep_next=False, p_borders=""):
    kn = "<w:keepNext/>" if keep_next else ""
    jc = f'<w:jc w:val="{align}"/>' if align != "left" else ""
    pb = f"<w:pBdr>{p_borders}</w:pBdr>" if p_borders else ""
    return (
        f"<w:p><w:pPr>{kn}{jc}{pb}"
        f'<w:spacing w:before="{space_before}" w:after="{space_after}" w:line="{line}" w:lineRule="auto"/>'
        f"</w:pPr>{runs_xml}</w:p>"
    )


def _banner(title, subtitle):
    xml = (
        f'<w:tbl><w:tblPr>'
        f'<w:tblW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:tblBorders>'
        f'<w:top w:val="none"/><w:left w:val="none"/><w:right w:val="none"/>'
        f'<w:bottom w:val="single" w:sz="18" w:space="0" w:color="{GOLD}"/>'
        f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
        f'<w:tblCellMar><w:top w:w="220" w:type="dxa"/><w:bottom w:w="200" w:type="dxa"/>'
        f'<w:left w:w="260" w:type="dxa"/><w:right w:w="260" w:type="dxa"/></w:tblCellMar>'
        f'</w:tblPr>'
        f'<w:tblGrid><w:gridCol w:w="{CONTENT_W}"/></w:tblGrid>'
        f'<w:tr><w:tc><w:tcPr><w:tcW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:shd w:val="clear" w:color="auto" w:fill="{NAVY}"/></w:tcPr>'
        + _para(_run(title, bold=True, size_pt=19, color="FFFFFF"), space_before=0, space_after=40, line=260)
        + _para(_run(subtitle, italic=True, size_pt=10, color="DCE6F2"), space_before=0, space_after=0, line=240)
        + '</w:tc></w:tr></w:tbl>'
    )
    return xml


def _callout(heading, bullets):
    inner = _para(_run(heading, bold=True, size_pt=10, color=NAVY), space_before=0, space_after=50, line=230)
    for b in bullets:
        label, body = b
        inner += _para(
            _run("•  ", bold=True, size_pt=9, color=GOLD)
            + _run(label, bold=True, size_pt=9, color=TEXT_DARK)
            + _run(body, size_pt=9, color=TEXT_DARK),
            space_before=0, space_after=35, line=230
        )
    return (
        f'<w:tbl><w:tblPr>'
        f'<w:tblW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:tblBorders>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{GOLD}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
        f'<w:tblCellMar><w:top w:w="130" w:type="dxa"/><w:bottom w:w="120" w:type="dxa"/>'
        f'<w:left w:w="180" w:type="dxa"/><w:right w:w="160" w:type="dxa"/></w:tblCellMar>'
        f'</w:tblPr>'
        f'<w:tblGrid><w:gridCol w:w="{CONTENT_W}"/></w:tblGrid>'
        f'<w:tr><w:tc><w:tcPr><w:tcW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:shd w:val="clear" w:color="auto" w:fill="{CALLOUT_BG}"/></w:tcPr>'
        + inner
        + '</w:tc></w:tr></w:tbl>'
    )


def _section_heading(title, note=""):
    bdr = f'<w:bottom w:val="single" w:sz="10" w:space="3" w:color="{NAVY}"/>'
    out = _para(
        _run(title, bold=True, size_pt=12.5, color=NAVY),
        space_before=200, space_after=40 if note else 70, line=240, keep_next=True, p_borders=bdr
    )
    if note:
        out += _para(
            _run(note, italic=True, size_pt=8.5, color=TEXT_MUTED),
            space_before=10, space_after=65, line=215, keep_next=True
        )
    return out


def _sub_heading(title):
    return _para(
        _run(title, bold=True, size_pt=10, color=NAVY),
        space_before=120, space_after=35, line=220, keep_next=True
    )


def _table_borders():
    return (
        f'<w:tblBorders>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{BORDER}"/>'
        f'<w:left w:val="single" w:sz="6" w:space="0" w:color="{BORDER}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{BORDER}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{BORDER}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'</w:tblBorders>'
    )


def _kv_table(rows, label_w=2950, row_height=340, title_bar=None):
    """Two-column fillable Label / Entry table. rows = list of (label, hint_or_empty)."""
    val_w = CONTENT_W - label_w
    xml = [
        f'<w:tbl><w:tblPr>'
        f'<w:tblW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:tblLayout w:type="fixed"/>'
        f'{_table_borders()}'
        f'<w:tblCellMar><w:top w:w="70" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/>'
        f'<w:left w:w="120" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tblCellMar>'
        f'</w:tblPr>'
        f'<w:tblGrid><w:gridCol w:w="{label_w}"/><w:gridCol w:w="{val_w}"/></w:tblGrid>'
    ]
    if title_bar:
        xml.append(
            f'<w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="320" w:hRule="atLeast"/></w:trPr>'
            f'<w:tc><w:tcPr><w:tcW w:w="{CONTENT_W}" w:type="dxa"/><w:gridSpan w:val="2"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{NAVY}"/><w:vAlign w:val="center"/></w:tcPr>'
            + _para(_run(title_bar, bold=True, size_pt=9.5, color="FFFFFF"), space_before=0, space_after=0, line=220)
            + '</w:tc></w:tr>'
        )
    for item in rows:
        h = row_height
        if isinstance(item, tuple) and len(item) == 3:
            label, hint, h = item
        elif isinstance(item, tuple):
            label, hint = item
        else:
            label, hint = item, ""
        val_runs = _run(hint, italic=True, size_pt=8, color="8A99A8") if hint else _run(" ")
        xml.append(
            f'<w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="{h}" w:hRule="atLeast"/></w:trPr>'
            f'<w:tc><w:tcPr><w:tcW w:w="{label_w}" w:type="dxa"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{LABEL_BG}"/><w:vAlign w:val="center"/></w:tcPr>'
            + _para(_run(label, bold=True, size_pt=8.8, color=TEXT_DARK), space_before=0, space_after=0, line=210)
            + f'</w:tc><w:tc><w:tcPr><w:tcW w:w="{val_w}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
            + _para(val_runs, space_before=0, space_after=0, line=210)
            + '</w:tc></w:tr>'
        )
    xml.append("</w:tbl>")
    return "".join(xml)


def _grid_table(headers, col_widths, num_rows, row_height=420, prefill_col0=None):
    """Multi-column fillable data table with shaded header row."""
    assert sum(col_widths) == CONTENT_W, f"Widths sum to {sum(col_widths)}, expected {CONTENT_W}"
    xml = [
        f'<w:tbl><w:tblPr>'
        f'<w:tblW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:tblLayout w:type="fixed"/>'
        f'{_table_borders()}'
        f'<w:tblCellMar><w:top w:w="65" w:type="dxa"/><w:bottom w:w="65" w:type="dxa"/>'
        f'<w:left w:w="90" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'
        f'</w:tblPr>'
        f'<w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths) + '</w:tblGrid>'
    ]
    # Header row
    xml.append('<w:tr><w:trPr><w:tblHeader/><w:cantSplit/><w:trHeight w:val="340" w:hRule="atLeast"/></w:trPr>')
    for h, w in zip(headers, col_widths):
        xml.append(
            f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="{SLATE_BG}"/><w:vAlign w:val="center"/></w:tcPr>'
            + _para(_run(h, bold=True, size_pt=8.2, color=NAVY), space_before=0, space_after=0, line=200)
            + '</w:tc>'
        )
    xml.append("</w:tr>")
    # Blank data rows
    for r in range(num_rows):
        xml.append(f'<w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="{row_height}" w:hRule="atLeast"/></w:trPr>')
        for ci, w in enumerate(col_widths):
            if ci == 0 and prefill_col0 and r < len(prefill_col0):
                cell_xml = _para(_run(prefill_col0[r], bold=True, size_pt=8, color=TEXT_MUTED), space_before=0, space_after=0, line=200)
                shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{LABEL_BG}"/>'
            else:
                cell_xml = _para(_run(" "), space_before=0, space_after=0, line=200)
                shd = ""
            xml.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shd}<w:vAlign w:val="center"/></w:tcPr>'
                + cell_xml + '</w:tc>'
            )
        xml.append("</w:tr>")
    xml.append("</w:tbl>")
    return "".join(xml)


def _open_box(prompt_text, height=1300):
    return (
        f'<w:tbl><w:tblPr>'
        f'<w:tblW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'{_table_borders()}'
        f'<w:tblCellMar><w:top w:w="90" w:type="dxa"/><w:bottom w:w="90" w:type="dxa"/>'
        f'<w:left w:w="130" w:type="dxa"/><w:right w:w="130" w:type="dxa"/></w:tblCellMar>'
        f'</w:tblPr>'
        f'<w:tblGrid><w:gridCol w:w="{CONTENT_W}"/></w:tblGrid>'
        f'<w:tr><w:trPr><w:cantSplit/><w:trHeight w:val="{height}" w:hRule="atLeast"/></w:trPr>'
        f'<w:tc><w:tcPr><w:tcW w:w="{CONTENT_W}" w:type="dxa"/><w:vAlign w:val="top"/></w:tcPr>'
        + _para(_run(prompt_text, italic=True, size_pt=8.5, color="8A99A8"), space_before=0, space_after=0, line=220)
        + '</w:tc></w:tr></w:tbl>'
    )


def _page_break():
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def _grandparent_table(title_bar):
    return _kv_table(
        [
            ("Full Name & Nicknames", "Include maiden name (if female) and any spelling variations"),
            ("Birth Date & Place", "Month/Day/Year (or approx. year) + City/State or Town/Country"),
            ("Death Date & Place", "Leave blank if living"),
            ("Marriage Date & Place", ""),
            ("Childhood / Adult Addresses", "Old street names, neighborhoods, or towns lived in"),
            ("Occupation / Employer", "e.g., seamstress, grocer, factory, railroad, teacher"),
            ("Military Service", "Branch & era (e.g., WWI, WWII, Korea) — if known"),
            ("Cemetery & Plot / Burial", "Cemetery name, town, section/lot if known"),
            ("Their Parents' Names", "If known (include mother's maiden name)"),
            ("Their Brothers & Sisters", "Names, nicknames, or married surnames"),
            ("Other Notes / Memories", "Churches attended, immigration stories, jobs, clubs", 500),
        ],
        label_w=2750,
        row_height=315,
        title_bar=title_bar,
    )


def build_document_xml():
    parts = []

    # ---- PAGE 1: WELCOME, SETUP & STARTING PERSON ----
    parts.append(_banner(
        "Family Tree Starter Worksheet",
        "Fill in whatever you know — partial answers, guesses, and blank spaces are completely welcome!"
    ))
    parts.append(_para("", space_before=0, space_after=80, line=120))
    parts.append(_callout("Quick Tips & Privacy Promise", [
        ("No perfection needed: ", "Type right inside the boxes. Even approximate years (\"around 1920\"), hometown guesses, or nicknames help unlock real historical records."),
        ("Living people stay private: ", "On the website, living relatives show birth year only. Exact birthdays and notes are encrypted behind a family passphrase, and street addresses are only shown for deceased ancestors."),
        ("No medical info needed: ", "Please skip health/medical details and Social Security numbers — we only need names, dates, places, jobs, stories, and burials."),
        ("How to fill out: ", "Works in Microsoft Word, Google Docs, or LibreOffice Writer. Save it and send it back whenever you're ready!"),
    ]))

    parts.append(_section_heading(
        "Website Setup Ideas (Optional)",
        "We can always change these later — just jot down your first thoughts."
    ))
    parts.append(_kv_table([
        ("Family Tree Title", "e.g., \"The Miller & Rossi Family Tree\""),
        ("Family Passphrase Idea", "Easy-to-remember phrase (keeps living exact birthdays encrypted)"),
        ("Main Surnames / Branches", "e.g., 2–5 surnames you want featured on the home page"),
        ("Date / Filled Out By", ""),
    ], label_w=2850, row_height=330))

    parts.append(_section_heading(
        "Section 1: Starting Person & Immediate Family",
        "Start with yourself (or whoever the tree centers around) — we build outward and upward from here."
    ))
    parts.append(_kv_table([
        ("Your Full Legal Name", "First, Middle, Last (and maiden name if applicable)"),
        ("Birth Date & Place", "Month/Day/Year + Hospital / City, State"),
        ("Spouse / Partner Full Name", ""),
        ("Spouse Birth Date & Place", ""),
        ("Wedding Date & Place", "Optional — church, city, state"),
        ("Schools / Parish (Optional)", "Fun heritage detail to include in notes"),
    ], label_w=2850, row_height=330))

    parts.append(_sub_heading("Your Children (if any — leave blank rows empty)"))
    parts.append(_grid_table(
        ["Full Name (incl. Middle)", "Birth Date & Place (Hospital/City)", "Spouse / Partner & Wedding Date", "Children (Names & Birth Years)"],
        [2700, 2700, 2500, 2468],
        num_rows=4,
        row_height=380,
    ))

    # ---- PAGE 2: PARENTS & SIBLINGS ----
    parts.append(_page_break())
    parts.append(_section_heading(
        "Section 2: Your Parents & Siblings",
        "Maiden names, birth cities, and childhood neighborhoods are the fastest clues for finding historical records."
    ))
    parts.append(_kv_table([
        ("Full Name & Nicknames", ""),
        ("Birth Date & Place", ""),
        ("Death Date & Place", "Leave blank if living"),
        ("Occupation / Military Service", "Branch & era if applicable"),
        ("Cemetery & Plot", "Only if deceased"),
        ("Childhood Street / Parish", "e.g., street name, neighborhood, school"),
    ], label_w=2750, row_height=320, title_bar="Your Father"))

    parts.append(_para("", space_before=0, space_after=70, line=120))
    parts.append(_kv_table([
        ("Full Name (incl. Maiden Name)", ""),
        ("Birth Date & Place", ""),
        ("Death Date & Place", "Leave blank if living"),
        ("Parents' Marriage Date & Place", "Your Mom & Dad's wedding date/church/city"),
        ("Occupation / Notes", ""),
        ("Cemetery & Plot", "Only if deceased"),
    ], label_w=2750, row_height=320, title_bar="Your Mother"))

    parts.append(_sub_heading("Your Brothers & Sisters (Include Spouses & Their Kids)"))
    parts.append(_grid_table(
        ["Sibling Full Name & Nickname", "Birth Date & Place\n(Death if applicable)", "Spouse / Partner\n(incl. Maiden Name)", "Their Children & Birth Years /\nNotes"],
        [2600, 2250, 2350, 3168],
        num_rows=8,
        row_height=470,
    ))

    # ---- PAGE 3: PATERNAL GRANDPARENTS ----
    parts.append(_page_break())
    parts.append(_section_heading(
        "Section 3: Your Four Grandparents (Dad's Side)",
        "Street addresses from the 1920s–1950s and workplaces make finding census & draft records 10x easier."
    ))
    parts.append(_grandparent_table("Paternal Grandfather (Your Dad's Father)"))
    parts.append(_para("", space_before=0, space_after=110, line=120))
    parts.append(_grandparent_table("Paternal Grandmother (Your Dad's Mother — Use Maiden Name)"))

    # ---- PAGE 4: MATERNAL GRANDPARENTS ----
    parts.append(_page_break())
    parts.append(_section_heading(
        "Section 3 (continued): Your Four Grandparents (Mom's Side)",
        "Include maiden names, nicknames, and approximate years even if you don't know the exact day."
    ))
    parts.append(_grandparent_table("Maternal Grandfather (Your Mom's Father)"))
    parts.append(_para("", space_before=0, space_after=110, line=120))
    parts.append(_grandparent_table("Maternal Grandmother (Your Mom's Mother — Use Maiden Name)"))

    # ---- PAGE 5: GREAT-GRANDPARENTS ----
    parts.append(_page_break())
    parts.append(_section_heading(
        "Section 4: Great-Grandparents & Immigrant Ancestors",
        "Even a single town name, region (e.g., Sicily, Calabria, Ireland, Poland), or ship story is a huge head start."
    ))
    parts.append(_grid_table(
        ["Side / Slot", "Full Name\n(Maiden if Female)", "Birth / Death\n(Approx. Years OK)", "Town / Region / Country\nof Origin", "Immig. Year / Ship &\nU.S. City / Cemetery"],
        [1568, 2200, 1650, 2350, 2600],
        num_rows=8,
        row_height=760,
        prefill_col0=[
            "Dad's Dad's\nFather",
            "Dad's Dad's\nMother",
            "Dad's Mom's\nFather",
            "Dad's Mom's\nMother",
            "Mom's Dad's\nFather",
            "Mom's Dad's\nMother",
            "Mom's Mom's\nFather",
            "Mom's Mom's\nMother",
        ],
    ))

    parts.append(_para(
        _run("Tip: ", bold=True, size_pt=8.5, color=NAVY)
        + _run("Not sure of the spelling of an old-country town or original surname (e.g., shortened at Ellis Island)? Write it how it sounds — we'll cross-check alternate spellings in naturalization and census records.", italic=True, size_pt=8.5, color=TEXT_MUTED),
        space_before=90, space_after=0, line=220
    ))

    # ---- PAGE 6: AUNTS, UNCLES, COUSINS & EXTRAS ----
    parts.append(_page_break())
    parts.append(_section_heading(
        "Section 5: Aunts, Uncles, Cousins & Extended Family",
        "List any aunts, uncles, or cousins you'd like included (add extra rows in Word or attach notes if you have a big family!)."
    ))
    parts.append(_grid_table(
        ["Side\n(Dad/Mom)", "Full Name\n(incl. Maiden Name)", "Spouse / Partner", "Children\n(Names & Approx. Years)", "Birth/Death Years,\nCemetery or Notes"],
        [1168, 2200, 1950, 2650, 2400],
        num_rows=10,
        row_height=430,
    ))

    parts.append(_section_heading(
        "Section 6: Helpful Extras & Family Mysteries",
        "Check anything you have handy that we could scan, photograph, or search — and tell us what you'd most love to uncover!"
    ))
    checklist = [
        ("Photos / Portraits", "Individual or group photos (label who's who if you can)"),
        ("Funeral / Prayer Cards", "Often have exact birth/death dates and cemetery names"),
        ("Obituaries or Links", "Clippings, Legacy.com links, or funeral home names"),
        ("Old Documents", "Naturalization papers, draft cards, marriage certificates, ship tickets, passports"),
        ("Family Tree PDFs / Notes", "Anything already typed up by a relative (like an old reunion list)"),
        ("Other Relatives to Ask", "Names of family historians who might know older stories or maiden names"),
    ]
    chk_xml = []
    for title, desc in checklist:
        chk_xml.append(_para(
            _run("☐  ", bold=True, size_pt=10.5, color=NAVY)
            + _run(f"{title}: ", bold=True, size_pt=9, color=TEXT_DARK)
            + _run(desc, size_pt=8.8, color=TEXT_MUTED),
            space_before=0, space_after=40, line=220
        ))
    parts.append(
        f'<w:tbl><w:tblPr><w:tblW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:tblBorders>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{BORDER}"/>'
        f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
        f'<w:tblCellMar><w:top w:w="110" w:type="dxa"/><w:bottom w:w="90" w:type="dxa"/>'
        f'<w:left w:w="160" w:type="dxa"/><w:right w:w="140" w:type="dxa"/></w:tblCellMar>'
        f'</w:tblPr><w:tblGrid><w:gridCol w:w="{CONTENT_W}"/></w:tblGrid>'
        f'<w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="{CONTENT_W}" w:type="dxa"/>'
        f'<w:shd w:val="clear" w:color="auto" w:fill="{LABEL_BG}"/></w:tcPr>'
        + "".join(chk_xml)
        + '</w:tc></w:tr></w:tbl>'
    )

    parts.append(_sub_heading("Family Stories, Spelling Changes & Mysteries You'd Love Us to Solve"))
    parts.append(_open_box(
        "Examples: \"Where in Italy/Ireland/Poland did Grandma's family come from?\", \"Was Grandpa in WWII?\", "
        "\"We think our last name used to be spelled differently\", \"Where is Great-Uncle Joe buried?\", "
        "or any favorite stories to include...",
        height=1750,
    ))

    # Footer / sectPr (US Letter, 0.65" L/R, 0.55" T/B)
    sect_pr = (
        '<w:sectPr>'
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="792" w:right="936" w:bottom="792" w:left="936" w:header="360" w:footer="360" w:gutter="0"/>'
        '</w:sectPr>'
    )

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<w:body>{"".join(parts)}{sect_pr}</w:body></w:document>'
    )


CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
</Types>"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOC_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>
</Relationships>"""

STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
        <w:sz w:val="19"/>
        <w:szCs w:val="19"/>
        <w:color w:val="1F2933"/>
      </w:rPr>
    </w:rPrDefault>
    <w:pPrDefault>
      <w:pPr>
        <w:spacing w:after="60" w:line="240" w:lineRule="auto"/>
      </w:pPr>
    </w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
</w:styles>"""

FOOTER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:p>
    <w:pPr>
      <w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="C8D4E0"/></w:pBdr>
      <w:tabs><w:tab w:val="right" w:pos="10368"/></w:tabs>
      <w:spacing w:before="0" w:after="0"/>
    </w:pPr>
    <w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="16"/><w:color w:val="7B8794"/></w:rPr>
      <w:t xml:space="preserve">Family Tree Starter Worksheet  —  Blank spaces &amp; best guesses are welcome!</w:t>
    </w:r>
    <w:r><w:tab/></w:r>
    <w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="16"/><w:color w:val="7B8794"/></w:rPr>
      <w:t xml:space="preserve">Page </w:t>
    </w:r>
    <w:fldSimple w:instr=" PAGE "><w:r><w:rPr><w:sz w:val="16"/><w:color w:val="7B8794"/></w:rPr><w:t>1</w:t></w:r></w:fldSimple>
    <w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="16"/><w:color w:val="7B8794"/></w:rPr>
      <w:t xml:space="preserve"> of </w:t>
    </w:r>
    <w:fldSimple w:instr=" NUMPAGES "><w:r><w:rPr><w:sz w:val="16"/><w:color w:val="7B8794"/></w:rPr><w:t>6</w:t></w:r></w:fldSimple>
  </w:p>
</w:ftr>"""


def main():
    doc_xml = build_document_xml()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("word/_rels/document.xml.rels", DOC_RELS_XML)
        zf.writestr("word/styles.xml", STYLES_XML)
        zf.writestr("word/footer1.xml", FOOTER_XML)
        zf.writestr("word/document.xml", doc_xml)
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
