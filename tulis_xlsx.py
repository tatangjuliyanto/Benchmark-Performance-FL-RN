"""Penulis file .xlsx sederhana tanpa pustaka luar.

Dipakai agar script analisis dapat menghasilkan Excel langsung di komputer mana
pun tanpa perlu memasang openpyxl. Mendukung beberapa sheet, judul kolom tebal
berlatar, lebar kolom, format angka, dan baris catatan.

Pakai:
    from tulis_xlsx import tulis_xlsx, Sheet
    tulis_xlsx("hasil.xlsx", [Sheet("Tabel", judul, baris, lebar, catatan)])
"""
import xml.sax.saxutils as su
import zipfile
from dataclasses import dataclass, field


@dataclass
class Sheet:
    nama: str
    judul: list                      # daftar judul kolom
    baris: list                      # daftar baris; tiap sel str atau angka
    lebar: list = field(default_factory=list)
    catatan: list = field(default_factory=list)
    judul_besar: str = ""            # baris judul di atas tabel


# gaya: 0 normal, 1 judul kolom, 2 angka 4 desimal, 3 notasi ilmiah,
#       4 catatan miring, 5 judul besar, 6 angka 2 desimal
_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2"><numFmt numFmtId="164" formatCode="0.0000"/>
<numFmt numFmtId="165" formatCode="0.0000E+00"/></numFmts>
<fonts count="4">
<font><sz val="10"/><name val="Arial"/></font>
<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/></font>
<font><i/><sz val="9"/><color rgb="FF595959"/><name val="Arial"/></font>
<font><b/><sz val="13"/><name val="Arial"/></font>
</fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF2F5597"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFBFBFBF"/></left><right style="thin"><color rgb="FFBFBFBF"/></right>
<top style="thin"><color rgb="FFBFBFBF"/></top><bottom style="thin"><color rgb="FFBFBFBF"/></bottom><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="7">
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="2" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def _kolom(i):
    s = ""
    while i > 0:
        i, sisa = divmod(i - 1, 26)
        s = chr(65 + sisa) + s
    return s


def _sel(ref, nilai, gaya):
    if nilai is None or nilai == "":
        return ""
    if isinstance(nilai, (int, float)) and not isinstance(nilai, bool):
        return f'<c r="{ref}" s="{gaya}"><v>{nilai!r}</v></c>'
    teks = su.escape(str(nilai))
    return f'<c r="{ref}" s="{gaya}" t="inlineStr"><is><t xml:space="preserve">{teks}</t></is></c>'


def _gaya_angka(v):
    """Notasi ilmiah untuk nilai p yang sangat kecil, selain itu 4 desimal."""
    if isinstance(v, float) and v != 0 and abs(v) < 1e-3:
        return 3
    return 2


def _sheet_xml(sh):
    baris_xml, r = [], 1
    if sh.judul_besar:
        baris_xml.append(f'<row r="{r}">{_sel("A" + str(r), sh.judul_besar, 5)}</row>')
        r += 2
    baris_judul = r
    baris_xml.append("<row r=\"%d\" ht=\"34\" customHeight=\"1\">%s</row>" % (
        r, "".join(_sel(f"{_kolom(c)}{r}", j, 1) for c, j in enumerate(sh.judul, 1))))
    r += 1
    for isi in sh.baris:
        sel = []
        for c, v in enumerate(isi, 1):
            gaya = 0 if isinstance(v, str) else (0 if isinstance(v, int) else _gaya_angka(v))
            sel.append(_sel(f"{_kolom(c)}{r}", v, gaya))
        baris_xml.append(f'<row r="{r}">{"".join(sel)}</row>')
        r += 1
    r += 1
    for c in sh.catatan:
        baris_xml.append(f'<row r="{r}">{_sel("A" + str(r), c, 4)}</row>')
        r += 1

    cols = ""
    if sh.lebar:
        isi = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
                      for i, w in enumerate(sh.lebar, 1))
        cols = f"<cols>{isi}</cols>"
    beku = (f'<sheetView workbookViewId="0"><pane ySplit="{baris_judul}" topLeftCell="A{baris_judul+1}" '
            f'activePane="bottomLeft" state="frozen"/></sheetView>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetViews>{beku}</sheetViews>{cols}<sheetData>{"".join(baris_xml)}</sheetData></worksheet>')


def tulis_xlsx(path, sheets):
    n = len(sheets)
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                    f'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                    for i in range(1, n + 1)) + '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="{su.escape(s.nama)}" sheetId="{i}" r:id="rId{i}"/>'
                    for i, s in enumerate(sheets, 1)) + '</sheets></workbook>')
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                        f'Target="worksheets/sheet{i}.xml"/>' for i in range(1, n + 1))
              + f'<Relationship Id="rId{n+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
                f'Target="styles.xml"/></Relationships>')

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", _STYLES)
        for i, s in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(s))
