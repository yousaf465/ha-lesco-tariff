"""Conservative parser for explicitly dated, labelled LESCO HTML tariff tables.

Never infer a tariff from an unlabeled number or a PDF link. The actual official
page could not be inspected during development; unsupported formats fail closed.
"""
from datetime import date, datetime
from html.parser import HTMLParser
import math
import re
import unicodedata
from .const import PROFILES, SCHEDULE_DATE

URL = "https://www.lesco.gov.pk/ElectricityTariffs"
MAX_BYTES = 2_000_000


def norm(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.text = [], []
        self.table = self.row = self.cell = None
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if self.hidden:
            return
        if tag == "table":
            if self.table is not None:
                raise ValueError("Nested tariff tables not supported")
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            if any(k in ("colspan", "rowspan") and v != "1" for k, v in attrs):
                self.row = None  # no guessing multi-column alignment
                return
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.hidden:
            self.hidden -= 1
            return
        if self.hidden:
            return
        if tag in ("td", "th") and self.cell is not None:
            if self.row is not None:
                self.row.append(" ".join(self.cell))
            self.cell = None
        elif tag == "tr":
            if self.table is not None and self.row:
                self.table.append(self.row)
            self.row = self.cell = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = self.row = self.cell = None

    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data)
            if self.cell is not None:
                self.cell.append(data)


def effective_date(text):
    pattern = r"(?:effective\s+(?:from|date)|w\.?\s*e\.?\s*f\.?)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})"
    dates = set()
    for raw in re.findall(pattern, text, re.I):
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%Y", "%d %B %Y", "%d %b %Y"):
            try:
                dates.add(datetime.strptime(raw, fmt).date())
                break
            except ValueError:
                continue
    if len(dates) != 1:
        raise ValueError("No unambiguous explicit tariff effective date")
    return dates.pop()


def rate(raw):
    raw = raw.strip()
    if not re.fullmatch(r"\d{1,3}(?:\.\d{1,4})?", raw):
        raise ValueError("Invalid numeric tariff")
    value = float(raw)
    if not 0 < value <= 200:
        raise ValueError("Tariff outside supported bounds")
    return value


CATEGORY = {"tariff category", "tariff category particulars", "tariff profile", "category", "profile"}
# Explicit variable energy charge in PKR or rupees per kWh only.
def headings(kind):
    names = {"flat": ("applicable variable charges", "variable energy charge", "flat rate"),
             "peak": ("peak", "peak rate", "applicable peak variable charges"),
             "off": ("off peak", "off peak rate", "applicable off peak variable charges")}
    return {f"{label} {unit}" for label in names[kind]
            for unit in ("pkr kwh", "rs kwh", "pkr per kwh", "rs per kwh")}


def parse(html, profile, today):
    doc = Tables()
    doc.feed(html)
    doc.close()
    visible = " ".join(doc.text)
    if not re.search(r"\bLESCO\b|Lahore Electric Supply Company", visible, re.I):
        raise ValueError("Missing LESCO identification")
    effective = effective_date(visible)
    if not date.fromisoformat(SCHEDULE_DATE) <= effective <= today:
        raise ValueError("Tariff effective date is older than bundled data or in future")
    label, _, low = PROFILES[profile]
    allowed = {norm(profile), norm(label)}
    matches = []
    for table in doc.tables:
        for index, row in enumerate(table):
            headers = [norm(cell) for cell in row]
            def col(choices):
                found = [i for i, h in enumerate(headers) if h in choices]
                return found[0] if len(found) == 1 else None
            cat = col(CATEGORY)
            high = col(headings("peak" if low is not None else "flat"))
            off = col(headings("off")) if low is not None else None
            if cat is None or high is None or (low is not None and off is None):
                continue
            for data in table[index+1:]:
                if len(data) == len(headers) and norm(data[cat]) in allowed:
                    matches.append((rate(data[high]), rate(data[off]) if off is not None else None))
    if len(matches) != 1:
        raise ValueError("No unique supported tariff row for selected category")
    high, low = matches[0]
    return {"profile": profile, "high": high, "low": low, "effective_date": effective.isoformat()}


def valid_record(record, profile, today):
    try:
        if record["profile"] != profile or not date.fromisoformat(SCHEDULE_DATE) <= date.fromisoformat(record["effective_date"]) <= today:
            return False
        _, _, low = PROFILES[profile]
        vals = [record["high"]] + ([record["low"]] if low is not None else [])
        return (low is not None or record["low"] is None) and all(type(v) in (int, float) and math.isfinite(v) and 0 < v <= 200 for v in vals)
    except (KeyError, ValueError, TypeError):
        return False
