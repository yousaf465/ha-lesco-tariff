import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from io import BytesIO

PAGE = "https://www.lesco.gov.pk/LoadSheddingShutdownSchedule"
HOSTS = {"lesco.gov.pk", "www.lesco.gov.pk"}
def allowed(url):
    u = urlsplit(url)
    return u.scheme == "https" and u.netloc.lower() in HOSTS

def clean(s):
    return " ".join(s.split())

def key(s):
    return " ".join(re.findall(r"\w+", s.casefold().replace("_"," ")))

class Index(HTMLParser):
    def __init__(self, base=PAGE):
        self.base = base
        super().__init__()
        self.links, self.rows = {}, []
        self.anchor = self.row = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "tr":
            self.row = []
        if tag == "a":
            self.anchor = [d.get("href") or "", d.get("title") or ""]
        if tag == "img" and self.anchor:
            self.anchor.append(d.get("alt") or "")

    def handle_data(self, data):
        if self.anchor:
            self.anchor.append(data)
        if self.row is not None:
            self.row.append(data)

    def handle_endtag(self, tag):
        if tag == "tr" and self.row is not None:
            self.rows.append(clean(" ".join(self.row)))
            self.row = None
        if tag == "a" and self.anchor:
            href, *label = self.anchor
            self.anchor = None
            target = urljoin(self.base, href)
            if not href or not allowed(target) or target.split("#")[0] == self.base:
                return
            topic = " ".join(label + [href]).lower()
            if "loadsheddingshutdownschedule" not in target.lower() and re.search(r"shut.?down|maintenance|losses", topic):
                return
            if re.search(r"load.?manage|load.?shedd|\blms?\b|schedule", topic):
                self.links[target] = clean(" ".join(label))[:120]

def read_source(data, base=PAGE):
    if data.startswith(b"%PDF"):
        from pypdf import PdfReader
        pdf = PdfReader(BytesIO(data))
        return {}, [(i,clean(line)) for i,p in enumerate(pdf.pages,1)
                    for line in p.extract_text(extraction_mode="layout").splitlines()
                    if line.strip()]
    if data.startswith(b"PK"):
        raise ValueError("Spreadsheet unsupported")
    html = Index(base)
    html.feed(data.decode("utf-8","replace"))
    return html.links, [(0,row) for row in html.rows]

CLOCK = r"((?:[01]?\d|2[0-3])):?([0-5]\d)"
SPAN = re.compile(r"(?<!\d)"+CLOCK+r"\s*(?:[-–—]|to)\s*"+CLOCK+r"(?!\d)",re.I)
def match(rows, area, feeder=""):
    terms = [key(v) for v in [area,feeder] if key(v)]
    hits = []
    for src,label,page,line in rows:
        if not terms or not all(" "+t+" " in " "+key(line)+" " for t in terms):
            continue
        periods = [f"{int(a):02}:{b}–{int(c):02}:{d}" for a,b,c,d in SPAN.findall(line)]
        if not periods and not re.search(r"\bNIL\b",line,re.I):
            continue
        hits.append(dict(source=src,document=label,page=page,row=line[:450],
                         schedule=", ".join(periods) or "NIL"))
    return hits
AREAS = """Allama Iqbal Town|Anarkali|Askari|Badami Bagh|Baghbanpura|Bahria Town|Barki|Canal Road|Cantt|Cavalry Ground|Chah Miran|Chung|DHA|Daroghawala|Defence|Faisal Town|Ferozepur Road|Garden Town|Garhi Shahu|Green Town|Gulberg|Gulshan Ravi|Harbanspura|Ichhra|Islampura|Johar Town|Jubilee Town|Kahna|Kot Lakhpat|Lake City|Lal Pul|Liberty|Mansoora|Misri Shah|Model Town|Mughalpura|Mustafa Town|New Garden Town|Nishtar Colony|Paragon City|Raiwind|Ravi Road|Sabzazar|Samanabad|Shadbagh|Shadman|Shah Kamal|Shahdara|Shalimar|Thokar Niaz Baig|Township|Valencia|Wapda Town|Walled City|Walton|Wahdat Road|Youhanabad""".split("|")


def selections(items):
    """Keep custom neighborhoods and distinct feeders without duplicate entities."""
    unique = {}
    for item in items:
        area, _, feeder = item.partition("|")
        area, feeder = clean(area), clean(feeder)
        if ("|" in feeder or len(item) > 120 or not (key(area) or key(feeder))
                or (area and not key(area)) or (feeder and not key(feeder))):
            raise ValueError("Invalid selection")
        unique.setdefault((key(area), key(feeder)), (area, feeder))
    return list(unique.values())
