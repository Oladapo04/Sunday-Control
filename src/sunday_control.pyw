"""
Sunday Control - scripture on screen, a service timer and a phone remote, for the church media desk.

Double-click this file (or the installed Sunday Control app). It opens the control panel in its own window.
Everything runs on this computer and works without internet; nothing is sent anywhere
(unless you switch on the optional Claude notes in the Sermon tab).

  * Type a scripture ("heb 11:6", "1cor 13:4-7", "ps 23") and press Enter: it appears on the output screen.
  * Open the output screen in a second window, drag it to the projector, double-click it for full screen.
  * A run-sheet with a countdown timer for the service, and a timer screen for the stage monitor.
  * Optional: control it from a phone on the same Wi-Fi.

You load a Bible file once (for example the free KJV from github.com/scrollmapper/bible_databases).
"""
import array
import contextlib
import difflib
import glob
import hashlib
import queue
import shutil
import wave
import csv
import html as htmllib
import zipfile
import posixpath
import xml.etree.ElementTree as ET
from functools import lru_cache
import io
import json
import math
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import unicodedata
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import parse_qs, quote, urlparse

APP_VERSION = "1.7.0"
APP_PUBLISHER = "Oladapo Adeniji"
def _data_root():
    """Where the app keeps its files: %APPDATA% on Windows, Application Support on a Mac, ~/.config on Linux."""
    if os.environ.get("APPDATA"):
        return os.environ["APPDATA"]
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support")
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")


if sys.platform == "darwin":                                       # an app opened from the Dock does not see Homebrew's folders
    os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", "")] + [d for d in ("/opt/homebrew/bin", "/usr/local/bin") if os.path.isdir(d)])
_DATA_ROOT = _data_root()
APP_DIR = os.path.join(_DATA_ROOT, "Sunday Control")
_OLD_DIR = os.path.join(_DATA_ROOT, "CHOP Generator", "Sunday Control")      # where earlier versions kept their files
if not os.path.isdir(APP_DIR) and os.path.isdir(_OLD_DIR) and not os.environ.get("SUNDAY_NO_MIGRATE"):
    with contextlib.suppress(Exception):
        shutil.copytree(_OLD_DIR, APP_DIR, ignore=shutil.ignore_patterns("webview", "running.json"))
os.makedirs(APP_DIR, exist_ok=True)
BIBLE_PATH = os.path.join(APP_DIR, "bible.json")
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
RUNSHEET_PATH = os.path.join(APP_DIR, "runsheet.json")
QUEUE_PATH = os.path.join(APP_DIR, "queue.json")
PP_PATH = os.path.join(APP_DIR, "propresenter.json")
BIBLES_DIR = os.path.join(APP_DIR, "bibles")
TOKEN = secrets.token_urlsafe(16)
REMOTE_TOKEN = secrets.token_urlsafe(12)

# =============================================================================
#  1. BOOKS AND REFERENCES
# =============================================================================
CANON = ["Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua", "Judges", "Ruth", "1 Samuel",
         "2 Samuel", "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Esther", "Job",
         "Psalm", "Proverbs", "Ecclesiastes", "Song of Solomon", "Isaiah", "Jeremiah", "Lamentations", "Ezekiel",
         "Daniel", "Hosea", "Joel", "Amos", "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah",
         "Haggai", "Zechariah", "Malachi", "Matthew", "Mark", "Luke", "John", "Acts", "Romans", "1 Corinthians",
         "2 Corinthians", "Galatians", "Ephesians", "Philippians", "Colossians", "1 Thessalonians",
         "2 Thessalonians", "1 Timothy", "2 Timothy", "Titus", "Philemon", "Hebrews", "James", "1 Peter",
         "2 Peter", "1 John", "2 John", "3 John", "Jude", "Revelation"]
ONE_CHAPTER = {"Obadiah", "Philemon", "2 John", "3 John", "Jude"}

# (name, number rule: 0 never, 1 optional (John), 2 required, short forms)
_BOOKS = [
    ("Genesis", 0, "gen ge gn genesis"), ("Exodus", 0, "exo ex exod exodus"),
    ("Leviticus", 0, "lev le lv leviticus"), ("Numbers", 0, "num nu nm numb numbers"),
    ("Deuteronomy", 0, "deut de dt deu deuteronomy"), ("Joshua", 0, "josh jos jsh joshua"),
    ("Judges", 0, "judg jdg jg jdgs judges"), ("Ruth", 0, "ruth rth ru"),
    ("Samuel", 2, "sam sa sm samuel"), ("Kings", 2, "kgs kg ki kin king kings"),
    ("Chronicles", 2, "chr ch chron chronicles"), ("Ezra", 0, "ezra ezr"),
    ("Nehemiah", 0, "neh ne nehemiah"), ("Esther", 0, "est esth esther"), ("Job", 0, "job jb"),
    ("Psalm", 0, "ps psa psalm psalms psm pslm pss"), ("Proverbs", 0, "pro prov pr prv proverbs"),
    ("Ecclesiastes", 0, "ecc eccl eccles ecclesiastes"),
    ("Song of Solomon", 0, "song sos sng songofsolomon songofsongs canticles"),
    ("Isaiah", 0, "isa is isaiah"), ("Jeremiah", 0, "jer je jeremiah"),
    ("Lamentations", 0, "lam lamentations"), ("Ezekiel", 0, "eze ezek ezk ezekiel"),
    ("Daniel", 0, "dan da dn daniel"), ("Hosea", 0, "hos ho hosea"), ("Joel", 0, "joel joe jl"),
    ("Amos", 0, "amos am amo"), ("Obadiah", 0, "obad oba ob obadiah"), ("Jonah", 0, "jonah jnh"),
    ("Micah", 0, "mic mi micah"), ("Nahum", 0, "nah na nahum"), ("Habakkuk", 0, "hab habakkuk hb"),
    ("Zephaniah", 0, "zeph zep zp zephaniah"), ("Haggai", 0, "hag hg haggai"),
    ("Zechariah", 0, "zech zec zc zechariah"), ("Malachi", 0, "mal ml malachi"),
    ("Matthew", 0, "matt mat mt matthew"), ("Mark", 0, "mark mak mrk mk mr"),
    ("Luke", 0, "luke luk lk lu"), ("John", 1, "jhn jn john joh"), ("Acts", 0, "act acts ac"),
    ("Romans", 0, "rom ro rm romans"), ("Corinthians", 2, "cor co corinthians"),
    ("Galatians", 0, "gal ga galatians"), ("Ephesians", 0, "eph ephes ephesians"),
    ("Philippians", 0, "phil php pp philippians"), ("Colossians", 0, "col colossians"),
    ("Thessalonians", 2, "thes thess th thessalonians"), ("Timothy", 2, "tim ti timothy"),
    ("Titus", 0, "tit titus"), ("Philemon", 0, "philem phm philemon"), ("Hebrews", 0, "heb hebrews"),
    ("James", 0, "jam jas jms james"), ("Peter", 2, "pet pe pt peter"), ("Jude", 0, "jude"),
    ("Revelation", 0, "rev re rv revelation revelations revelationofjohn revelationofstjohn"),
]
ALIASES = {k: (name, rule) for name, rule, keys in _BOOKS for k in keys.split()}
_NUMWORDS = {"1": "1", "2": "2", "3": "3", "i": "1", "ii": "2", "iii": "3", "1st": "1", "2nd": "2", "3rd": "3",
             "first": "1", "second": "2", "third": "3"}


def _canon(base, num, rule):
    if rule == 0:
        return None if num else base
    if rule == 1:
        return f"{num} {base}" if num else base
    return f"{num} {base}" if num else None


_FOLD_X = str.maketrans({"\u0253": "b", "\u0257": "d", "\u0199": "k", "\u01b4": "y", "\u025b": "e", "\u0254": "o", "\u014b": "n",
                         "\u02bc": "'", "\u2019": "'", "\u0259": "e", "\u00f8": "o", "\u00df": "ss", "\u00e6": "ae", "\u0153": "oe"})


def _fold(t):
    """Lower case and without accents or dots under letters, so 'J\u1eb9n\u1eb9sisi', 'Gen\u00e8se' and '\u01b4' match plain typing."""
    t = unicodedata.normalize("NFD", str(t).lower().translate(_FOLD_X))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# book names in Spanish, French, Swahili and Haitian Creole (written without accents); other languages come from the Bible file itself
_BOOKS_X = [
    ("Exodus", 0, "exodo exode egzod kutoka"), ("Genesis", 0, "genese mwanzo jenez"), ("Leviticus", 0, "levitico levitique levitik walawi"),
    ("Numbers", 0, "numeros nombres hesabu nonb"), ("Deuteronomy", 0, "deuteronomio deuteronome kumbukumbu detewonom"),
    ("Joshua", 0, "josue yoshua jozye"), ("Judges", 0, "jueces juges waamuzi jij"), ("Ruth", 0, "rut ruthu"),
    ("Samuel", 2, "samuel samweli samyel"), ("Kings", 2, "reyes rois wafalme"), ("Chronicles", 2, "cronicas chroniques nyakati kwonik"),
    ("Ezra", 0, "esdras"), ("Nehemiah", 0, "nehemias nehemie nehemia neyemi"), ("Esther", 0, "ester esta"), ("Job", 0, "ayubu"),
    ("Psalm", 0, "salmos salmo psaumes psaume zaburi"), ("Proverbs", 0, "proverbios proverbes methali pwoveb"),
    ("Ecclesiastes", 0, "eclesiastes ecclesiaste mhubiri eklezyast"), ("Song of Solomon", 0, "cantares cantique wimbo kantik"),
    ("Isaiah", 0, "isaias esaie isaie isaya ezayi"), ("Jeremiah", 0, "jeremias jeremie yeremia jeremi"),
    ("Lamentations", 0, "lamentaciones maombolezo lamantasyon"), ("Ezekiel", 0, "ezequiel ezechiel ezekieli ezekyel"),
    ("Daniel", 0, "danieli danyel"), ("Hosea", 0, "oseas osee oze"), ("Joel", 0, "yoeli jowel"), ("Amos", 0, "amosi"),
    ("Obadiah", 0, "abdias obadia abdyas"), ("Jonah", 0, "jonas yona"), ("Micah", 0, "miqueas michee mika miche"),
    ("Nahum", 0, "nahumu nawoum"), ("Habakkuk", 0, "habacuc habakuki abakik"), ("Zephaniah", 0, "sofonias sophonie sefania sofoni"),
    ("Haggai", 0, "hageo aggee hagai ajye"), ("Zechariah", 0, "zacarias zacharie zekaria zakari"), ("Malachi", 0, "malaquias malachie malaki"),
    ("Matthew", 0, "mateo matthieu mathayo matye"), ("Mark", 0, "marcos marc marko"), ("Luke", 0, "lucas luc luka"),
    ("John", 1, "juan jean yohana yohane"), ("Acts", 0, "hechos actes matendo travay"), ("Romans", 0, "romanos romains warumi"),
    ("Corinthians", 2, "corintios corinthiens wakorintho korentyen"), ("Galatians", 0, "galatas galates wagalatia galat"),
    ("Ephesians", 0, "efesios ephesiens waefeso efezyen"), ("Philippians", 0, "filipenses philippiens wafilipi filipyen"),
    ("Colossians", 0, "colosenses colossiens wakolosai kolosyen"), ("Thessalonians", 2, "tesalonicenses thessaloniciens wathesalonike tesalonisyen"),
    ("Timothy", 2, "timoteo timothee timotheo timote"), ("Titus", 0, "tito tite"), ("Philemon", 0, "filemon filemoni"),
    ("Hebrews", 0, "hebreos hebreux waebrania ebre"), ("James", 0, "santiago jacques yakobo"), ("Peter", 2, "pedro pierre petro pye"),
    ("Jude", 0, "judas yuda"), ("Revelation", 0, "apocalipsis apocalypse ufunuo revelasyon"),
]
for _n, _r, _k in _BOOKS_X:
    for _x in _k.split():
        ALIASES.setdefault(_x, (_n, _r))
LOCAL_BOOKS = {}                        # a loaded Bible's own book names (folded, no spaces) -> canonical name


@lru_cache(maxsize=4096)
def resolve_book(raw):
    """'1cor', 'I Cor.', 'Psalms', 'Song of Songs', 'First Epistle of John' -> canonical name, or None."""
    s = re.sub(r"[^a-z0-9 ]", " ", _fold(raw or ""))
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return None
    num = None
    if s.replace(" ", "") in LOCAL_BOOKS:
        return LOCAL_BOOKS[s.replace(" ", "")]
    m = re.match(r"^(1st|2nd|3rd|first|second|third|iii|ii|i|[1-3])\s*(.*)$", s)
    if m and m.group(2) and (m.group(1) in _NUMWORDS):
        if not (m.group(1) in ("i", "ii", "iii") and not re.match(r"^i{1,3}\s", s)):
            num, s = _NUMWORDS[m.group(1)], m.group(2)
    key = s.replace(" ", "")
    if key in ALIASES:
        return _canon(*ALIASES[key][:1], num, ALIASES[key][1])
    # "the gospel according to st john", "epistle of paul to the romans" ...
    for base, rule, keys in sorted(_BOOKS, key=lambda b: -len(b[0])):
        bk = base.lower().replace(" ", "")
        if len(bk) >= 4 and bk in key:
            return _canon(base, num, rule)
    cands = {ALIASES[k] for k in ALIASES if len(key) >= 3 and k.startswith(key)}
    if len(cands) == 1:
        base, rule = next(iter(cands))
        return _canon(base, num, rule)
    return None


def _ref_label(book, ranges):
    if book in ONE_CHAPTER and all(r[0] == r[2] == 1 and r[1] is not None for r in ranges):
        vs = [f"{a}" if a == b else f"{a}\u2013{b}" for _, a, _, b in ranges]
        return f"{book} {', '.join(vs)}"
    parts, last_ch = [], None
    for c1, v1, c2, v2 in ranges:
        if v1 is None:
            s = f"{c1}" if c1 == c2 else f"{c1}\u2013{c2}"
            parts.append(s)
            last_ch = None
        elif c1 == c2:
            vs = f"{v1}" if v1 == v2 else f"{v1}\u2013{v2}"
            parts.append(vs if last_ch == c1 else f"{c1}:{vs}")
            last_ch = c1
        else:
            parts.append(f"{c1}:{v1}\u2013{c2}:{v2}")
            last_ch = c2
    name = "Psalm" if book == "Psalm" and len(ranges) == 1 and ranges[0][0] == ranges[0][2] else book
    return f"{name} {', '.join(parts)}"


def parse_rest(rest, one_chapter):
    """'3:16-18,20' / '3' / '3-4' / '3 16' / '1:1-2:3' -> [(c1, v1, c2, v2)]  (v None = whole chapter)."""
    s = (rest or "").strip().replace("\u2013", "-").replace("\u2014", "-")
    s = re.sub(r"\s*([:\-,;])\s*", r"\1", s)
    s = re.sub(r"(?<=\d)\.(?=\d)", ":", s)
    s = re.sub(r"^(\d+)\s+(\d)", r"\1:\2", s)
    if one_chapter and ":" not in s:
        s = "1:" + s
    ranges, cur = [], None
    for part in [p for p in s.split(",") if p]:
        m = re.fullmatch(r"(\d+):(\d+)(?:-(?:(\d+):)?(\d+))?", part)
        if m:
            c1, v1 = int(m.group(1)), int(m.group(2))
            if m.group(4):
                c2 = int(m.group(3)) if m.group(3) else c1
                v2 = int(m.group(4))
            else:
                c2, v2 = c1, v1
            ranges.append((c1, v1, c2, v2))
            cur = c2
            continue
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if cur is not None:
                ranges.append((cur, a, cur, b))
            else:
                ranges.append((a, None, b, None))
            continue
        m = re.fullmatch(r"(\d+)", part)
        if m:
            n = int(m.group(1))
            if cur is not None:
                ranges.append((cur, n, cur, n))
            else:
                ranges.append((n, None, n, None))
            continue
        raise ValueError(f"I could not understand '{rest}'.")
    if not ranges:
        raise ValueError("Please add a chapter, for example 'John 3' or 'John 3:16'.")
    return ranges


def parse_query(q):
    """'Heb 11:6; Rom 8:28' -> [(canonical book, ranges, label)]. Raises ValueError with a plain message."""
    out = []
    for seg in [_fold(x) for x in re.split(r"[;\n]", q or "") if x.strip()]:
        m = re.match(r"^\s*((?:[1-3]|i{1,3}|first|second|third|1st|2nd|3rd)?\s*\.?\s*(?:[^\W\d_]|[ .'\u2019\-])*?)\s*(\d[\d:.\-\u2013\u2014,\s]*)?$", seg, re.I)
        if not m:
            raise ValueError(f"I could not understand '{seg.strip()}'.")
        book = resolve_book(m.group(1))
        if not book:
            raise ValueError(f"'{m.group(1).strip()}' is not a Bible book I know.")
        rest = (m.group(2) or "").strip()
        if not rest:
            raise ValueError(f"Add a chapter and verse after {book}, for example '{book} 3:16'.")
        ranges = parse_rest(rest, book in ONE_CHAPTER)
        out.append((book, ranges, _ref_label(book, ranges)))
    if not out:
        raise ValueError("Type a scripture, for example 'John 3:16'.")
    return out


# =============================================================================
#  1b. FINDING SCRIPTURES IN NOTES (pasted text or a Word file)
# =============================================================================
REF_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<book>(?:(?:First|Second|Third|1st|2nd|3rd)\s+|(?:[1-3]|I{1,3})\s?)[A-Za-z]{2,13}|[A-Za-z]{2,13})[.,]?\s*"
    r"(?P<c>\d{1,3})(?!\d)(?:\s*[:.]\s*(?P<v>\d{1,3})(?!\d))?")
RANGE_RE = re.compile(r"\s*[-\u2013\u2014]\s*(?:(\d{1,3})\s*:\s*)?(\d{1,3})(?!\d)")
CONT_RE = re.compile(r"\s*[,/;]\s*(\d{1,3})(?:\s*:\s*(\d{1,3}))?(?:\s*[-\u2013\u2014]\s*(?:(\d{1,3})\s*:\s*)?(\d{1,3}))?(?!\d)")
DAY_HEAD_RE = re.compile(r"^\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+(?:[A-Z][a-z]{2,8}\.?\s+\d{1,2}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]{2,8})")
DAY_ANY_RE = re.compile(r"(?<![A-Za-z])(?P<d>Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s+(?:[A-Z][a-z]{2,8}\.?\s+\d{1,2}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]{2,8})")


def day_key(line):
    """'COVENANT HOUR OF PRAYER - Monday, 16th November 2026' -> 'mon'; None when the line is not a day heading."""
    if len(line) > 140 or len(re.findall(r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day", line)) > 1:
        return None
    m = DAY_ANY_RE.search(line)
    return m.group("d").lower() if m else None


def extract_refs(text):
    """Every scripture reference in a piece of text -> list of reference strings ('Hebrews 11:6', 'Isaiah 38:1-5, 19-20')."""
    text = re.sub(r"[ \t\u00a0]+", " ", text or "")
    out, pos = [], 0
    while True:
        m = REF_RE.search(text, pos)
        if not m:
            break
        pos = m.end()
        book = resolve_book(m.group("book"))
        if not book:
            pos = m.end("book")
            continue
        c, v = m.group("c"), m.group("v")
        if book in ONE_CHAPTER and not v:                       # "Jude 3" is verse 3
            c, v = "1", c
        spec = f"{c}:{v}" if v else c
        end = m.end()
        r = RANGE_RE.match(text, end)
        if r:
            spec += "-" + (f"{r.group(1)}:" if r.group(1) else "") + r.group(2)
            end = r.end()
        if v:
            while True:
                k = CONT_RE.match(text, end)
                if not k:
                    break
                bare = not k.group(2) and not k.group(4)
                if bare and int(k.group(1)) < 5 and re.match(r"\s+[a-z]", text[k.end():k.end() + 12]):
                    break                                          # "John 3:16, 2 people ..." is not a verse
                nb = re.match(r"\s*([A-Za-z]{2,13})[.,]?\s*\d", text[k.end():k.end() + 24])
                if bare and k.group(1) in ("1", "2", "3") and nb and resolve_book(k.group(1) + " " + nb.group(1)):
                    break                                          # "; 1 Tim. 1:18": the 1 belongs to the next book
                piece = k.group(1) + (f":{k.group(2)}" if k.group(2) else "")
                if k.group(4):
                    piece += "-" + (f"{k.group(3)}:" if k.group(3) else "") + k.group(4)
                spec += "," + piece
                end = k.end()
        pos = max(pos, end)
        try:
            label = parse_query(f"{book} {spec}")[0][2]
        except ValueError:
            continue
        if label not in out:
            out.append(label)
    return out


def describe_refs(refs):
    res = []
    for label in refs:
        item = {"q": label, "label": label, "found": True, "count": 0}
        if BIBLE.loaded:
            try:
                book, ranges, _ = parse_query(label)[0]
                item["count"] = len(BIBLE.verses(book, ranges))
            except ValueError:
                item["found"] = False
        res.append(item)
    return res


def _plain(x):
    x = re.sub(r"<w:tab/>|<w:br[^>]*/>", " ", x)
    x = htmllib.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", " ", x)))
    return re.sub(r"\s+", " ", x).strip()


def _paras(chunk):
    out = []
    for piece in chunk.split("</w:p>"):
        t = _plain(piece)
        if t:
            out.append(("p", t))
    return out


def docx_blocks(data):
    """A Word file as an ordered list: ('p', text) for paragraphs and ('row', [cells]) for table rows."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf8", "replace")
    blocks, pos = [], 0
    for m in re.finditer(r"<w:tbl>.*?</w:tbl>", xml, re.S):
        blocks += _paras(xml[pos:m.start()])
        for tr in re.findall(r"<w:tr[ >].*?</w:tr>", m.group(0), re.S):
            blocks.append(("row", [_plain(tc) for tc in re.findall(r"<w:tc>.*?</w:tc>", tr, re.S)]))
        pos = m.end()
    return blocks + _paras(xml[pos:])


def blocks_text(blocks):
    return "\n".join(b[1] if b[0] == "p" else " | ".join(c for c in b[1] if c) for b in blocks)


def docx_text(data):
    """Plain text of a Word (.docx) file, using only the standard library (a table row is one line)."""
    return blocks_text(docx_blocks(data))


def split_sections(text):
    """Split a document into the part before the first day heading and one section per day heading."""
    lines = text.splitlines()
    sections, cur, title = [], [], "Introduction"
    for line in lines:
        if DAY_HEAD_RE.match(line) and len(line) < 260:
            sections.append((title, "\n".join(cur)))
            title, cur = re.sub(r"\s+", " ", line.strip())[:70], []
        else:
            cur.append(line)
    sections.append((title, "\n".join(cur)))
    return sections


def api_extract(req):
    refs = describe_refs(extract_refs(req.get("text", "")))
    return {"ok": True, "refs": refs}


def api_extract_upload(name, data):
    if name.lower().endswith(".docx"):
        text = docx_text(data)
    else:
        text = data.decode("utf-8-sig", errors="replace")
    secs = [{"title": t, "refs": describe_refs(extract_refs(body))} for t, body in split_sections(text)]
    day_titles = [x for x in secs if DAY_HEAD_RE.match(x["title"])]
    if len(day_titles) < 2:                                   # not a week-by-day document: treat it as one piece
        secs = [{"title": "Whole document", "refs": describe_refs(extract_refs(text))}]
    return {"ok": True, "sections": secs}


# =============================================================================
#  1c. PLANNING A SERVICE FROM THE WEEKLY FILES
# =============================================================================
PLAN = {"files": {}}
WD_NAMES = {"mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday", "sat": "Saturday", "sun": "Sunday"}
_TIME_CELL = re.compile(r"^\s*\d{1,2}[:.]\d{2}\s*(?:[ap]m?)?\s*[-–—]+\s*\d{1,2}[:.]\d{2}\s*(?:[ap]m?)?\s*$", re.I)


def _nice(t):
    t = re.sub(r"\s+", " ", t).strip()
    return " ".join(w if len(w) <= 3 and w.isupper() else w[:1].upper() + w[1:].lower() for w in t.split(" ")) if t.isupper() else t


def row_to_item(cells):
    """['3', 'INTERCESSION 1', '6:09-6:14', '05Mins', ''] -> {'title': 'Intercession 1', 'min': 5, 'start': '06:09'}"""
    cells = [c.strip() for c in cells]
    tcell = next((c for c in cells if _TIME_CELL.match(c)), None)
    if not tcell:
        return None
    a, b = (_hhmm(x) for x in re.split(r"[-–—]+", tcell))
    if a is None or b is None:
        return None
    rest = [c for c in cells if c and c != tcell and re.search(r"[A-Za-z]{2,}", c) and not re.match(r"^\d+\s*min", c, re.I)]
    if not rest:
        return None
    title = _nice(rest[0])
    return {"title": title, "min": (b - a) % 1440 or 1, "start": f"{a // 60:02d}:{a % 60:02d}",
            "who": ", ".join(_nice(x) for x in rest[1:])}


def plan_sections(blocks):
    """Blocks of a file grouped by the day heading they sit under: ({'intro': [...], 'mon': [...]}, {'mon': 'Monday, 16th ...'})."""
    secs, titles, cur = {"intro": []}, {}, "intro"
    for blk in blocks:
        line = blk[1] if blk[0] == "p" else " ".join(c for c in blk[1] if c)
        k = day_key(line)
        if k:
            cur = k
            secs.setdefault(k, [])
            titles.setdefault(k, re.sub(r"^.*?(?=(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s)", "", line).strip(" |-")[:70])
        secs[cur].append(blk)
    return secs, titles


def _words(t):
    return {w for w in re.findall(r"[a-z]{4,}", t.lower())}


def plan_suggestions(items):
    """If ProPresenter is connected: looks, macros and timers whose names match an item's title."""
    if not (PP["enabled"] and PP["connected"]):
        return {}
    pools = []
    for kind, path, typ, label in (("look", "/v1/looks", "pp_look", "Switch to look"), ("macro", "/v1/macros", "pp_macro", "Run macro"),
                                   ("timer", "/v1/timers", "pp_timer", "Start timer")):
        try:
            pools += [(typ, label, x) for x in walk_py(pp_call("GET", path, log=False))]
        except ValueError:
            pass
    out = {}
    for i, it in enumerate(items):
        tw, tl = _words(it["title"]), it["title"].lower()
        for typ, label, x in pools:
            nw = _words(x["name"])
            if nw and (nw <= tw or x["name"].lower() == tl or (tw & nw and len(tw & nw) >= max(1, len(nw) // 2))):
                act = {"type": typ, "id": x["uuid"], "name": x["name"]}
                if typ == "pp_timer":
                    act["op"] = "start"
                out.setdefault(str(i), []).append({"action": act, "label": f"{label} '{x['name']}'", "default": x["name"].lower() == tl})
    return out


def api_plan_upload(name, data):
    if name.lower().endswith(".docx"):
        blocks = docx_blocks(data)
    else:
        blocks = [("p", ln.strip()) for ln in data.decode("utf-8-sig", errors="replace").splitlines() if ln.strip()]
    if not blocks:
        raise ValueError("I could not read any text in that file.")
    PLAN["files"][name] = blocks
    return {"ok": True, "name": name, "files": list(PLAN["files"])}


def api_plan_clear(req):
    if req.get("name"):
        PLAN["files"].pop(req["name"], None)
    else:
        PLAN["files"].clear()
    return {"ok": True, "files": list(PLAN["files"])}


def api_plan_preview(req):
    if not PLAN["files"]:
        raise ValueError("Add at least one file first.")
    parsed = {n: plan_sections(b) for n, b in PLAN["files"].items()}
    labels = {}
    for secs, titles in parsed.values():
        for k, t in titles.items():
            labels.setdefault(k, t)
    order = [k for k in WD_NAMES if k in labels]
    day = req.get("day") if req.get("day") in labels else None
    if not order:
        day = None
    elif not day:
        today = time.strftime("%a").lower()[:3]
        day = today if today in labels else order[0]
    notes, items, groups, src = [], [], [], ""
    for name, (secs, titles) in parsed.items():
        blocks = secs.get(day, []) if day else [b for k, v in secs.items() for b in v]
        rows = [row_to_item(b[1]) for b in blocks if b[0] == "row"]
        rows = [r for r in rows if r]
        if len(rows) >= 3 and len(rows) > len(items):
            items, src = rows, name
        refs = describe_refs(extract_refs(blocks_text(blocks)))
        if refs:
            groups.append({"file": name, "part": WD_NAMES.get(day, "whole file"), "refs": refs})
        if day and req.get("intro", True) and secs.get("intro"):
            irefs = describe_refs(extract_refs(blocks_text(secs["intro"])))
            if irefs:
                groups.append({"file": name, "part": "Introduction", "refs": irefs})
    if not items:                                                     # no table: try lines like "6:00am - 6:03am Opening prayer"
        for name, (secs, titles) in parsed.items():
            blocks = secs.get(day, []) if day else []
            lines = import_runsheet(blocks_text([b for b in blocks if b[0] == "p"]))
            lines = [x for x in lines if x.get("start")]
            if len(lines) >= 2:
                items, src = lines, name
                break
    if items:
        end = _hhmm(items[-1]["start"]) + int(items[-1]["min"])
        notes.append(f"Service order read from '{src}': {len(items)} items, {items[0]['start']} to {end // 60 % 24:02d}:{end % 60:02d}.")
    else:
        notes.append("I could not find a programme with times in these files. You can still set up the scriptures.")
    return {"ok": True, "days": [{"key": k, "label": labels[k]} for k in order], "day": day, "files": list(PLAN["files"]),
            "items": items, "groups": groups, "suggest": plan_suggestions(items), "notes": notes}


def api_plan_apply(req):
    items = req.get("items") or []
    refs = req.get("refs") or []
    done = {"items": 0, "queued": 0, "skipped": []}
    if req.get("replace_runsheet") and items:
        api_runsheet({"items": [{"title": i["title"], "min": i["min"], "start": i.get("start"),
                                 "actions": i.get("actions") or []} for i in items]})
        done["items"] = len(items)
    if refs:
        need_bible()
        if req.get("replace_queue"):
            QUEUE.clear()
        seen = set()
        for r in refs:
            if r in seen:
                continue
            seen.add(r)
            try:
                for b, rg, lab, vid in parse_versioned(r):
                    vs = get_bible(vid or ACTIVE["id"]).verses(b, rg)
                    QUEUE.append(_queue_entry(lab, len(vs), vid))
                done["queued"] += 1
            except ValueError:
                done["skipped"].append(r)
        save_queue()
    bump()
    return {"ok": True, **done}


# =============================================================================
#  1d. THE BOARD - big buttons for announcements, media, looks, macros, timers
# =============================================================================
BOARD_TYPES = {"scripture", "clear_scripture", "pp_present", "pp_look", "pp_macro", "pp_media", "pp_timer", "pp_stage_msg",
               "pp_stage_clear", "pp_capture", "pp_stage_layout", "pp_clear", "pp_announce", "app_media"}
BOARD_BASICS = [
    {"label": "Announcements: next", "action": {"type": "pp_announce", "op": "next"}},
    {"label": "Announcements: back", "action": {"type": "pp_announce", "op": "prev"}},
    {"label": "Clear announcements", "action": {"type": "pp_clear", "layer": "announcements"}},
    {"label": "Clear media", "action": {"type": "pp_clear", "layer": "media"}},
    {"label": "Clear slide", "action": {"type": "pp_clear", "layer": "slide"}},
    {"label": "Clear scripture screen", "action": {"type": "clear_scripture"}},
    {"label": "Clear everything", "action": {"type": "pp_clear", "layer": "all"}},
]


def api_board(req):
    op = req.get("op", "get")
    tiles = SETTINGS.setdefault("board", [])
    if op == "get":
        return {"ok": True, "tiles": tiles}
    if op == "save":
        clean = []
        for t in (req.get("tiles") or [])[:80]:
            a = t.get("action") or {}
            if a.get("type") not in BOARD_TYPES:
                continue
            clean.append({"label": str(t.get("label") or describe_action(a))[:40], "action": a})
        SETTINGS["board"] = clean
        _write(SETTINGS_PATH, SETTINGS)
        bump()
        return {"ok": True, "tiles": clean}
    if op == "basics":
        have = {json.dumps(t["action"], sort_keys=True) for t in tiles}
        for b in BOARD_BASICS:
            if json.dumps(b["action"], sort_keys=True) not in have:
                tiles.append(json.loads(json.dumps(b)))
        _write(SETTINGS_PATH, SETTINGS)
        bump()
        return {"ok": True, "tiles": tiles}
    if op == "fire":
        i = int(req.get("i", -1))
        if not 0 <= i < len(tiles):
            raise ValueError("That button is not on the board any more.")
        t = tiles[i]
        try:
            run_action(t["action"])
        except ValueError as e:
            ev(t["label"], describe_action(t["action"]), False, str(e))
            raise
        ev(t["label"], describe_action(t["action"]))
        return {"ok": True}
    raise ValueError("Unknown board action.")


# =============================================================================
#  1e. OUR OWN MEDIA (pictures and videos) AND SCREEN THEMES
# =============================================================================
MEDIA_DIR = os.path.join(APP_DIR, "media")
MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
               ".bmp": "image/bmp", ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".ogv": "video/ogg"}
MAX_MEDIA = 600 * 1024 * 1024

# ---- converting videos so the built-in browser engine can play them -------------------------------------------------
# The window's engine (Qt WebEngine) plays WebM (VP8/VP9) but not H.264 (the usual .mp4). So videos are converted to WebM.
_FF = {"t": 0.0, "p": ""}


def _bundled_ffmpeg():
    names = ("ffmpeg.exe", "ffmpeg")
    roots = [getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(sys.argv[0] or ".")), os.path.dirname(os.path.abspath(__file__))]
    for r in roots:
        for sub in ("ffmpeg", ""):
            for n in names:
                p = os.path.join(r, sub, n) if r else ""
                if p and os.path.isfile(p):
                    return p
    return ""


def ffmpeg_path():
    """The ffmpeg that comes with the app, else the one chosen in the Sermon setup, else one on the PATH."""
    if time.time() - _FF["t"] < 5:
        return _FF["p"]
    p = _bundled_ffmpeg()
    if not p:
        try:
            cand = SC.get("ffmpeg") or ""
        except NameError:
            cand = ""
        p = cand if cand and os.path.isfile(cand) else (shutil.which("ffmpeg") or "")
    _FF.update(t=time.time(), p=p)
    return p


CONVQ = queue.Queue()
_CONV_T = [None]


def _conv_flags():
    return {"creationflags": 0x08000000} if os.name == "nt" else {}


def _duration_of(path):
    try:
        r = subprocess.run([ffmpeg_path(), "-hide_banner", "-i", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, **_conv_flags())
        mm = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr.decode("utf8", "replace"))
        if mm:
            return int(mm.group(1)) * 3600 + int(mm.group(2)) * 60 + float(mm.group(3))
    except Exception:                                                      # noqa: BLE001
        pass
    return 0.0


def _convert_one(mid):
    m, p = _media_path(mid)
    if not m or not os.path.isfile(p):
        return
    ff = ffmpeg_path()
    out = os.path.join(MEDIA_DIR, mid + ".conv.webm")
    m.update(conv="running", pct=0)
    bump()
    dur = _duration_of(p)
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", p, "-map", "0:v:0", "-map", "0:a:0?",
           "-vf", "scale='min(1920,iw)':-2", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-deadline", "realtime",
           "-cpu-used", "6", "-row-mt", "1", "-pix_fmt", "yuv420p", "-c:a", "libopus", "-b:a", "96k",
           "-progress", "pipe:1", "-nostats", out]
    tail, last = [], 0.0
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", **_conv_flags())
    for line in proc.stdout:
        line = line.strip()
        if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
            try:
                secs = int(line.split("=", 1)[1]) / 1e6
            except ValueError:
                continue
            if dur and time.time() - last > 1:
                last = time.time()
                m["pct"] = max(0, min(99, int(secs * 100 / dur)))
                bump()
        elif "=" not in line and line:
            tail.append(line)
    rc = proc.wait()
    if rc != 0 or not os.path.isfile(out) or os.path.getsize(out) == 0:
        with contextlib.suppress(OSError):
            os.remove(out)
        why = " ".join(tail[-2:])
        if "Invalid data" in why or "Error opening input" in why or not why:
            why = "That file does not look like a video this app can read. It may be damaged."
        else:
            why = why.replace(MEDIA_DIR, "").strip()
        m.update(conv="failed", err=why[:200])
        m.pop("pct", None)
        bump()
        return
    with LOCK:
        newp = os.path.join(MEDIA_DIR, mid + ".webm")
        os.replace(out, newp)
        if os.path.abspath(p) != os.path.abspath(newp):
            with contextlib.suppress(OSError):
                os.remove(p)
        m["ext"], m["size"] = ".webm", os.path.getsize(newp)
        for k in ("conv", "pct", "err"):
            m.pop(k, None)
        _write(SETTINGS_PATH, SETTINGS)
        bump()


def _conv_worker():
    while True:
        mid = CONVQ.get()
        try:
            _convert_one(mid)
        except Exception as e:                                             # noqa: BLE001
            m, _ = _media_path(mid)
            if m:
                m.update(conv="failed", err=str(e)[:200])
                m.pop("pct", None)
                bump()


def media_convert_start(mid):
    m, p = _media_path(mid)
    if not m or m.get("kind") != "video" or m.get("ext") == ".webm" or m.get("conv") in ("queued", "running"):
        return False
    if not ffmpeg_path():
        raise ValueError("The video converter (ffmpeg) was not found, so this video cannot be changed into a format this window can play.")
    m.update(conv="queued", pct=0)
    m.pop("err", None)
    CONVQ.put(mid)
    if _CONV_T[0] is None:
        _CONV_T[0] = threading.Thread(target=_conv_worker, daemon=True)
        _CONV_T[0].start()
    bump()
    return True


def api_media_convert(req):
    ids = [req.get("id")] if req.get("id") else [m["id"] for m in SETTINGS.get("media", [])]
    n = 0
    for i in ids:
        n += 1 if media_convert_start(i) else 0
    return {"ok": True, "started": n}


def media_cleanup():
    """After a restart nothing is converting any more: drop stale 'converting' marks."""
    for m in SETTINGS.get("media", []):
        if m.get("conv") in ("queued", "running"):
            for k in ("conv", "pct"):
                m.pop(k, None)
    for f in glob.glob(os.path.join(MEDIA_DIR, "*.conv.webm")):
        with contextlib.suppress(OSError):
            os.remove(f)


# ---- lower thirds: a name / title bar over the Output screen ------------------
LT = {"on": False, "l1": "", "l2": "", "id": "", "n": 0}
HL = {"key": "", "w": []}                                  # words the operator highlights in the verse on screen
STAGEMSG = {"text": "", "n": 0}                       # a short message for the minister's stage screen
LT_DEF = {"items": [], "style": "bar", "accent": "#6d5dfc", "pos": "left", "vpos": "bottom", "edge": 7, "size": 100, "hold": 8}


def lt_cfg():
    c = dict(LT_DEF)
    v = SETTINGS.get("lt")
    if isinstance(v, dict):
        c.update(v)
    if not isinstance(c.get("items"), list):
        c["items"] = []
    return c


def _lt_store(c):
    SETTINGS["lt"] = c
    _write(SETTINGS_PATH, SETTINGS)


def _lt_auto(n):
    with LOCK:
        if LT["on"] and LT["n"] == n:
            LT["on"] = False
            bump()


def api_lt_save(req):
    l1 = str(req.get("l1") or "").strip()[:120]
    l2 = str(req.get("l2") or "").strip()[:160]
    if not l1 and not l2:
        raise ValueError("Type a name or a title first.")
    with LOCK:
        c = lt_cfg()
        iid = str(req.get("id") or "")
        it = next((x for x in c["items"] if x.get("id") == iid), None) if iid else None
        if it:
            it.update(l1=l1, l2=l2)
        else:
            it = {"id": uuid.uuid4().hex[:8], "l1": l1, "l2": l2}
            c["items"].append(it)
        _lt_store(c)
        if LT["on"] and LT["id"] == it["id"]:
            LT.update(l1=l1, l2=l2)
        bump()
    return {"ok": True, "id": it["id"]}


def api_lt_delete(req):
    iid = str(req.get("id") or "")
    with LOCK:
        c = lt_cfg()
        c["items"] = [x for x in c["items"] if x.get("id") != iid]
        _lt_store(c)
        if LT["id"] == iid and LT["on"]:
            LT["on"] = False
        bump()
    return {"ok": True}


def api_lt_show(req):
    with LOCK:
        c = lt_cfg()
        iid = str(req.get("id") or "")
        if iid:
            it = next((x for x in c["items"] if x.get("id") == iid), None)
            if not it:
                raise ValueError("That one is not in the list any more.")
            l1, l2 = it["l1"], it["l2"]
        else:
            l1 = str(req.get("l1") or "").strip()[:120]
            l2 = str(req.get("l2") or "").strip()[:160]
            if not l1 and not l2:
                raise ValueError("Type a name or a title first.")
        LT.update(on=True, l1=l1, l2=l2, id=iid, n=LT["n"] + 1)
        hold = max(0, min(120, int(c.get("hold") or 0)))
        if hold:
            t = threading.Timer(hold, _lt_auto, args=(LT["n"],))
            t.daemon = True
            t.start()
        bump()
    return {"ok": True}


def api_hl(req):
    """Highlight chosen words (by position, each with its own colour) in the scripture on the Output screen."""
    out, seen = [], set()
    for it in (req.get("hl") or [])[:120]:
        try:
            pos, col = str(it[0]), str(it[1]).lower()
        except (TypeError, IndexError):
            continue
        if re.fullmatch(r"\d{1,3}\.\d{1,4}", pos) and re.fullmatch(r"#[0-9a-f]{6}", col) and pos not in seen:
            seen.add(pos)
            out.append([pos, col])
    with LOCK:
        if LIVE.get("mode") != "scripture":
            HL.update(key="", w=[])
        else:
            HL.update(key=f"{LIVE.get('label')}|{LIVE.get('ver')}|{LIVE.get('page', 0)}", w=out)
        bump()
    return {"ok": True}


def api_stagemsg(req):
    text = " ".join(str(req.get("text") or "").split())[:140]
    with LOCK:
        STAGEMSG["text"] = text
        STAGEMSG["n"] += 1
        bump()
    return {"ok": True}


def api_lt_hide(req):
    with LOCK:
        LT["on"] = False
        LT["n"] += 1
        bump()
    return {"ok": True}


def api_lt_style(req):
    with LOCK:
        c = lt_cfg()
        if req.get("style") in ("bar", "box", "clean"):
            c["style"] = req["style"]
        if re.fullmatch(r"#[0-9a-fA-F]{6}", str(req.get("accent") or "")):
            c["accent"] = req["accent"]
        if req.get("pos") in ("left", "center", "right"):
            c["pos"] = req["pos"]
        if req.get("vpos") in ("top", "bottom"):
            c["vpos"] = req["vpos"]
        if "edge" in req:
            c["edge"] = max(0, min(25, int(req["edge"])))
        if "size" in req:
            c["size"] = max(60, min(160, int(req["size"])))
        if "hold" in req:
            c["hold"] = max(0, min(120, int(req["hold"])))
        if req.get("fx") in ("roll", "slide", "fade", "none"):
            c["fx"] = req["fx"]
        if "fxt" in req:
            c["fxt"] = max(250, min(1500, int(req["fxt"])))
        _lt_store(c)
        bump()
    return {"ok": True}


# ---- Output and Stage on a chosen display (like ProPresenter's Screens) -----
SCREENS = []                 # the connected displays; the app window keeps this list up to date (it stays empty in a plain browser)
SCR_IDENT = [0.0]            # when "Identify" was last pressed


def scr_cfg():
    d = SETTINGS.get("scr") if isinstance(SETTINGS.get("scr"), dict) else {}
    out = {}
    for k in ("output", "stage"):
        v = d.get(k) if isinstance(d.get(k), dict) else {}
        out[k] = {"on": bool(v.get("on")), "screen": str(v.get("screen") or "")}
    return out


def _scr_store(c):
    SETTINGS["scr"] = c
    _write(SETTINGS_PATH, SETTINGS)


def api_screens_set(req):
    which = req.get("which")
    if which not in ("output", "stage"):
        raise ValueError("Unknown screen.")
    other = "stage" if which == "output" else "output"
    with LOCK:
        c = scr_cfg()
        if "screen" in req:
            sid = str(req.get("screen") or "")
            if sid and NATIVE["on"] and not any(x["id"] == sid for x in SCREENS):
                raise ValueError("That display is not connected.")
            c[which]["screen"] = sid
            if not sid:
                c[which]["on"] = False
            elif c[other]["screen"] == sid:                                   # one display cannot show both: the other one steps off it
                c[other] = {"on": False, "screen": ""}
        if "on" in req:
            if req["on"] and not c[which]["screen"]:
                raise ValueError("Choose a screen first.")
            c[which]["on"] = bool(req["on"])
        _scr_store(c)
        bump()
    return {"ok": True}


def api_screens_close(req):
    which = req.get("which")
    if which not in ("output", "stage"):
        raise ValueError("Unknown screen.")
    with LOCK:
        c = scr_cfg()
        c[which]["on"] = False
        _scr_store(c)
        bump()
    return {"ok": True}


def api_screens_identify(req):
    SCR_IDENT[0] = time.time()
    return {"ok": True}


# ---- live translation: scripture in a second language and sermon captions on the Output ----
TR_LANGS = {"yo": "Yoruba", "ha": "Hausa", "ig": "Igbo", "es": "Spanish", "fr": "French", "sw": "Swahili", "ht": "Haitian Creole",
            "pcm": "Nigerian Pidgin", "same": "the same language (no translation)"}
TR_CACHE = {}                               # (language, text) -> translation
TR_STATE = {"err": "", "busy": 0}
CAP = {"id": 0, "text": "", "t": 0.0, "lang": ""}


def tr_cfg():
    c = SETTINGS.get("tr") if isinstance(SETTINGS.get("tr"), dict) else {}
    lang = c.get("lang") if c.get("lang") in TR_LANGS else ""
    return {"lang": lang, "scr": bool(c.get("scr")) and bool(lang) and lang != "same", "cap": bool(c.get("cap")) and bool(lang)}


def translate_text(text, lang, scripture=False):
    """One piece of text into a language, with the AI the app is already set up to use (Claude, Gemini or Ollama)."""
    text = (text or "").strip()
    if not text or lang not in TR_LANGS or lang == "same":
        return text
    key = (lang, text)
    if key in TR_CACHE:
        return TR_CACHE[key]
    if not ai_ready():
        raise ValueError("Translation needs the AI that is set up in Settings \u2192 Sermon (a Claude or Gemini key, or Ollama).")
    name = TR_LANGS[lang]
    system = (f"You are a careful church interpreter. Translate the user's text into {name}. "
              + ("It is a Bible verse: use the wording a {0} Bible would use, and keep it faithful. ".format(name) if scripture else
                 "It is speech from a sermon: keep it natural and short, as spoken. ")
              + "Reply with the translation only: no notes, no quotation marks, no explanation. If the text is already in " + name + ", return it unchanged.")
    out = llm_call(system, text, 600, False, 25).strip().strip('"\u201c\u201d').strip()
    if not out:
        raise ValueError("The translation came back empty.")
    if len(TR_CACHE) > 600:
        TR_CACHE.clear()
    TR_CACHE[key] = out
    return out


def tr_verses(verses):
    """Second-language lines for the verses on the screen. Not ready yet -> nothing now; they appear a moment later by themselves."""
    c = tr_cfg()
    if not c["scr"] or not verses:
        return [], ""
    lang = c["lang"]
    out = [TR_CACHE.get((lang, v["t"])) for v in verses]
    if all(out):
        return [{"c": v["c"], "n": v["n"], "t": t} for v, t in zip(verses, out)], TR_LANGS[lang] + " (translated)"
    threading.Thread(target=_tr_scripture_job, args=([dict(v) for v in verses], lang), daemon=True).start()
    return [], ""


def _tr_scripture_job(verses, lang):
    try:
        for v in verses:
            translate_text(v["t"], lang, True)
        TR_STATE["err"] = ""
    except Exception as e:                                                  # noqa: BLE001  the verse is on the screen already
        TR_STATE["err"] = str(e)[:200]
        bump()
        return
    with LOCK:
        cur = LIVE.get("text") or []
        if LIVE.get("mode") == "scripture" and [(x["c"], x["n"]) for x in cur] == [(x["c"], x["n"]) for x in verses] and not LIVE.get("ver2"):
            LIVE.update(text2=[{"c": v["c"], "n": v["n"], "t": TR_CACHE[(lang, v["t"])]} for v in verses], ver2=TR_LANGS[lang] + " (translated)")
            bump()


def cap_push(text):
    """A phrase from the preacher goes up as a caption, translated if a language is chosen."""
    c = tr_cfg()
    if not c["cap"] or not text:
        return
    threading.Thread(target=_cap_job, args=(text, c["lang"]), daemon=True).start()


def _cap_job(text, lang):
    try:
        out = translate_text(text, lang)
        TR_STATE["err"] = ""
    except Exception as e:                                                  # noqa: BLE001
        TR_STATE["err"] = str(e)[:200]
        bump()
        return
    with LOCK:
        CAP.update(id=CAP["id"] + 1, text=out, t=time.time(), lang=lang)
        bump()


def tr_public():
    c = tr_cfg()
    return {"lang": c["lang"], "scr": bool((SETTINGS.get("tr") or {}).get("scr")), "cap": bool((SETTINGS.get("tr") or {}).get("cap")),
            "pos": (SETTINGS.get("tr") or {}).get("pos") or "bottom", "err": TR_STATE["err"], "ready": ai_ready(), "ai": SC.get("ai", "claude"), "langs": TR_LANGS}


def api_translate(req):
    c = dict(SETTINGS.get("tr") if isinstance(SETTINGS.get("tr"), dict) else {})
    if "lang" in req:
        c["lang"] = req["lang"] if req["lang"] in TR_LANGS else ""
    for k in ("scr", "cap"):
        if k in req:
            c[k] = bool(req[k])
    if req.get("pos") in ("top", "bottom"):
        c["pos"] = req["pos"]
    SETTINGS["tr"] = c
    TR_STATE["err"] = ""
    if req.get("test"):
        try:
            res = translate_text(str(req["test"])[:300], c.get("lang") or "", False)
        except Exception as e:                                              # noqa: BLE001
            return {"ok": False, "error": str(e)[:200]}
        _write(SETTINGS_PATH, SETTINGS)
        return {"ok": True, "text": res}
    _write(SETTINGS_PATH, SETTINGS)
    if LIVE.get("mode") == "scripture" and LIVE.get("book") and PASSAGE.get("verses"):
        redraw_live()                                                       # show or take away the second language on the verse already up
    CAP.update(text="")
    bump()
    return {"ok": True, "tr": tr_public()}


# ---- scrolling text (a ticker along the top or bottom of the Output screen) -----
TK = {"on": False, "text": "", "id": "", "n": 0}
TK_DEF = {"items": [], "pos": "bottom", "speed": 5, "size": 100, "color": "#ffffff", "bg": "#0b0e18", "op": 90}


def tk_cfg():
    c = dict(TK_DEF)
    v = SETTINGS.get("tk")
    if isinstance(v, dict):
        c.update(v)
    if not isinstance(c.get("items"), list):
        c["items"] = []
    return c


def _tk_store(c):
    SETTINGS["tk"] = c
    _write(SETTINGS_PATH, SETTINGS)


def api_tk_save(req):
    text = " ".join(str(req.get("text") or "").split())[:400]
    if not text:
        raise ValueError("Type the scrolling text first.")
    with LOCK:
        c = tk_cfg()
        iid = str(req.get("id") or "")
        it = next((x for x in c["items"] if x.get("id") == iid), None) if iid else None
        if it:
            it["text"] = text
        else:
            if len(c["items"]) >= 40:
                raise ValueError("That is plenty saved. Please delete one first.")
            it = {"id": uuid.uuid4().hex[:8], "text": text}
            c["items"].append(it)
        _tk_store(c)
        if TK["on"] and TK["id"] == it["id"]:
            TK["text"] = text
        bump()
    return {"ok": True, "id": it["id"]}


def api_tk_delete(req):
    iid = str(req.get("id") or "")
    with LOCK:
        c = tk_cfg()
        c["items"] = [x for x in c["items"] if x.get("id") != iid]
        _tk_store(c)
        if TK["id"] == iid and TK["on"]:
            TK["on"] = False
        bump()
    return {"ok": True}


def api_tk_show(req):
    with LOCK:
        c = tk_cfg()
        iid = str(req.get("id") or "")
        if iid:
            it = next((x for x in c["items"] if x.get("id") == iid), None)
            if not it:
                raise ValueError("That one is not in the list any more.")
            text = it["text"]
        else:
            text = " ".join(str(req.get("text") or "").split())[:400]
            if not text:
                raise ValueError("Type the scrolling text first.")
        TK.update(on=True, text=text, id=iid, n=TK["n"] + 1)
        bump()
    return {"ok": True}


def api_tk_hide(req):
    with LOCK:
        TK["on"] = False
        TK["n"] += 1
        bump()
    return {"ok": True}


def api_tk_style(req):
    with LOCK:
        c = tk_cfg()
        if req.get("pos") in ("top", "bottom"):
            c["pos"] = req["pos"]
        if "speed" in req:
            c["speed"] = max(1, min(10, int(req["speed"])))
        if "size" in req:
            c["size"] = max(60, min(160, int(req["size"])))
        if "op" in req:
            c["op"] = max(0, min(100, int(req["op"])))
        for k in ("color", "bg"):
            if re.fullmatch(r"#[0-9a-fA-F]{6}", str(req.get(k) or "")):
                c[k] = req[k]
        _tk_store(c)
        bump()
    return {"ok": True}


# ---- "a new version is out" notice (like ProPresenter's) --------------------
UPDATE_REPO = "Oladapo04/Sunday-Control"
UPD = {"ver": "", "page": "", "notes": "", "when": 0, "err": ""}


def _vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:4]) or (0,)


def update_check():
    """Ask GitHub for the newest release. It only reads a public page and sends nothing about you. Quiet when offline."""
    url = os.environ.get("SUNDAY_UPDATE_URL") or f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest"
    try:
        rq = urllib.request.Request(url, headers={"User-Agent": "SundayControl/" + APP_VERSION, "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(rq, timeout=8) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        tag = str(d.get("tag_name") or "").strip()
        if not tag:
            raise ValueError("no release")
        UPD.update(ver=tag.lstrip("vV"), page=str(d.get("html_url") or ""), notes=str(d.get("body") or "")[:1500], err="")
    except urllib.error.HTTPError:
        UPD["err"] = "none"                                                # GitHub answered, but there is no published release to read
    except (urllib.error.URLError, OSError, TimeoutError):
        UPD["err"] = "offline"
    except Exception:
        UPD["err"] = "unreadable"
    UPD["when"] = time.time()
    bump()


def update_public():
    newer = bool(UPD["ver"]) and _vtuple(UPD["ver"]) > _vtuple(APP_VERSION)
    return {"cur": APP_VERSION, "on": SETTINGS.get("upd_check", True) is not False, "ver": UPD["ver"], "avail": newer,
            "skipped": newer and SETTINGS.get("upd_skip") == UPD["ver"], "notes": UPD["notes"], "err": UPD["err"], "when": UPD["when"],
            "dl": dict(UPD_DL), "oneclick": os.name == "nt" or bool(os.environ.get("SUNDAY_UPDATE_BASE")), "by": APP_PUBLISHER}


UPD_DL = {"state": "", "pct": 0, "err": ""}                                # state: "", "downloading", "ready", "failed"


def _update_install_worker():
    """Download the installer, check it against the published checksum, then run it quietly. Windows only."""
    import hashlib
    import subprocess
    import tempfile
    base = f"https://github.com/{UPDATE_REPO}/releases/latest/download/"
    dest = os.path.join(tempfile.gettempdir(), "Sunday_Control_Setup.exe")
    try:
        UPD_DL.update(state="downloading", pct=0, err="")
        bump()
        base = os.environ.get("SUNDAY_UPDATE_BASE") or base
        hdr = {"User-Agent": "SundayControl/" + APP_VERSION}
        with urllib.request.urlopen(urllib.request.Request(base + "SHA256SUMS.txt", headers=hdr), timeout=15) as r:
            sums = r.read().decode("utf-8", "replace")
        want = ""
        for ln in sums.splitlines():
            parts = ln.split()
            if len(parts) >= 2 and parts[-1].lstrip("*") == "Sunday_Control_Setup.exe":
                want = parts[0].lower()
        if not want:
            raise ValueError("The release has no checksum for the installer, so it was not installed.")
        h = hashlib.sha256()
        with urllib.request.urlopen(urllib.request.Request(base + "Sunday_Control_Setup.exe", headers=hdr), timeout=30) as r, open(dest, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got, last = 0, 0.0
            while True:
                b = r.read(262144)
                if not b:
                    break
                f.write(b)
                h.update(b)
                got += len(b)
                if total and time.time() - last > 0.4:
                    last = time.time()
                    UPD_DL["pct"] = int(got * 100 / total)
                    bump()
        if h.hexdigest().lower() != want:
            try:
                os.remove(dest)
            except OSError:
                pass
            raise ValueError("The downloaded file did not match its checksum, so it was thrown away.")
        UPD_DL.update(state="ready", pct=100, err="")
        bump()
        if os.environ.get("SUNDAY_NO_BROWSER"):                            # tests: never start a real installer
            return
        flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0         # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([dest, "/SILENT", "/CLOSEAPPLICATIONS", "/NORESTART"], creationflags=flags, close_fds=True)
        time.sleep(2.5)                                                    # the installer closes us and starts the new version
        os._exit(0)
    except Exception as e:
        UPD_DL.update(state="failed", err=str(e)[:200] or "The update could not be downloaded.")
        bump()


def update_loop():
    time.sleep(25)                                                         # let the app finish starting first
    while True:
        if SETTINGS.get("upd_check", True) is not False:
            update_check()
        time.sleep(12 * 3600)


def api_update(req):
    a = str(req.get("action") or "")
    if a == "check":
        update_check()
    elif a == "skip":
        SETTINGS["upd_skip"] = UPD["ver"]
    elif a == "auto":
        SETTINGS["upd_check"] = bool(req.get("on"))
        if SETTINGS["upd_check"] and not UPD["when"]:
            threading.Thread(target=update_check, daemon=True).start()
    elif a == "install":
        if os.name != "nt" and not os.environ.get("SUNDAY_UPDATE_BASE"):
            raise ValueError("One-click update is for Windows. Use the download page instead.")
        if UPD_DL["state"] != "downloading":
            threading.Thread(target=_update_install_worker, daemon=True).start()
        return {"ok": True}
    elif a in ("page", "download"):
        page = UPD["page"] if UPD["page"].startswith("https://github.com/" + UPDATE_REPO + "/") else f"https://github.com/{UPDATE_REPO}/releases/latest"
        url = f"https://github.com/{UPDATE_REPO}/releases/latest/download/Sunday_Control_Setup.exe" if (a == "download" and os.name == "nt") else page
        if os.environ.get("SUNDAY_NO_BROWSER"):
            return {"ok": True, "opened": url}
        webbrowser.open(url)
        return {"ok": True, "opened": url}
    else:
        raise ValueError("Unknown update action.")
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True, "update": update_public()}


def api_bgvideo(req):
    """The looping video behind scripture and lyrics on our own Output screen."""
    mid = str(req.get("id") or "")
    if mid:
        m, p = _media_path(mid)
        if not m or m.get("kind") != "video" or not os.path.isfile(p):
            raise ValueError("Pick a video from the library.")
    SETTINGS["bgvideo"] = {"id": mid, "dim": max(0, min(85, int(req.get("dim", 35)))),
                           "scripture": bool(req.get("scripture", True)), "lyrics": bool(req.get("lyrics", True)),
                           "slides": bool(req.get("slides", True)), "idle": bool(req.get("idle", False))}
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True}


def _media_path(mid):
    for m in SETTINGS.get("media", []):
        if m["id"] == mid:
            return m, os.path.join(MEDIA_DIR, m["id"] + m["ext"])
    return None, None


def api_media_upload(name, data, conv=False):
    ext = os.path.splitext(name)[1].lower()
    if ext not in MEDIA_TYPES:
        raise ValueError("I can show pictures (png, jpg, gif, webp) and videos (mp4, webm). '" + name + "' is a different kind of file.")
    if not data:
        raise ValueError("That file is empty.")
    os.makedirs(MEDIA_DIR, exist_ok=True)
    mid = uuid.uuid4().hex[:10]
    with open(os.path.join(MEDIA_DIR, mid + ext), "wb") as f:
        f.write(data)
    item = {"id": mid, "name": os.path.splitext(os.path.basename(name))[0][:60], "ext": ext,
            "kind": "video" if MEDIA_TYPES[ext].startswith("video") else "image", "size": len(data)}
    with LOCK:
        SETTINGS.setdefault("media", []).append(item)
        _write(SETTINGS_PATH, SETTINGS)
        bump()
    if conv and item["kind"] == "video" and ext != ".webm" and ffmpeg_path():
        with contextlib.suppress(ValueError):
            media_convert_start(mid)
    return {"ok": True, "item": item}


def api_media_rename(req):
    m, _ = _media_path(req.get("id"))
    if not m:
        raise ValueError("That file is not in the library.")
    m["name"] = str(req.get("name") or m["name"])[:60]
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True}


def api_media_order(req):
    ids = [str(x) for x in (req.get("ids") or [])]
    cur = SETTINGS.get("media", [])
    by = {m["id"]: m for m in cur}
    new = [by[i] for i in dict.fromkeys(ids) if i in by] + [m for m in cur if m["id"] not in ids]
    SETTINGS["media"] = new
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True}


def api_media_delete(req):
    m, p = _media_path(req.get("id"))
    if not m:
        return {"ok": True}
    if LIVE["media"] and LIVE["media"]["id"] == m["id"]:
        LIVE.update(media=None, mlay=False)
    SETTINGS["media"] = [x for x in SETTINGS["media"] if x["id"] != m["id"]]
    if (SETTINGS.get("bgvideo") or {}).get("id") == m["id"]:
        SETTINGS["bgvideo"] = dict(SETTINGS["bgvideo"], id="")
    for t in SETTINGS.get("themes", []):
        if t.get("bgImage") == m["id"]:
            t["bgImage"] = ""
    for f in (p, os.path.join(MEDIA_DIR, m["id"] + ".conv.webm")):
        with contextlib.suppress(OSError):
            os.remove(f)
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True}


def api_media_show(req):
    m, p = _media_path(req.get("id"))
    if not m or not os.path.isfile(p):
        raise ValueError("That picture or video is not in the library any more.")
    if LIVE["mode"] == "media":
        LIVE["mode"] = "blank"
    LIVE.update(mlay=True, media={"id": m["id"], "name": m["name"], "kind": m["kind"],
                                     "fit": "cover" if req.get("fit") == "cover" else "contain",
                                     "loop": bool(req.get("loop", False)), "muted": bool(req.get("muted", False)),
                                     "paused": False, "stamp": time.time()})
    bump()
    return {"ok": True}


def api_media_ctl(req):
    m = LIVE.get("media")
    if not LIVE.get("mlay") or not m:
        raise ValueError("Nothing from the media library is on the screen.")
    m = dict(m)
    op = req.get("op")
    if op == "pause":
        m["paused"] = True
    elif op == "play":
        m["paused"] = False
    elif op == "restart":
        m["stamp"], m["paused"] = time.time(), False
    elif op in ("loop", "mute", "fit"):
        if op == "fit":
            m["fit"] = "cover" if req.get("value") == "cover" else "contain"
        else:
            key = "loop" if op == "loop" else "muted"
            m[key] = bool(req.get("value", not m[key]))
    else:
        raise ValueError("Unknown media action.")
    LIVE["media"] = m
    bump()
    return {"ok": True}


_THEME_COLORS = ("bg", "bg2", "color", "outlineColor", "refColor")
_THEME_NUMS = {"angle": (0, 360), "dim": (0, 0.9), "weight": (100, 900), "outline": (0, 8), "lineH": (1.0, 1.8), "padX": (0, 20),
               "padY": (0, 20), "refSize": (2, 8), "maxSize": (6, 22)}
_THEME_ENUMS = {"bgType": ("color", "gradient", "image"), "align": ("left", "center", "right"),
                "valign": ("top", "middle", "bottom"), "refPos": ("br", "bl", "bc", "tc", "tl", "tr")}
_THEME_BOOLS = ("italic", "caps", "shadow", "refShow")


def _num(v, lo, hi, d=0.0):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return d


def _clean_layers(lst):
    """Shapes, text, pictures and videos that a theme draws behind or in front of the words."""
    out = []
    for it in (lst if isinstance(lst, list) else [])[:40]:
        if not isinstance(it, dict) or it.get("k") not in ("shape", "text", "pic", "vid"):
            continue
        o = {"id": re.sub(r"[^a-z0-9]", "", str(it.get("id") or ""))[:12] or uuid.uuid4().hex[:8], "k": it["k"],
             "x": _num(it.get("x"), -50, 150, 10), "y": _num(it.get("y"), -50, 150, 10),
             "w": _num(it.get("w"), 1, 200, 30), "h": _num(it.get("h"), 1, 200, 20),
             "rot": _num(it.get("rot"), -180, 180), "op": _num(it.get("op", 100), 0, 100, 100),
             "z": "front" if it.get("z") == "front" else "back"}
        hexre = r"^#[0-9a-fA-F]{6}$"
        if o["k"] == "shape":
            o["g"] = it.get("g") if it.get("g") in ("rect", "round", "ellipse") else "rect"
            o["fill"] = it["fill"] if re.match(hexre, str(it.get("fill", ""))) else "#6d5dfc"
            o["fill2"] = it["fill2"] if re.match(hexre, str(it.get("fill2", ""))) else ""
            o["angle"] = _num(it.get("angle"), 0, 360, 90)
            o["bw"] = _num(it.get("bw"), 0, 10)
            o["bc"] = it["bc"] if re.match(hexre, str(it.get("bc", ""))) else "#ffffff"
            o["rad"] = _num(it.get("rad"), 0, 50, 12)
        elif o["k"] == "text":
            o["t"] = str(it.get("t") or "")[:400]
            o["size"] = _num(it.get("size"), 1, 80, 8)
            o["color"] = it["color"] if re.match(hexre, str(it.get("color", ""))) else "#ffffff"
            o["font"] = re.sub(r'["<>\\]', "", str(it.get("font") or "Segoe UI"))[:40]
            o["bold"] = bool(it.get("bold"))
            o["italic"] = bool(it.get("italic"))
            o["al"] = it.get("al") if it.get("al") in ("left", "center", "right") else "center"
            o["shadow"] = bool(it.get("shadow"))
        else:
            o["m"] = it.get("m") if _media_path(it.get("m"))[0] else ""
            o["fit"] = it.get("fit") if it.get("fit") in ("cover", "contain", "fill") else "cover"
        out.append(o)
    return out


def api_theme_save(req):
    t = req.get("theme") or {}
    out = {"id": str(t.get("id") or ""), "name": (str(t.get("name") or "My theme").strip() or "My theme")[:30]}
    for k in _THEME_COLORS:
        if re.match(r"^#[0-9a-fA-F]{6}$", str(t.get(k, ""))):
            out[k] = t[k]
    for k, (lo, hi) in _THEME_NUMS.items():
        if k in t:
            try:
                out[k] = max(lo, min(hi, float(t[k])))
            except (TypeError, ValueError):
                pass
    for k, ok in _THEME_ENUMS.items():
        if t.get(k) in ok:
            out[k] = t[k]
    for k in _THEME_BOOLS:
        if k in t:
            out[k] = bool(t[k])
    out["font"] = re.sub(r'["<>\\]', "", str(t.get("font") or "Segoe UI"))[:40]
    out["bgImage"] = t.get("bgImage") if _media_path(t.get("bgImage"))[0] else ""
    out["layers"] = _clean_layers(t.get("layers"))
    out["lwlayers"] = _clean_layers(t.get("lwlayers"))
    bx = t.get("box")
    if isinstance(bx, dict):
        out["box"] = {"x": _num(bx.get("x"), -20, 100, 0), "y": _num(bx.get("y"), -20, 100, 0),
                      "w": _num(bx.get("w"), 5, 120, 100), "h": _num(bx.get("h"), 5, 120, 100)}
    else:
        out["box"] = None
    themes = SETTINGS.setdefault("themes", [])
    old = next((x for x in themes if x["id"] == out["id"]), None)
    if old:
        themes[themes.index(old)] = out
    else:
        if len(themes) >= 30:
            raise ValueError("That is plenty of themes. Please delete one first.")
        out["id"] = "t" + uuid.uuid4().hex[:8]
        themes.append(out)
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True, "id": out["id"]}


def api_theme_delete(req):
    SETTINGS["themes"] = [x for x in SETTINGS.get("themes", []) if x["id"] != req.get("id")]
    if SETTINGS.get("theme") == req.get("id"):
        SETTINGS["theme"] = "dark"
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True}


# =============================================================================
#  2. THE BIBLE TEXT (loaded once from a file the person provides)
# =============================================================================
class Bible:
    def __init__(self, vid="", abbr="", name=""):
        self.id, self.abbr, self.name, self.books, self.count = vid, abbr, name, {}, 0
        self.names = {}                                   # this Bible's own book names, by canonical name
        self._fc = {}                                     # folded verse text, for searching

    def save(self):
        os.makedirs(BIBLES_DIR, exist_ok=True)
        with open(os.path.join(BIBLES_DIR, self.id + ".json"), "w", encoding="utf8") as f:
            json.dump({"id": self.id, "abbr": self.abbr, "name": self.name, "books": self.books, "names": self.names}, f, ensure_ascii=False)

    def load_cache(self):
        try:
            with open(BIBLE_PATH, encoding="utf8") as f:
                data = json.load(f)
            self.set(data["name"], {b: {int(c): {int(v): t for v, t in vs.items()} for c, vs in chs.items()}
                                    for b, chs in data["books"].items()})
        except (OSError, ValueError, KeyError):
            pass

    def set(self, name, books):
        self.name, self.books = name, books
        self._fc = {}
        self.count = sum(len(vs) for chs in books.values() for vs in chs.values())

    def save_cache(self):
        with open(BIBLE_PATH, "w", encoding="utf8") as f:
            json.dump({"name": self.name, "books": self.books}, f, ensure_ascii=False)

    @property
    def loaded(self):
        return self.count > 0

    def text(self, book, c, v):
        return self.books[book][c][v]

    def _order(self):
        return [b for b in CANON if b in self.books]

    def nxt(self, book, c, v):
        """The verse after this one (same chapter, else next chapter, else next book)."""
        chs = self.books[book]
        later = [x for x in chs[c] if x > v]
        if later:
            return book, c, min(later)
        laterc = [x for x in chs if x > c]
        if laterc:
            cc = min(laterc)
            return book, cc, min(chs[cc])
        order = self._order()
        i = order.index(book)
        if i + 1 < len(order):
            nb = order[i + 1]
            cc = min(self.books[nb])
            return nb, cc, min(self.books[nb][cc])
        return None

    def prv(self, book, c, v):
        chs = self.books[book]
        earlier = [x for x in chs[c] if x < v]
        if earlier:
            return book, c, max(earlier)
        earlierc = [x for x in chs if x < c]
        if earlierc:
            cc = max(earlierc)
            return book, cc, max(chs[cc])
        order = self._order()
        i = order.index(book)
        if i > 0:
            pb = order[i - 1]
            cc = max(self.books[pb])
            return pb, cc, max(self.books[pb][cc])
        return None

    def verses(self, book, ranges):
        chs = self.books.get(book)
        if not chs:
            raise ValueError(f"{book} is not in the loaded Bible.")
        out = []
        for c1, v1, c2, v2 in ranges:
            for c in range(c1, c2 + 1):
                vs = chs.get(c)
                if not vs:
                    continue
                lo = v1 if (v1 is not None and c == c1) else 1
                hi = v2 if (v2 is not None and c == c2) else max(vs)
                for v in range(lo, hi + 1):
                    if v in vs:
                        out.append({"c": c, "n": v, "t": vs[v]})
        if not out:
            raise ValueError("That chapter or verse was not found.")
        return out


def register_names(bible):
    """Let people type a Bible's own book names (for example 'Farawa 1:1')."""
    for canon, nm in (bible.names or {}).items():
        k = re.sub(r"[^a-z0-9]", "", _fold(nm))
        if k and k not in ALIASES and k not in LOCAL_BOOKS and canon in CANON:
            LOCAL_BOOKS[k] = canon
    resolve_book.cache_clear() if hasattr(resolve_book, "cache_clear") else None
    try:
        spoken_register(bible)
    except NameError:                                              # the speech reader is defined further down; it loads the names itself
        pass


def clean_text(t):
    t = re.sub(r"\{[^}]*\}", "", str(t))              # {added words} style notes
    t = re.sub(r"<[^>]+>", "", t)                     # any stray markup
    t = t.replace("\u00b6", "")
    return re.sub(r"\s+", " ", t).strip()


_PARSE = {}                       # while a file is being read: the book names in the order the file has them


def _add(books, bname, c, v, t):
    book = resolve_book(bname) if not isinstance(bname, int) else (CANON[bname - 1] if 1 <= bname <= 66 else None)
    text = clean_text(t) if t is not None else ""
    if isinstance(bname, str) and _PARSE is not None and text:
        key = bname.strip()
        if key not in _PARSE.setdefault("order", []):
            _PARSE["order"].append(key)
        if not book:                                               # a name we do not know: keep the verse for now, place it by position
            _PARSE.setdefault("raw", {}).setdefault(key, []).append((c, v, text))
    if book and text:
        books.setdefault(book, {}).setdefault(int(c), {})[int(v)] = text


def _place_by_order(books):
    """Bibles in Yoruba, Hausa, Igbo and other languages name their books in that language. If the file has all 66 books in the
    usual order, put each one where it belongs and remember its own name for typing and searching."""
    order, raw = _PARSE.get("order") or [], _PARSE.get("raw") or {}
    names, skipped = {}, []
    if len(order) == 66:
        for i, nm in enumerate(order):
            canon = CANON[i]
            names[canon] = nm
            if nm in raw and canon not in books:
                for c, v, text in raw[nm]:
                    books.setdefault(canon, {}).setdefault(int(c), {})[int(v)] = text
    else:
        skipped = [n for n in raw if n in order][:8]
        for nm in order:
            canon = resolve_book(nm)
            if canon:
                names[canon] = nm
    return names, skipped


def _from_json(obj, books):
    def book_name(d):
        for k in ("name", "book", "book_name", "bookname", "abbrev"):
            if isinstance(d.get(k), str) and d[k].strip() and (resolve_book(d[k]) or k != "abbrev"):
                return d[k]
        for k in ("book_id", "b", "id"):
            if isinstance(d.get(k), int):
                return d[k]
        return None

    def chapters_of(b, name):
        chs = b.get("chapters")
        if isinstance(chs, dict):
            chs = [dict(chapter=k, verses=v) for k, v in chs.items()]
        for i, ch in enumerate(chs or [], 1):
            if isinstance(ch, list):                              # [["verse 1", "verse 2"], ...]
                for j, t in enumerate(ch, 1):
                    _add(books, name, i, j, t if isinstance(t, str) else t.get("text"))
            elif isinstance(ch, dict):
                cn = int(ch.get("chapter", ch.get("number", i)))
                vs = ch.get("verses", ch)
                if isinstance(vs, dict):
                    for vk, t in vs.items():
                        if str(vk).isdigit():
                            _add(books, name, cn, vk, t if isinstance(t, str) else t.get("text"))
                else:
                    for j, v in enumerate(vs, 1):
                        if isinstance(v, str):
                            _add(books, name, cn, j, v)
                        else:
                            _add(books, name, cn, v.get("verse", v.get("number", j)), v.get("text"))

    if isinstance(obj, dict) and "resultset" in obj:                 # older scrollmapper JSON
        for row in obj["resultset"].get("row", []):
            f = row.get("field", [])
            if len(f) >= 5:
                _add(books, int(f[1]), f[2], f[3], f[4])
        return
    if isinstance(obj, dict) and isinstance(obj.get("books"), (list, dict)):
        obj = obj["books"]
    if isinstance(obj, dict) and isinstance(obj.get("verses"), list):
        obj = obj["verses"]
    if isinstance(obj, dict):                                         # {"Genesis": {"1": {"1": "text"}}}
        for bn, chs in obj.items():
            if (resolve_book(bn) or 60 <= len(obj) <= 70) and isinstance(chs, (dict, list)):
                chapters_of({"chapters": chs}, bn)
        return
    for d in obj if isinstance(obj, list) else []:
        if not isinstance(d, dict):
            continue
        if "chapters" in d:
            chapters_of(d, book_name(d))
        else:                                                         # flat list of verse rows
            low = {k.lower(): v for k, v in d.items()}
            bn = book_name(low)
            c = low.get("chapter", low.get("c"))
            v = low.get("verse", low.get("v"))
            t = low.get("text", low.get("t"))
            if bn is not None and c is not None and v is not None:
                _add(books, bn, c, v, t)


def _from_sqlite(path, books):
    con = sqlite3.connect(path)
    try:
        tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
        low = {t.lower(): t for t in tables}
        verse_tabs = [t for t in tables if t.lower().endswith("_verses") or t.lower() in ("verses", "bible")]
        if not verse_tabs:
            verse_tabs = [t for t in tables if t.lower().startswith("t_")]
        verse_tabs.sort(key=lambda t: (("kjv" not in t.lower()), len(t)))
        for vt in verse_tabs:
            cols = [r[1].lower() for r in con.execute(f'pragma table_info("{vt}")')]
            bcol = next((c for c in ("book_id", "book", "b") if c in cols), None)
            ccol = next((c for c in ("chapter", "c") if c in cols), None)
            vcol = next((c for c in ("verse", "v") if c in cols), None)
            tcol = next((c for c in ("text", "t") if c in cols), None)
            if not (bcol and ccol and vcol and tcol):
                continue
            names = {}
            prefix = vt[: -len("_verses")] if vt.lower().endswith("_verses") else None
            for cand in ([f"{prefix}_books"] if prefix else []) + ["books", "key_english"]:
                if cand.lower() in low:
                    bt = low[cand.lower()]
                    bcols = [r[1].lower() for r in con.execute(f'pragma table_info("{bt}")')]
                    idc = "id" if "id" in bcols else ("b" if "b" in bcols else bcols[0])
                    nmc = "name" if "name" in bcols else ("n" if "n" in bcols else None)
                    if nmc:
                        names = {r[0]: r[1] for r in con.execute(f'select "{idc}", "{nmc}" from "{bt}"')}
                    break
            for b, c, v, t in con.execute(f'select "{bcol}","{ccol}","{vcol}","{tcol}" from "{vt}"'):
                bname = names.get(b, b)
                _add(books, bname if isinstance(bname, str) else int(bname), c, v, t)
            if books:
                return
    finally:
        con.close()


def _from_text(text, books):
    pat = re.compile(r"^\s*(?P<b>(?:[1-3]|I{1,3})?\s*[^\W\d_][^\W\d_ .'\u2019\-]*(?: [^\W\d_][^\W\d_.'\u2019\-]*)*\.?)\s+(?P<c>\d+):(?P<v>\d+)[\s\t]+(?P<t>.+?)\s*$")
    rows = list(csv.reader(io.StringIO(text), delimiter="\t" if text.count("\t") > text.count(",") else ","))
    head = [h.strip().lower() for h in rows[0]] if rows else []
    if rows and "text" in head and any(h in head for h in ("book", "book_id", "b")):          # CSV with a header
        ib = next(head.index(h) for h in ("book", "book_id", "b") if h in head)
        ic, iv, it = (head.index(next(h for h in a if h in head)) for a in (("chapter", "c"), ("verse", "v"), ("text", "t")))
        for r in rows[1:]:
            if len(r) > max(ib, ic, iv, it):
                b = r[ib].strip()
                _add(books, int(b) if b.isdigit() else b, r[ic], r[iv], r[it])
        return
    for line in text.splitlines():
        m = pat.match(line)
        if m:
            _add(books, m.group("b"), m.group("c"), m.group("v"), m.group("t"))


def load_bible_bytes(data, filename):
    """Read a Bible from the bytes of a JSON, CSV/TXT or SQLite file -> (books dict)."""
    books = {}
    _PARSE.clear()
    if data[:15] == b"SQLite format 3":
        fd, tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            with open(tmp, "wb") as f:
                f.write(data)
            _from_sqlite(tmp, books)
        finally:
            os.remove(tmp)
        _PARSE["names"], _PARSE["skipped"] = _place_by_order(books)
        return books
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):                                # saved by Notepad as "Unicode"
        text = data.decode("utf-16", errors="replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")                     # an older Windows file with accents
    if text.lstrip()[:1] in "[{":
        _from_json(json.loads(text), books)
    else:
        _from_text(text, books)
    _PARSE["names"], _PARSE["skipped"] = _place_by_order(books)
    return books


BIBLE = Bible()                       # the version currently selected
BIBLES = {}                           # every loaded version, by id
ACTIVE = {"id": None, "compare": None}


def slug_id(s):
    return re.sub(r"[^A-Za-z0-9]+", "", s or "").upper()[:12] or "BIBLE"


def get_bible(vid=None):
    return BIBLES.get(vid) or BIBLE


def set_active(vid):
    global BIBLE
    BIBLE = BIBLES[vid]
    ACTIVE["id"] = vid


def save_choice():
    SETTINGS["bible_active"], SETTINGS["bible_compare"] = ACTIVE["id"], ACTIVE["compare"]
    _write(SETTINGS_PATH, SETTINGS)


def load_versions():
    global BIBLE
    os.makedirs(BIBLES_DIR, exist_ok=True)
    for fn in sorted(os.listdir(BIBLES_DIR)):
        if fn.endswith(".json"):
            try:
                with open(os.path.join(BIBLES_DIR, fn), encoding="utf8") as f:
                    d = json.load(f)
                b = Bible(d["id"], d["abbr"], d["name"])
                b.set(d["name"], {bk: {int(c): {int(v): t for v, t in vs.items()} for c, vs in chs.items()}
                                  for bk, chs in d["books"].items()})
                b.names = {k: str(v) for k, v in (d.get("names") or {}).items() if k in CANON}
                register_names(b)
                BIBLES[b.id] = b
            except (OSError, ValueError, KeyError):
                pass
    if not BIBLES and os.path.exists(BIBLE_PATH):                   # the single Bible saved by an earlier version
        old = Bible()
        old.load_cache()
        if old.loaded:
            vid = slug_id(os.path.splitext(old.name)[0])
            b = Bible(vid, vid, old.name)
            b.set(old.name, old.books)
            b.save()
            BIBLES[vid] = b
    if BIBLES:
        act = SETTINGS.get("bible_active")
        set_active(act if act in BIBLES else next(iter(BIBLES)))
        cmp_ = SETTINGS.get("bible_compare")
        ACTIVE["compare"] = cmp_ if cmp_ in BIBLES and cmp_ != ACTIVE["id"] else None


def split_version(seg):
    """'john 3:16 nkjv' / 'john 3:16 (NKJV)' / 'john 3:16 in NKJV' -> ('john 3:16', 'NKJV')."""
    toks = seg.strip().split()
    if len(toks) < 2:
        return seg, None
    last = toks[-1].strip("()[],.").lower()
    for vid, b in BIBLES.items():
        if last in (vid.lower(), b.abbr.lower()):
            rest = toks[:-1]
            if rest and rest[-1].lower() in ("in", "version"):
                rest = rest[:-1]
            if any(ch.isdigit() for ch in " ".join(rest)):
                return " ".join(rest), vid
    return seg, None


def parse_versioned(q):
    """Like parse_query, but each reference may end with a version: -> [(book, ranges, label, version id or None)]."""
    out = []
    for seg in re.split(r"[;\n]", q or ""):
        if not seg.strip():
            continue
        rest, vid = split_version(seg)
        for book, ranges, label in parse_query(rest):
            out.append((book, ranges, label, vid))
    if not out:
        raise ValueError("Type a scripture, for example 'John 3:16'.")
    return out


def paginate(verses, maxch):
    """Split verses into screens of roughly maxch characters (never splitting a verse)."""
    pages, cur, size = [], [], 0
    for v in verses:
        n = len(v["t"]) + 4
        if cur and size + n > maxch:
            pages.append(cur)
            cur, size = [], 0
        cur.append(v)
        size += n
    if cur:
        pages.append(cur)
    return pages


# =============================================================================
#  3. LIVE STATE (what is on screen, the queue, the timer)
# =============================================================================
LOCK = threading.RLock()
COND = threading.Condition()
VER = [1]
LAST_SEEN = [time.time()]

DEFAULT_SETTINGS = {"theme": "dark", "font": "Segoe UI", "vnums": False, "maxch": 520, "align": "center", "view": "verse",
                    "show_version": True, "splash": True, "setup_done": False, "last_backup": 0, "themes": [], "media": [], "upd_check": True, "upd_skip": "", "lay_scr": "full", "lay_sly": "full", "hear_ref": "auto", "hear_txt": "ask", "autoadv": "off", "lw_ref_pos": "below", "lw_ref_size": 60, "lw_ref_align": "right", "lw_pos": "bottom", "lw_edge": 4, "lw_h": 20, "lw_op": 86, "lt_maxch": 200}
SETTINGS = dict(DEFAULT_SETTINGS)
LIVE = {"mode": "blank", "label": "", "qid": None, "page": 0, "pagecount": 0, "text": [], "scale": 1.0,
        "book": None, "chapter": None, "verse": None, "pstart": None, "pend": None, "plabel": "",
        "vid": None, "ver": "", "ver2": "", "text2": [], "media": None, "mlay": False, "slide": None, "last": "",
        "cam": {"on": False, "layout": "full", "corner": "br", "size": 30, "audio": False, "mirror": False, "video": "", "mic": ""}}
LIVE_PAGES = []
PASSAGE = {"book": None, "label": "", "verses": [], "qid": None, "ranges": None}
RECENT = []
HIST = []                       # scriptures that were on screen before the current one (newest first)
OUT_SEEN = {}
QUEUE = []
RUNSHEET = {"items": []}
TIMER = {"idx": -1, "starts": [], "extra": {}, "anchor": None}
LAN = {"on": False, "url": "", "server": None}
_next_id = [1]


def new_id():
    _next_id[0] += 1
    return _next_id[0]


def bump():
    with COND:
        VER[0] += 1
        COND.notify_all()


def _read(path, default):
    try:
        with open(path, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(path, data):
    try:
        with open(path, "w", encoding="utf8") as f:
            json.dump(data, f, indent=1)
    except OSError:
        pass


def init_state():
    SETTINGS.update(_read(SETTINGS_PATH, {}))
    rs = _read(RUNSHEET_PATH, {"items": []})
    RUNSHEET["items"] = rs.get("items", [])
    RUNSHEET["auto"], RUNSHEET["rehearsal"] = rs.get("auto", True), rs.get("rehearsal", False)
    RUNSHEET["stage_warn"] = rs.get("stage_warn", False)
    for it in RUNSHEET["items"]:
        _next_id[0] = max(_next_id[0], int(it.get("id", 0)))
    QUEUE[:] = _read(QUEUE_PATH, [])
    for q in QUEUE:
        _next_id[0] = max(_next_id[0], int(q.get("id", 0)))
    load_versions()


def save_queue():
    _write(QUEUE_PATH, QUEUE)


def vref(book, c, v):
    return _ref_label(book, [(c, v, c, v)])


def _vid():
    return LIVE.get("vid") or ACTIVE["id"]


def _vtext(bible, book, c, v):
    t = bible.books.get(book, {}).get(c, {}).get(v)
    return t if t is not None else f"[this verse is not in {bible.abbr}]"


def _second(book, verses):
    """The same verses in the 'compare with' version (empty when comparing is off)."""
    cid = ACTIVE["compare"]
    if not cid or cid not in BIBLES or cid == _vid():
        return tr_verses(verses)
    other = BIBLES[cid]
    return [{"c": x["c"], "n": x["n"], "t": _vtext(other, book, x["c"], x["n"])} for x in verses], other.abbr


def show_cursor(book, c, v):
    """One verse on the screen. Inside the typed passage it counts (2/3); past its end it is just 'reading on'."""
    verses = PASSAGE["verses"]
    idx = next((i for i, x in enumerate(verses) if PASSAGE["book"] == book and x["c"] == c and x["n"] == v), None)
    main = get_bible(_vid())
    one = [{"c": c, "n": v, "t": _vtext(main, book, c, v)}]
    t2, v2 = _second(book, one)
    LIVE.update(mode="scripture", label=vref(book, c, v), book=book, chapter=c, verse=v, text=one, text2=t2,
                ver=main.abbr, ver2=v2,
                page=idx if idx is not None else 0, pagecount=len(verses) if idx is not None else 0)
    bump()
    pp_sync()


def _page_limit():
    """Most characters on one screen. A lower-third bar holds less, so it has its own (smaller) limit."""
    full = int(SETTINGS.get("maxch", 520))
    return min(full, int(SETTINGS.get("lt_maxch", 200))) if SETTINGS.get("lay_scr") == "lower" else full


def redraw_live():
    """Draw the scripture on the screen again after a display setting changed, staying on the same verse."""
    global LIVE_PAGES
    if LIVE["mode"] != "scripture" or not LIVE.get("book") or not PASSAGE.get("verses"):
        bump()
        return
    if SETTINGS.get("view", "verse") == "verse" or not LIVE_PAGES:
        show_cursor(LIVE["book"], LIVE["chapter"], LIVE["verse"])
        return
    first = LIVE["text"][0] if LIVE.get("text") else None
    LIVE_PAGES = paginate(PASSAGE["verses"], _page_limit())
    p = 0
    if first:
        p = next((i for i, pg in enumerate(LIVE_PAGES) if any(x["c"] == first["c"] and x["n"] == first["n"] for x in pg)), 0)
    LIVE["pagecount"] = len(LIVE_PAGES)
    set_page(p)


def show_passage(label, verses, qid=None, book=None, vid=None, ranges=None):
    """Put a passage on the screen: one verse at a time (default) or several verses per screen."""
    global LIVE_PAGES
    if LIVE.get("mode") == "scripture" and LIVE.get("plabel") and (LIVE["plabel"], LIVE.get("vid")) != (label, vid):
        old = LIVE["plabel"] + (f" {BIBLES[LIVE['vid']].abbr}" if LIVE.get("vid") in BIBLES else "")
        HIST[:] = [x for x in HIST if x["q"] != old]
        HIST.insert(0, {"q": old, "label": LIVE["plabel"]})
        del HIST[8:]
    PASSAGE.update(book=book, label=label, verses=verses, qid=qid, ranges=ranges)
    first, last = verses[0], verses[-1]
    LIVE.update(qid=qid, scale=1.0, plabel=label, pstart=[first["c"], first["n"]], pend=[last["c"], last["n"]], vid=vid)
    if SETTINGS.get("view", "verse") == "verse":
        LIVE_PAGES = []
        show_cursor(book, first["c"], first["n"])
        return
    LIVE_PAGES = paginate(verses, _page_limit())
    main = get_bible(_vid())
    t2, v2 = _second(book, LIVE_PAGES[0])
    LIVE.update(mode="scripture", label=label, book=book, chapter=first["c"], verse=first["n"], page=0,
                pagecount=len(LIVE_PAGES), text=LIVE_PAGES[0], text2=t2, ver=main.abbr, ver2=v2)
    bump()
    pp_sync()


def set_page(p):
    p = max(0, min(len(LIVE_PAGES) - 1, p))
    t2, v2 = _second(PASSAGE["book"], LIVE_PAGES[p])
    LIVE.update(page=p, text=LIVE_PAGES[p], text2=t2, ver2=v2)
    bump()
    pp_sync()


def queue_index(qid):
    return next((i for i, q in enumerate(QUEUE) if q["id"] == qid), -1)


def show_queue_item(i):
    q = QUEUE[i]
    book, ranges, label = parse_query(q["q"])[0]
    vid = q.get("ver") if q.get("ver") in BIBLES else None
    show_passage(q["label"], get_bible(vid or ACTIVE["id"]).verses(book, ranges), q["id"], book, vid, ranges)


def rerender():
    """Redraw what is on screen after the Bible version (or comparison) changed."""
    if LIVE["mode"] != "scripture" or not PASSAGE["verses"] or PASSAGE["ranges"] is None:
        bump()
        return
    cur, cb = (LIVE["chapter"], LIVE["verse"]), LIVE["book"]
    try:
        verses = get_bible(_vid()).verses(PASSAGE["book"], PASSAGE["ranges"])
    except ValueError:
        verses = PASSAGE["verses"]
    show_passage(PASSAGE["label"], verses, PASSAGE["qid"], PASSAGE["book"], LIVE.get("vid"), PASSAGE["ranges"])
    if SETTINGS.get("view", "verse") == "verse" and cb in get_bible(_vid()).books \
            and cur[1] in get_bible(_vid()).books[cb].get(cur[0], {}):
        show_cursor(cb, *cur)


def api_bible_set(req):
    if req.get("active"):
        if req["active"] not in BIBLES:
            raise ValueError("That Bible version is not loaded.")
        set_active(req["active"])
        LIVE["vid"] = None
        if ACTIVE["compare"] == req["active"]:
            ACTIVE["compare"] = None
    if "compare" in req:
        c = req["compare"]
        ACTIVE["compare"] = c if c in BIBLES and c != ACTIVE["id"] else None
    save_choice()
    rerender()
    return {"ok": True}


def api_bible_remove(req):
    global BIBLE
    vid = req.get("id")
    if vid not in BIBLES:
        raise ValueError("That Bible version is not loaded.")
    BIBLES.pop(vid)
    try:
        os.remove(os.path.join(BIBLES_DIR, vid + ".json"))
    except OSError:
        pass
    if ACTIVE["id"] == vid:
        if BIBLES:
            set_active(next(iter(BIBLES)))
        else:
            BIBLE, ACTIVE["id"] = Bible(), None
    if ACTIVE["compare"] not in BIBLES or ACTIVE["compare"] == ACTIVE["id"]:
        ACTIVE["compare"] = None
    for q in QUEUE:
        if q.get("ver") == vid:
            q["ver"], q["verlabel"] = None, ""
    LIVE["vid"] = None
    save_queue()
    save_choice()
    rerender()
    return {"ok": True}


def need_bible():
    if not BIBLE.loaded:
        raise ValueError("Load a Bible file first (open Settings, then Bible).")


SEARCH_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "is", "it", "that", "for", "with", "as", "be", "on", "at", "by",
               "this", "he", "his", "him", "i", "you", "my", "me", "not", "but", "are", "was", "were", "unto", "shall", "thou",
               "thee", "thy", "ye", "they", "them", "their", "which", "who", "all", "from", "have", "had", "hath",
               "el", "la", "los", "las", "un", "una", "y", "de", "del", "que", "en", "se", "por", "con", "su", "le", "les", "des", "et", "est",
               "du", "un", "une", "qui", "dans", "pour", "au", "aux", "na", "ya", "wa", "kwa", "ni"}


def search_words(q, vids, limit=40):
    """Find verses containing all the important words (a word may be the start of a longer one: 'believ' finds 'believeth')."""
    phrase = " ".join(re.findall(r"[a-z']+", _fold(q)))
    words = [w for w in phrase.split() if len(w) > 1]
    if not words:
        raise ValueError("Type a few words to search for.")
    must = [w for w in words if w not in SEARCH_STOP] or words
    pats = [(re.compile(r"\b" + re.escape(w)), re.compile(r"\b" + re.escape(w) + r"\b")) for w in must]
    hits = []
    for vid in vids:
        bible = BIBLES[vid]
        for bi, book in enumerate(CANON):
            for c, vs in (bible.books.get(book) or {}).items():
                for v, text in vs.items():
                    low = bible._fc.get((book, c, v))
                    if low is None:
                        low = bible._fc[(book, c, v)] = _fold(text)
                    got = [(p.search(low), w.search(low)) for p, w in pats]
                    n = sum(1 for a, _ in got if a)
                    if n < len(pats) and not (len(pats) >= 3 and n >= len(pats) - 1):
                        continue
                    score = sum((2 if w else 1) for a, w in got if a) - (len(pats) - n) * 3
                    if len(words) > 1 and phrase in re.sub(r"[^a-z' ]", " ", low):
                        score += 8
                    score -= len(text) / 3000
                    hits.append((-score, bi, c, v, vid, text))
    hits.sort()
    out = []
    for neg, bi, c, v, vid, text in hits[:limit]:
        out.append({"label": vref(CANON[bi], c, v), "ver": BIBLES[vid].abbr, "vid": vid, "text": text, "book": CANON[bi], "c": c, "n": v})
    return out, len(hits), words


def api_search(req):
    need_bible()
    vids = list(BIBLES) if req.get("scope") == "all" else [ACTIVE["id"]]
    results, total, words = search_words(req.get("q", ""), vids, int(req.get("limit", 40)))
    return {"ok": True, "results": results, "total": total, "words": words,
            "multi": len(BIBLES) > 1, "active": ACTIVE["id"]}


def api_lookup(req):
    need_bible()
    out = []
    for book, ranges, label, vid in parse_versioned(req.get("q", "")):
        bb = get_bible(vid or ACTIVE["id"])
        vs = bb.verses(book, ranges)
        out.append({"label": label, "count": len(vs), "pages": len(paginate(vs, int(SETTINGS["maxch"]))),
                    "ver": bb.abbr if vid else "",
                    "preview": " ".join(v["t"] for v in vs[:3])[:260]})
    return {"ok": True, "items": out}


def _queue_entry(label, n, vid):
    return {"id": new_id(), "q": label, "label": label, "n": n, "ver": vid, "verlabel": BIBLES[vid].abbr if vid in BIBLES else ""}


def api_show(req):
    need_bible()
    if req.get("qid") is not None:
        i = queue_index(int(req["qid"]))
        if i < 0:
            raise ValueError("That item is no longer in the queue.")
        show_queue_item(i)
        return {"ok": True}
    parsed = parse_versioned(req.get("q", ""))
    resolved = [(b, r, lab, get_bible(vid or ACTIVE["id"]).verses(b, r), vid) for b, r, lab, vid in parsed]
    if len(resolved) > 1 or req.get("add"):
        ids = []
        for b, r, lab, vs, vid in resolved:
            e = _queue_entry(lab, len(vs), vid)
            QUEUE.append(e)
            ids.append(e["id"])
        save_queue()
        b, r, lab, vs, vid = resolved[0]
        show_passage(lab, vs, ids[0], b, vid, r)
    else:
        b, r, lab, vs, vid = resolved[0]
        show_passage(lab, vs, None, b, vid, r)
        chip = lab + (f" {BIBLES[vid].abbr}" if vid in BIBLES else "")
        RECENT[:] = [x for x in RECENT if x["q"] != chip]
        RECENT.insert(0, {"q": chip, "label": chip})
        del RECENT[12:]
        bump()
    return {"ok": True}


def api_prevscr(req):
    """Bring back the scripture that was on screen before this one (press again to flip back)."""
    if not HIST:
        raise ValueError("There is no earlier scripture to go back to.")
    return api_show({"q": HIST[0]["q"]})


def api_queue_add(req):
    need_bible()
    for b, r, lab, vid in parse_versioned(req.get("q", "")):
        vs = get_bible(vid or ACTIVE["id"]).verses(b, r)
        QUEUE.append(_queue_entry(lab, len(vs), vid))
    save_queue()
    bump()
    return {"ok": True}


def api_queue_edit(req):
    cmd, qid = req.get("cmd"), req.get("id")
    if cmd == "clear":
        QUEUE.clear()
    else:
        i = queue_index(int(qid))
        if i >= 0:
            if cmd == "remove":
                QUEUE.pop(i)
            elif cmd in ("up", "down"):
                j = i - 1 if cmd == "up" else i + 1
                if 0 <= j < len(QUEUE):
                    QUEUE[i], QUEUE[j] = QUEUE[j], QUEUE[i]
    save_queue()
    bump()
    return {"ok": True}


def _item_step(step):
    need_bible()
    i = queue_index(LIVE["qid"]) if LIVE["qid"] is not None else -1
    j = i + step if i >= 0 else (0 if step > 0 else len(QUEUE) - 1)
    if 0 <= j < len(QUEUE):
        show_queue_item(j)


def api_step(req):
    what = req.get("what")
    if what in ("item+", "item-"):
        _item_step(1 if what == "item+" else -1)
        return {"ok": True}
    if LIVE["mode"] == "slide":
        return slide_step(what)
    if LIVE["mode"] != "scripture":                              # nothing on screen: Next starts the queue
        if what == "next":
            _item_step(1)
        return {"ok": True}
    if SETTINGS.get("view", "verse") == "group" or what in ("page+", "page-"):
        if what in ("next", "page+", "verse+") and LIVE["page"] + 1 < LIVE["pagecount"]:
            set_page(LIVE["page"] + 1)
        elif what in ("prev", "page-", "verse-") and LIVE["page"] > 0:
            set_page(LIVE["page"] - 1)
        elif what == "next":
            _item_step(1)
        return {"ok": True}
    b, c, v = LIVE["book"], LIVE["chapter"], LIVE["verse"]
    at_end = LIVE["pagecount"] > 0 and LIVE["page"] == LIVE["pagecount"] - 1
    if what == "next" and at_end:                                # end of this passage: go on to the next queued one
        i = queue_index(LIVE["qid"]) if LIVE["qid"] is not None else -1
        if i >= 0 and i + 1 < len(QUEUE):
            show_queue_item(i + 1)
            return {"ok": True}
    cur = get_bible(_vid())
    try:
        if what in ("next", "verse+"):
            n = cur.nxt(b, c, v)
        elif what in ("prev", "verse-"):
            n = cur.prv(b, c, v)
        else:
            n = None
    except KeyError:
        n = None
    if n:
        show_cursor(*n)
    return {"ok": True}


def api_goto(req):
    need_bible()
    book, c, v = req.get("book"), int(req.get("c")), int(req.get("n"))
    cur = get_bible(_vid())
    if book not in cur.books or v not in cur.books[book].get(c, {}):
        raise ValueError("That verse was not found.")
    LIVE.update(qid=LIVE["qid"] if PASSAGE["book"] == book else None)
    show_cursor(book, c, v)
    return {"ok": True}


def api_clear(req):
    """Clear one layer at a time: the words (scripture, lyrics, slides), the background video or picture, the camera, or all of them."""
    layer = req.get("layer", "text")
    if layer not in ("text", "media", "cam", "all"):
        raise ValueError("Unknown layer.")
    if layer in ("text", "all"):
        api_display({"mode": "blank"})
    with LOCK:
        if layer in ("media", "all"):
            LIVE["mlay"] = False
        if layer in ("cam", "all"):
            LIVE["cam"]["on"] = False
        bump()
    return {"ok": True}


def api_display(req):
    mode = req.get("mode")
    if mode in ("blank", "black") and QPP[0]:
        QPP[0] = False
        threading.Thread(target=_pp_clear_quiet, daemon=True).start()
    if mode in ("blank", "black"):
        if LIVE["mode"] in ("scripture", "slide"):
            LIVE["last"] = LIVE["mode"]
        LIVE.update(mode=mode, qid=LIVE["qid"])
    elif mode == "resume":
        last = LIVE.get("last")
        if last == "slide" and LIVE.get("slide"):
            LIVE.update(mode="slide")
        elif LIVE_PAGES or PASSAGE["verses"]:
            LIVE.update(mode="scripture")
    bump()
    pp_sync()
    return {"ok": True}


def api_scale(req):
    LIVE["scale"] = round(max(0.5, min(1.6, LIVE["scale"] + float(req.get("delta", 0)))), 2)
    if req.get("reset"):
        LIVE["scale"] = 1.0
    bump()
    return {"ok": True}


def api_layout(req):
    """Choose whether scripture / song lyrics fill the screen or sit in a lower-third bar."""
    redo = False
    for k in ("lay_scr", "lay_sly"):
        if req.get(k) in ("full", "lower") and SETTINGS.get(k) != req[k]:
            SETTINGS[k] = req[k]
            redo = redo or k == "lay_scr"                                  # only scripture needs redrawing; lyrics never touch it
    if req.get("lw_pos") in ("top", "bottom"):
        SETTINGS["lw_pos"] = req["lw_pos"]
    if "lw_edge" in req:
        SETTINGS["lw_edge"] = max(0, min(15, int(req["lw_edge"])))
    for k, ok in (("lw_ref_pos", ("above", "below")), ("lw_ref_align", ("left", "center", "right"))):
        if req.get(k) in ok:
            SETTINGS[k] = req[k]
    for k, lo, hi in (("lw_ref_size", 25, 150),):
        if k in req:
            SETTINGS[k] = max(lo, min(hi, int(req[k])))
    if "lw_h" in req:
        SETTINGS["lw_h"] = max(10, min(45, int(req["lw_h"])))
    if "lw_op" in req:
        SETTINGS["lw_op"] = max(0, min(100, int(req["lw_op"])))
    _write(SETTINGS_PATH, SETTINGS)
    if redo:
        redraw_live()
    else:
        bump()
    return {"ok": True}


def api_settings(req):
    for k in DEFAULT_SETTINGS:
        if k in req:
            SETTINGS[k] = req[k]
    SETTINGS["maxch"] = max(40, min(3000, int(SETTINGS["maxch"])))
    SETTINGS["lt_maxch"] = max(40, min(3000, int(SETTINGS.get("lt_maxch") or 200)))
    _write(SETTINGS_PATH, SETTINGS)
    redraw_live()                                                        # same verse, drawn the new way
    return {"ok": True}


# ---- run-sheet and timer ----------------------------------------------------
def _hhmm(s):
    m = re.match(r"^\s*(\d{1,2})[:.](\d{2})\s*([ap]m?)?\s*$", s or "", re.I)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    ap = (m.group(3) or "").lower()
    if ap.startswith("p") and h < 12:
        h += 12
    if ap.startswith("a") and h == 12:
        h = 0
    return h * 60 + mi if h < 24 and mi < 60 else None


def import_runsheet(text):
    """'6:00am - 6:03am Opening prayer' / 'Praise and worship - 30 min' lines -> items."""
    items = []
    tm = r"(\d{1,2}[:.]\d{2}\s*(?:[ap]m?)?)"
    for line in text.splitlines():
        line = line.strip(" \t-\u2013\u2022*")
        if not line:
            continue
        m = re.match(rf"^{tm}\s*[-\u2013\u2014to]+\s*{tm}\s*[-\u2013:|]?\s*(.*)$", line, re.I)
        if m:
            a, b = _hhmm(m.group(1)), _hhmm(m.group(2))
            if a is not None and b is not None:
                mins = (b - a) % 1440
                items.append({"title": m.group(3).strip() or "Item", "min": mins, "start": f"{a // 60:02d}:{a % 60:02d}"})
                continue
        m = re.match(rf"^(.*?)[\s:\-\u2013|]+(\d+(?:\.\d+)?)\s*(?:min(?:ute)?s?|m)\b\s*$", line, re.I) or \
            re.match(r"^(\d+(?:\.\d+)?)\s*(?:min(?:ute)?s?|m)\b[\s:\-\u2013|]*(.*)$", line, re.I)
        if m:
            g = m.groups()
            title, mins = (g[0], g[1]) if not re.fullmatch(r"\d+(?:\.\d+)?", g[0].strip()) else (g[1], g[0])
            items.append({"title": title.strip() or "Item", "min": float(mins), "start": None})
            continue
        m = re.match(rf"^{tm}\s*[-\u2013:|]?\s*(.*)$", line, re.I)
        if m and _hhmm(m.group(1)) is not None:                          # "6:00am Opening prayer": length = until the next start
            a = _hhmm(m.group(1))
            items.append({"title": m.group(2).strip() or "Item", "min": 0, "start": f"{a // 60:02d}:{a % 60:02d}"})
            continue
        items.append({"title": line, "min": 5, "start": None})
    for i, it in enumerate(items[:-1]):                                  # fill lengths from the next start time
        nxt = items[i + 1]["start"]
        if it["min"] == 0 and it["start"] and nxt:
            it["min"] = (_hhmm(nxt) - _hhmm(it["start"])) % 1440
    for it in items:
        if it["min"] == 0:
            it["min"] = 5
    return items


def api_runsheet(req):
    if "text" in req:
        items = import_runsheet(req["text"])
    else:
        items = []
        for it in req.get("items", []):
            if str(it.get("title", "")).strip():
                st = _hhmm(it.get("start")) if it.get("start") else None
                items.append({"title": str(it["title"]).strip(), "min": max(0.1, float(it.get("min") or 1)),
                              "start": f"{st // 60:02d}:{st % 60:02d}" if st is not None else None,
                              "id": it.get("id"), "actions": clean_actions(it.get("actions"))})
    for it in items:
        if not it.get("id"):
            it["id"] = new_id()
    RUNSHEET["items"] = items
    _write(RUNSHEET_PATH, RUNSHEET)
    TIMER.update(idx=-1, starts=[], extra={}, anchor=None)
    bump()
    return {"ok": True, "count": len(items)}


STAGE_SENT = {"idx": None, "done": set(), "auto_shown": False}
WARNINGS = [(300, "5 minutes left"), (120, "2 minutes left"), (60, "1 minute left"), (0, "Time is up")]


def stage_tick():
    items, idx = RUNSHEET["items"], TIMER["idx"]
    on = RUNSHEET.get("stage_warn") and PP["enabled"] and PP["connected"] and not RUNSHEET.get("rehearsal")
    if not on or idx < 0 or idx >= len(items) or not TIMER["starts"] or TIMER["starts"][idx] is None:
        if STAGE_SENT["auto_shown"] and (not on or idx < 0 or idx >= len(items)):
            STAGE_SENT["auto_shown"] = False
            pp_call("DELETE", "/v1/stage/message", log=False)
        STAGE_SENT["idx"], STAGE_SENT["done"] = None, set()
        return
    if STAGE_SENT["idx"] != idx:                                   # a new item began
        if STAGE_SENT["auto_shown"]:
            STAGE_SENT["auto_shown"] = False
            pp_call("DELETE", "/v1/stage/message", log=False)
        STAGE_SENT["idx"], STAGE_SENT["done"] = idx, set()
    it = items[idx]
    dur = it["min"] * 60 + TIMER["extra"].get(str(it["id"]), 0)
    remaining = dur - (time.time() - TIMER["starts"][idx])
    for thr, text in sorted(WARNINGS):                             # smallest (most urgent) first
        if remaining <= thr and thr not in STAGE_SENT["done"]:
            STAGE_SENT["done"].update(t for t, _ in WARNINGS if t >= thr)
            if thr < dur or thr == 0:
                pp_call("PUT", "/v1/stage/message", f"{it['title']}: {text}")
                STAGE_SENT["auto_shown"] = True
                ev(it["title"], f"Stage message: {text}", True, "automatic")
                if thr:
                    threading.Timer(10, lambda: STAGE_SENT["auto_shown"] and pp_call("DELETE", "/v1/stage/message", log=False)).start()
            break


def stage_watch():
    """While the service timer runs, tell the stage screens when an item is nearly out of time."""
    while True:
        time.sleep(1)
        try:
            stage_tick()
        except Exception:                                          # noqa: BLE001 - never stop the watcher
            pass


def api_timer(req):
    cmd, items, now = req.get("cmd"), RUNSHEET["items"], time.time()
    if cmd == "options":
        RUNSHEET["auto"] = bool(req.get("auto", True))
        RUNSHEET["rehearsal"] = bool(req.get("rehearsal", False))
        RUNSHEET["stage_warn"] = bool(req.get("stage_warn", False))
        _write(RUNSHEET_PATH, RUNSHEET)
        bump()
        return {"ok": True}
    auto = RUNSHEET.get("auto", True)
    if cmd == "run":
        fire(int(req.get("idx", -1)))
        return {"ok": True}
    if cmd == "reset":
        TIMER.update(idx=-1, starts=[], extra={}, anchor=None)
    elif not items:
        raise ValueError("Add the order of service first (Edit run-sheet).")
    elif cmd == "start":
        anchor = now
        st = _hhmm(items[0].get("start")) if items[0].get("start") else None
        if st is not None:
            t = time.localtime(now)
            anchor = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, st // 60, st % 60, 0, 0, 0, -1))
            if abs(now - anchor) > 1800:                 # started far from the planned time (a rehearsal): count from now
                anchor = now
        TIMER.update(idx=0, starts=[now] + [None] * (len(items) - 1), extra={}, anchor=anchor)
        if auto:
            fire(0)
    elif TIMER["idx"] < 0:
        raise ValueError("Press Start first.")
    elif cmd == "next":
        TIMER["idx"] = min(len(items), TIMER["idx"] + 1)
        if TIMER["idx"] < len(items):
            TIMER["starts"] += [None] * (len(items) - len(TIMER["starts"]))
            TIMER["starts"][TIMER["idx"]] = now
            if auto:
                fire(TIMER["idx"])
    elif cmd == "prev" and TIMER["idx"] > 0:
        TIMER["idx"] -= 1
        if auto:
            fire(TIMER["idx"])
    elif cmd == "extend" and 0 <= TIMER["idx"] < len(items):
        k = str(items[TIMER["idx"]]["id"])
        TIMER["extra"][k] = TIMER["extra"].get(k, 0) + int(req.get("sec", 60))
    bump()
    return {"ok": True}


# ---- actions attached to run-sheet items --------------------------------------
EVENTS = []


def ev(title, detail, ok=True, note=""):
    EVENTS.insert(0, {"t": time.strftime("%H:%M:%S"), "title": title, "detail": detail, "ok": ok, "note": note})
    del EVENTS[30:]
    bump()


def describe_action(a):
    t, n = a.get("type"), a.get("name") or ""
    return {"scripture": f"Show scripture: {a.get('q', '')}", "clear_scripture": "Clear the scripture screen",
            "pp_present": f"ProPresenter: open {n}", "pp_look": f"ProPresenter: look {n}",
            "pp_macro": f"ProPresenter: macro {n}", "pp_media": f"ProPresenter: play {n}",
            "pp_timer": f"ProPresenter: {a.get('op', 'start')} timer {n}",
            "pp_stage_msg": f"Stage message: {a.get('text', '')}", "pp_stage_clear": "Stage message: hide",
            "pp_capture": f"ProPresenter: {a.get('op', 'start')} recording / stream",
            "pp_stage_layout": f"Stage layout: {n}",
            "pp_clear": f"ProPresenter: clear {a.get('layer', 'all')}",
            "pp_announce": f"ProPresenter: announcements {a.get('op', 'next')}",
            "app_media": "Show on our screen: " + n}.get(t, str(t))


ANN_PATHS = {"next": ["/v1/trigger/announcement/next", "/v1/announcement/next/trigger", "/v1/announcement/next"],
             "prev": ["/v1/trigger/announcement/previous", "/v1/announcement/previous/trigger", "/v1/announcement/previous"]}


def announce(op):
    """Next / previous announcement slide. Different ProPresenter builds name this call differently, so try each known name."""
    if op not in ANN_PATHS:
        raise ValueError("Unknown announcement action.")
    last = None
    for path in ANN_PATHS[op]:
        try:
            pp_call("GET", path)
            return path
        except ValueError as e:
            last = e
    raise ValueError("ProPresenter would not move the announcements on (" + str(last) + "). Is an announcement playing?")


def run_action(a):
    t, q = a.get("type"), (lambda v: quote(str(v), safe=""))
    if t == "scripture":
        with LOCK:
            api_show({"q": a.get("q", "")})
        return
    if t == "clear_scripture":
        with LOCK:
            api_display({"mode": "blank"})
        return
    if t == "app_media":
        with LOCK:
            api_media_show({"id": a.get("id"), "loop": a.get("loop", False)})
        return
    if not PP["enabled"]:
        raise ValueError("ProPresenter is not turned on.")
    if t == "pp_present":
        pp_call("GET", f"/v1/presentation/{q(a['id'])}/trigger")
    elif t == "pp_look":
        pp_call("GET", f"/v1/look/{q(a['id'])}/trigger")
    elif t == "pp_macro":
        pp_call("GET", f"/v1/macro/{q(a['id'])}/trigger")
    elif t == "pp_media":
        pp_call("GET", f"/v1/trigger/media/{q(a['playlist'])}/{q(a['item'])}")
    elif t == "pp_timer":
        op = a.get("op", "start")
        if op not in ("start", "stop", "reset"):
            raise ValueError("Unknown timer action.")
        pp_call("GET", f"/v1/timer/{q(a['id'])}/{op}")
    elif t == "pp_clear":
        for layer in (CLEAR_LAYERS if a.get("layer", "all") == "all" else [a["layer"]]):
            pp_call("GET", f"/v1/clear/layer/{q(layer)}")
    elif t == "pp_stage_msg":
        pp_call("PUT", "/v1/stage/message", str(a.get("text", "")))
    elif t == "pp_stage_clear":
        pp_call("DELETE", "/v1/stage/message")
    elif t == "pp_capture":
        if a.get("op", "start") not in ("start", "stop"):
            raise ValueError("Unknown capture action.")
        pp_call("GET", f"/v1/capture/{a.get('op', 'start')}")
    elif t == "pp_stage_layout":
        pp_call("GET", f"/v1/stage/screen/{q(a['screen'])}/layout/{q(a['layout'])}")
    elif t == "pp_announce":
        announce(a.get("op", "next"))
    else:
        raise ValueError("Unknown action.")


def fire(idx):
    """Run the actions of run-sheet item idx (in the background, in order). In rehearsal nothing is sent."""
    items = RUNSHEET["items"]
    if not (0 <= idx < len(items)):
        return
    item, acts, rehearsal = items[idx], items[idx].get("actions") or [], bool(RUNSHEET.get("rehearsal"))
    if not acts:
        return

    def work():
        for a in acts:
            d = describe_action(a)
            if rehearsal:
                ev(item["title"], d, True, "rehearsal \u2013 not sent")
                continue
            try:
                run_action(a)
                ev(item["title"], d, True)
            except Exception as e:                                       # noqa: BLE001
                ev(item["title"], d, False, str(e))
            time.sleep(0.2)
    threading.Thread(target=work, daemon=True).start()


_ACT_KEYS = ("type", "name", "id", "op", "q", "layer", "playlist", "item", "text", "screen", "layout")


def clean_actions(acts):
    out = []
    for a in acts or []:
        if isinstance(a, dict) and a.get("type"):
            out.append({k: a[k] for k in _ACT_KEYS if k in a and a[k] is not None})
    return out


# ---- bible upload / lan -----------------------------------------------------
def api_bible_upload(name, data, abbr=""):
    books = load_bible_bytes(data, name)
    verses = sum(len(vs) for chs in books.values() for vs in chs.values())
    if verses < 1:
        raise ValueError("I could not find any verses in that file. Is it a Bible in JSON, CSV, SQLite or text form?")
    label = os.path.splitext(name)[0]
    vid = slug_id(abbr or label)
    b = Bible(vid, (abbr.strip() or vid)[:12], label)
    b.set(label, books)
    b.names = dict(_PARSE.get("names") or {})
    register_names(b)
    skipped = list(_PARSE.get("skipped") or [])
    b.save()
    BIBLES[vid] = b
    if ACTIVE["id"] is None or ACTIVE["id"] == vid:
        set_active(vid)
    save_choice()
    rerender()
    return {"ok": True, "verses": verses, "books": len(books), "id": vid, "abbr": b.abbr,
            "missing": [bk for bk in CANON if bk not in books][:12], "skipped": skipped, "local": bool(b.names and any(
                _fold(n).replace(" ", "") not in {_fold(c).replace(" ", "") for c in CANON} for n in b.names.values()))}


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"


def api_lan(req):
    if req.get("on") and not LAN["on"]:
        srv = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("SUNDAY_LAN_PORT", "0"))), Handler)
        srv.daemon_threads = True
        srv.lan = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        LAN.update(on=True, server=srv, url=f"http://{lan_ip()}:{srv.server_address[1]}/remote?t={REMOTE_TOKEN}")
    elif not req.get("on") and LAN["on"]:
        LAN["server"].shutdown()
        LAN["server"].server_close()
        LAN.update(on=False, server=None, url="")
    bump()
    return {"ok": True}


DISPLAY_PATH = os.path.join(APP_DIR, "display_key.txt")


def _display_key():
    """A key that never changes, so an OBS browser source keeps working after a restart. It can only look at the Output page."""
    try:
        with open(DISPLAY_PATH, encoding="utf8") as f:
            k = f.read().strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{16,}", k):
            return k
    except OSError:
        pass
    k = secrets.token_urlsafe(16)
    with contextlib.suppress(OSError):
        os.makedirs(APP_DIR, exist_ok=True)
        with open(DISPLAY_PATH, "w", encoding="utf8") as f:
            f.write(k)
    return k


DISPLAY_KEY = _display_key()


def snapshot(role):
    with LOCK:
        snap = {"v": VER[0], "now": time.time(), "live": dict(LIVE), "queue": list(QUEUE),
                "camstat": dict(CAMSTAT), "qv": QV[0], "sv": SV[0], "timer": dict(TIMER), "runsheet": dict(RUNSHEET), "settings": dict(SETTINGS), "ffok": bool(ffmpeg_path()), "update": update_public(),
                "tr": tr_public(), "cap": dict(CAP) if tr_cfg()["cap"] else None, "lt": dict(LT), "tk": dict(TK), "smsg": dict(STAGEMSG), "hl": dict(HL), "hist": [dict(x) for x in HIST[:1]], "heard": [dict(x) for x in HEARD[:12]], "recent": list(RECENT), "pp": pp_public(), "events": list(EVENTS),
                "bible": {"loaded": BIBLE.loaded, "name": BIBLE.abbr or BIBLE.name, "verses": BIBLE.count, "books": len(BIBLE.books),
                          "active": ACTIVE["id"], "compare": ACTIVE["compare"],
                          "versions": [{"id": x.id, "abbr": x.abbr, "name": x.name, "verses": x.count, "books": len(x.books)}
                                       for x in BIBLES.values()]}}
        if role == "master":
            snap["restore"] = restore_public()
            snap["lan"] = {"on": LAN["on"], "url": LAN["url"], "dkey": DISPLAY_KEY}
            snap["dkey"] = DISPLAY_KEY
            snap["screens"] = {"native": bool(NATIVE["on"]), "list": list(SCREENS)}
        return snap


# =============================================================================
#  3a. SLIDES (decks of editable slides - the same engine will carry song lyrics)
# =============================================================================
DECKS_PATH = os.path.join(APP_DIR, "decks.json")
DECKS = _read(DECKS_PATH, {"decks": []})
if not isinstance(DECKS, dict) or not isinstance(DECKS.get("decks"), list):
    DECKS = {"decks": []}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _clean_slide(s):
    out = {"id": re.sub(r"[^A-Za-z0-9_-]", "", str(s.get("id") or ""))[:12] or uuid.uuid4().hex[:8],
           "text": str(s.get("text") or "")[:4000], "label": str(s.get("label") or "")[:40]}
    bg = str(s.get("bg") or "")
    out["bg"] = bg if _HEX.match(bg) or (bg.startswith("media:") and _media_path(bg[6:])[0]) else ""
    col = str(s.get("color") or "")
    out["color"] = col if _HEX.match(col) else ""
    try:
        out["size"] = int(max(50, min(200, float(s.get("size") or 100))))
    except (TypeError, ValueError):
        out["size"] = 100
    out["align"] = s.get("align") if s.get("align") in ("left", "center", "right") else ""
    out["valign"] = s.get("valign") if s.get("valign") in ("top", "middle", "bottom") else ""
    out["media"] = s.get("media") if s.get("media") and _media_path(s.get("media"))[0] else ""
    out["caps"] = bool(s.get("caps"))
    pp = s.get("pp")
    out["pp"] = pp if isinstance(pp, dict) and len(json.dumps(pp)) < 700000 else None     # a slide imported from PowerPoint: drawing instructions
    out["head"] = str(s.get("head") or "")[:300]
    hc = str(s.get("hcolor") or "")
    out["hcolor"] = hc if _HEX.match(hc) else ""
    out["hfont"] = re.sub(r"[^A-Za-z0-9 _-]", "", str(s.get("hfont") or ""))[:40]
    out["font"] = re.sub(r"[^A-Za-z0-9 _-]", "", str(s.get("font") or ""))[:40]
    try:
        out["hsize"] = int(max(60, min(250, float(s.get("hsize") or 130))))
    except (TypeError, ValueError):
        out["hsize"] = 130
    return out


def _find_deck(did):
    did = str(did or "")
    if did.startswith("quote:"):
        qq = _find_quote(did[6:])
        return {"id": did, "name": "Quote", "slides": [quote_slide(qq)]} if qq else None
    if did.startswith("song:"):
        sg = _find_song(did[5:])
        return {"id": did, "name": sg["title"], "slides": song_slides(sg)} if sg else None
    return next((d for d in DECKS["decks"] if d["id"] == did), None)


def _slide_live(deck, i):
    sl = deck["slides"][i]
    m = _media_path(sl.get("media"))[0] if sl.get("media") else None
    return dict(sl, deck=deck["id"], deckname=deck["name"], idx=i, n=len(deck["slides"]), media_kind=(m or {}).get("kind", "image"))


def api_deck_list(req):
    return {"ok": True, "decks": DECKS["decks"]}


def api_deck_save(req):
    d = req.get("deck") or {}
    did = re.sub(r"[^A-Za-z0-9_-]", "", str(d.get("id") or ""))[:12]
    clean = {"id": did or "d" + uuid.uuid4().hex[:8], "name": (str(d.get("name") or "New deck").strip() or "New deck")[:60],
             "slides": [_clean_slide(x) for x in (d.get("slides") or [])[:300]]}
    old = _find_deck(clean["id"])
    if old:
        DECKS["decks"][DECKS["decks"].index(old)] = clean
    else:
        if len(DECKS["decks"]) >= 80:
            raise ValueError("That is plenty of decks. Please delete one first.")
        DECKS["decks"].append(clean)
    _write(DECKS_PATH, DECKS)
    sl = LIVE.get("slide")
    if LIVE["mode"] == "slide" and sl and sl.get("deck") == clean["id"]:     # keep the screen in step with edits
        j = next((i for i, x in enumerate(clean["slides"]) if x["id"] == sl.get("id")), -1)
        if j >= 0:
            LIVE["slide"] = _slide_live(clean, j)
        else:
            LIVE.update(mode="blank", slide=None)
    bump()
    return {"ok": True, "id": clean["id"], "deck": clean}


# ---- PowerPoint (.pptx) import: reads each slide's real layout so the Output can draw it the way PowerPoint does ----
import colorsys

_NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main", "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
       "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
_RID = "{" + _NS["r"] + "}embed"
_RIDL = "{" + _NS["r"] + "}link"
_PIC_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")
_PRST = {"black": "000000", "white": "FFFFFF", "red": "FF0000", "green": "008000", "blue": "0000FF", "yellow": "FFFF00", "gray": "808080", "grey": "808080",
         "orange": "FFA500", "purple": "800080", "cyan": "00FFFF", "magenta": "FF00FF", "darkBlue": "00008B", "darkRed": "8B0000", "lightGray": "D3D3D3"}


def _q(tag):
    pfx, name = tag.split(":")
    return "{" + _NS[pfx] + "}" + name


def _zread(z, name, cap=60 * 1024 * 1024):
    info = z.getinfo(name)
    if info.file_size > cap:
        raise ValueError("A part of that PowerPoint file is too large to read.")
    return z.read(name)


def _rels(z, part):
    """{rId: (type tail, zip path)} for a part."""
    d, f = posixpath.split(part)
    rp = posixpath.join(d, "_rels", f + ".rels")
    out = {}
    if rp in z.namelist():
        for r in ET.fromstring(_zread(z, rp)):
            if r.get("TargetMode") == "External":
                continue
            tgt = r.get("Target", "")
            out[r.get("Id")] = (r.get("Type", "").rsplit("/", 1)[-1], posixpath.normpath(tgt.lstrip("/") if tgt.startswith("/") else posixpath.join(d, tgt)))
    return out


def _xml(z, part):
    try:
        return ET.fromstring(_zread(z, part)) if part in z.namelist() else None
    except ET.ParseError:
        return None


def _hex_apply(hexv, ops):
    r, g, b = (int(hexv[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    alpha = 1.0
    for tag, val in ops:
        v = val / 100000.0
        if tag in ("lumMod", "lumOff", "satMod"):
            h, l, s = colorsys.rgb_to_hls(r, g, b)
            if tag == "lumMod":
                l *= v
            elif tag == "lumOff":
                l += v
            else:
                s *= v
            r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l)), max(0, min(1, s)))
        elif tag == "tint":
            r, g, b = (c * v + (1 - v) for c in (r, g, b))
        elif tag == "shade":
            r, g, b = (c * v for c in (r, g, b))
        elif tag == "alpha":
            alpha = v
        elif tag == "alphaMod":
            alpha *= v
    return "#%02x%02x%02x" % tuple(int(round(max(0, min(1, c)) * 255)) for c in (r, g, b)), round(alpha, 3)


class _Deck:
    """Everything needed to turn the slides of one .pptx into drawing instructions."""
    def __init__(self, z):
        self.z = z
        self.names = set(z.namelist())
        self.pres = _xml(z, "ppt/presentation.xml")
        if self.pres is None:
            raise ValueError("That does not look like a PowerPoint (.pptx) file.")
        sz = self.pres.find("p:sldSz", _NS)
        self.W = int(sz.get("cx")) if sz is not None else 12192000
        self.H = int(sz.get("cy")) if sz is not None else 6858000
        self.deftext = self.pres.find("p:defaultTextStyle", _NS)
        self.media_cache = {}
        self.pics = 0
        self.part_cache = {}

    # -- theme / master / layout ---------------------------------------------------------------------------------
    def theme_of(self, master):
        if master in self.part_cache:
            return self.part_cache[master]
        th = {"c": {}, "maj": "Calibri", "min": "Calibri", "map": {}}
        mr = _rels(self.z, master)
        tp = next((p for t, p in mr.values() if t == "theme"), None)
        root = _xml(self.z, tp) if tp else None
        if root is not None:
            cs = root.find(".//a:clrScheme", _NS)
            if cs is not None:
                for ch in cs:
                    k = ch.tag.rsplit("}", 1)[-1]
                    for e in ch:
                        v = e.get("val") if e.tag.endswith("srgbClr") else e.get("lastClr")
                        if v:
                            th["c"][k] = v.upper()
            for key, nm in (("maj", "majorFont"), ("min", "minorFont")):
                e = root.find(f".//a:fontScheme/a:{nm}/a:latin", _NS)
                if e is not None and e.get("typeface"):
                    th[key] = e.get("typeface")
        mroot = _xml(self.z, master)
        cm = mroot.find("p:clrMap", _NS) if mroot is not None else None
        th["map"] = dict(cm.attrib) if cm is not None else {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}
        self.part_cache[master] = th
        return th

    # -- colours -------------------------------------------------------------------------------------------------
    def color(self, el, th, ph=None):
        """(hex, alpha) for a colour element (srgbClr, schemeClr, ...), or None."""
        if el is None:
            return None
        tag = el.tag.rsplit("}", 1)[-1]
        v = el.get("val") or ""
        if tag == "srgbClr":
            base = v.upper()
        elif tag == "sysClr":
            base = (el.get("lastClr") or ("FFFFFF" if v == "window" else "000000")).upper()
        elif tag == "prstClr":
            base = _PRST.get(v, "000000")
        elif tag == "schemeClr":
            if v == "phClr":
                if not ph:
                    return None
                base = ph[0].lstrip("#").upper()
            else:
                key = th["map"].get(v, v)
                base = th["c"].get(key) or th["c"].get(v) or "000000"
        else:
            return None
        if len(base) != 6:
            base = "000000"
        ops = []
        for ch in el:
            t = ch.tag.rsplit("}", 1)[-1]
            if t in ("lumMod", "lumOff", "satMod", "tint", "shade", "alpha", "alphaMod") and ch.get("val"):
                try:
                    ops.append((t, float(ch.get("val"))))
                except ValueError:
                    pass
        return _hex_apply(base, ops)

    def fill(self, holder, th, rels, ph=None):
        """Fill of a spPr / bgPr: {'c','a'} | {'g': [[pos,hex,a]], 'ang'} | {'m', ...} | {'none': 1} | None when not stated."""
        if holder is None:
            return None
        for ch in holder:
            t = ch.tag.rsplit("}", 1)[-1]
            if t == "noFill":
                return {"none": 1}
            if t == "solidFill":
                c = self.color(next(iter(ch), None), th, ph)
                return {"c": c[0], "a": c[1]} if c else None
            if t == "gradFill":
                gs = []
                for g in ch.findall("a:gsLst/a:gs", _NS):
                    c = self.color(next(iter(g), None), th, ph)
                    if c:
                        gs.append([int(g.get("pos", "0")) / 1000.0, c[0], c[1]])
                lin = ch.find("a:lin", _NS)
                if gs:
                    return {"g": gs, "ang": int(lin.get("ang", "0")) / 60000.0 if lin is not None else 90}
            if t == "blipFill":
                b = ch.find("a:blip", _NS)
                m = self.media(rels.get(b.get(_RID))) if b is not None and rels.get(b.get(_RID)) else ""
                if m:
                    return {"m": m}
        return None

    def media(self, rel):
        if not rel:
            return ""
        path = rel[1]
        if path in self.media_cache:
            return self.media_cache[path]
        mid = ""
        if os.path.splitext(path)[1].lower() in _PIC_EXT and path in self.names:
            try:
                mid = api_media_upload(posixpath.basename(path), _zread(self.z, path, 40 * 1024 * 1024))["item"]["id"]
                self.pics += 1
            except ValueError:
                mid = ""
        self.media_cache[path] = mid
        return mid

    def line(self, spPr, th, style, ph=None):
        ln = spPr.find("a:ln", _NS) if spPr is not None else None
        out = None
        if style is not None:
            lr = style.find("a:lnRef", _NS)
            if lr is not None and lr.get("idx", "0") != "0":
                c = self.color(next(iter(lr), None), th)
                if c:
                    out = {"c": c[0], "a": c[1], "w": 1.0}
        if ln is not None:
            if ln.find("a:noFill", _NS) is not None:
                return None
            c = self.color(ln.find("a:solidFill/*", _NS), th, ph)
            gs = ln.find("a:gradFill/a:gsLst/a:gs", _NS)
            if c is None and gs is not None:
                c = self.color(next(iter(gs), None), th, ph)
            if c or out:
                out = out or {"c": "#000000", "a": 1.0, "w": 1.0}
                if c:
                    out.update(c=c[0], a=c[1])
                if ln.get("w"):
                    out["w"] = max(0.25, int(ln.get("w")) / 12700.0)
                d = ln.find("a:prstDash", _NS)
                if d is not None and d.get("val") not in (None, "solid"):
                    out["d"] = "dot" if "sysDot" in d.get("val") or d.get("val") == "dot" else "dash"
        return out

    # -- text styles ---------------------------------------------------------------------------------------------
    def rpr(self, el, th, ph):
        """Run/default-run properties from an rPr / defRPr / endParaRPr element."""
        o = {}
        if el is None:
            return o
        if el.get("sz"):
            o["sz"] = int(el.get("sz")) / 100.0
        for a, k in (("b", "b"), ("i", "i")):
            if el.get(a) is not None:
                o[k] = el.get(a) in ("1", "true")
        if el.get("u") is not None:
            o["u"] = el.get("u") != "none"
        if el.get("strike") is not None:
            o["s"] = el.get("strike") != "noStrike"
        if el.get("cap") is not None:
            o["cap"] = el.get("cap")
        if el.get("baseline"):
            o["bl"] = int(el.get("baseline")) / 1000.0
        if el.get("spc"):
            o["sp"] = int(el.get("spc")) / 100.0
        c = self.color(next(iter(el.find("a:solidFill", _NS)), None), th, ph) if el.find("a:solidFill", _NS) is not None else None
        if c:
            o["c"] = c[0]
            if c[1] < 1:
                o["ca"] = c[1]
        lat = el.find("a:latin", _NS)
        if lat is not None and lat.get("typeface"):
            f = lat.get("typeface")
            o["f"] = th["maj"] if f.startswith("+mj") else th["min"] if f.startswith("+mn") else f
        return o

    def ppr(self, el, th, ph):
        o = {}
        if el is None:
            return o
        if el.get("algn"):
            o["al"] = {"l": "l", "r": "r", "ctr": "c", "just": "j", "dist": "j", "justLow": "j"}.get(el.get("algn"), "l")
        if el.get("marL") is not None:
            o["mar"] = int(el.get("marL")) / 12700.0
        if el.get("indent") is not None:
            o["ind"] = int(el.get("indent")) / 12700.0
        for tag, key in (("lnSpc", "ls"), ("spcBef", "sb"), ("spcAft", "sa")):
            e = el.find("a:" + tag, _NS)
            if e is not None:
                pc, pt = e.find("a:spcPct", _NS), e.find("a:spcPts", _NS)
                if pc is not None:
                    o[key] = ["%", int(pc.get("val")) / 1000.0]
                elif pt is not None:
                    o[key] = ["pt", int(pt.get("val")) / 100.0]
        if el.find("a:buNone", _NS) is not None:
            o["bu"] = ""
        bc = el.find("a:buChar", _NS)
        if bc is not None:
            o["bu"] = bc.get("char", "\u2022")
        if el.find("a:buAutoNum", _NS) is not None:
            o["bu"] = "#"
        d = self.rpr(el.find("a:defRPr", _NS), th, ph)
        if d:
            o["r"] = d
        return o

    def levels(self, lst, th, ph):
        """{lvl(1..9): props} of an lstStyle / txStyles child."""
        out = {}
        if lst is None:
            return out
        for ch in lst:
            m = re.match(r"lvl(\d)pPr$", ch.tag.rsplit("}", 1)[-1])
            if m:
                out[int(m.group(1))] = self.ppr(ch, th, ph)
        return out

    # -- shapes --------------------------------------------------------------------------------------------------
    def xfrm(self, el):
        if el is None:
            return None
        off, ext = el.find("a:off", _NS), el.find("a:ext", _NS)
        if off is None or ext is None:
            return None
        return {"x": int(off.get("x")) / 12700.0, "y": int(off.get("y")) / 12700.0, "w": int(ext.get("cx")) / 12700.0, "h": int(ext.get("cy")) / 12700.0,
                "rot": int(el.get("rot", "0")) / 60000.0, "fh": el.get("flipH") in ("1", "true"), "fv": el.get("flipV") in ("1", "true")}

    def ph_of(self, sp):
        ph = sp.find("p:nvSpPr/p:nvPr/p:ph", _NS)
        if ph is None:
            ph = sp.find("p:nvPicPr/p:nvPr/p:ph", _NS)
        return ph

    def find_ph(self, root, ph):
        """The matching placeholder shape in a layout/master tree."""
        if root is None or ph is None:
            return None
        idx, typ = ph.get("idx"), ph.get("type") or "body"
        best = None
        for sp in root.findall("p:cSld/p:spTree/p:sp", _NS):
            p2 = self.ph_of(sp)
            if p2 is None:
                continue
            t2 = p2.get("type") or "body"
            if idx is not None and p2.get("idx") == idx and (best is None):
                best = sp
            elif idx is None and t2 == typ and best is None:
                best = sp
        if best is None and typ:
            for sp in root.findall("p:cSld/p:spTree/p:sp", _NS):
                p2 = self.ph_of(sp)
                if p2 is not None and (p2.get("type") or "body") == typ:
                    return sp
        return best

    def text(self, sp, th, ctx, kind, ph_el, chain):
        """Paragraphs of a shape: [{al, mar, ind, ls, sb, sa, bu, runs:[...]}] after applying every style layer."""
        tb = sp.find("p:txBody", _NS)
        if tb is None:
            return None
        ph = ctx.get("phc")
        typ = (ph_el.get("type") if ph_el is not None else "") or ("body" if ph_el is not None else "")
        master_style = ctx["mstyles"].get("title" if typ in ("title", "ctrTitle") else "body" if ph_el is not None else "other")
        layers = [self.levels(self.deftext, th, ph), master_style or {}] + [self.levels(c.find("p:txBody/a:lstStyle", _NS), th, ph) for c in chain] \
            + [self.levels(tb.find("a:lstStyle", _NS), th, ph)]
        bp = {}
        for c in [x.find("p:txBody/a:bodyPr", _NS) for x in chain] + [tb.find("a:bodyPr", _NS)]:
            if c is not None:
                bp.update(c.attrib)
                for ch in c:
                    bp["_af"] = ch.tag.rsplit("}", 1)[-1] if ch.tag.rsplit("}", 1)[-1] in ("normAutofit", "spAutoFit", "noAutofit") else bp.get("_af")
                    if ch.tag.endswith("normAutofit"):
                        bp["_fs"] = ch.get("fontScale")
                        bp["_lr"] = ch.get("lnSpcReduction")
        paras, num = [], {}
        for p in tb.findall("a:p", _NS):
            pp = p.find("a:pPr", _NS)
            lvl = int(pp.get("lvl", "0")) + 1 if pp is not None else 1
            st, rst = {}, {}
            for L in layers:
                d = L.get(lvl, {})
                st.update({k: v for k, v in d.items() if k != "r"})
                rst.update(d.get("r", {}))
            if ph_el is None and ph and kind == "shape":
                rst["c"] = ph[0]                                          # the shape style's text colour (white on a coloured shape)
            own = self.ppr(pp, th, ph)
            st.update({k: v for k, v in own.items() if k != "r"})
            runs = []
            for e in p:
                t = e.tag.rsplit("}", 1)[-1]
                if t in ("r", "fld"):
                    tx = e.find("a:t", _NS)
                    rr = dict(rst)
                    rr.update(self.rpr(e.find("a:rPr", _NS), th, ph))
                    runs.append(dict(rr, t=(tx.text or "") if tx is not None else ""))
                elif t == "br":
                    rr = dict(rst)
                    rr.update(self.rpr(e.find("a:rPr", _NS), th, ph))
                    runs.append(dict(rr, t="\n"))
            endr = dict(rst)
            endr.update(self.rpr(p.find("a:endParaRPr", _NS), th, ph))
            if ph_el is None and ctx.get("phc") and kind == "shape":
                pass
            for r in runs:
                r.setdefault("sz", 18.0)
            bu = st.get("bu", "")
            if bu == "#":
                num[lvl] = num.get(lvl, 0) + 1
                bu = f"{num[lvl]}."
            else:
                num = {k: v for k, v in num.items() if k < lvl}
            paras.append({"al": st.get("al", "l"), "mar": st.get("mar", 0), "ind": st.get("ind", 0), "ls": st.get("ls"), "sb": st.get("sb"), "sa": st.get("sa"),
                          "bu": bu, "esz": endr.get("sz", 18.0), "runs": runs})
        if not any(r["t"].strip() for p in paras for r in p["runs"]):
            return None
        ins = [int(bp.get(k, d)) / 12700.0 for k, d in (("lIns", 91440), ("tIns", 45720), ("rIns", 91440), ("bIns", 45720))]
        out = {"paras": paras, "an": {"ctr": "c", "b": "b"}.get(bp.get("anchor", "t"), "t"), "ins": ins, "wrap": bp.get("wrap") != "none"}
        if bp.get("_af") == "normAutofit":
            out["af"] = 1
            if bp.get("_fs"):
                out["fs"] = int(bp["_fs"]) / 100000.0
            if bp.get("_lr"):
                out["lr"] = int(bp["_lr"]) / 100000.0
        return out

    def shapes(self, tree, th, ctx, rels, own_chain_for, out, tf=None, top=True):
        """Appends drawing items for every shape under a spTree / grpSp (document order = stacking order)."""
        for sp in tree:
            tag = sp.tag.rsplit("}", 1)[-1]
            if tag == "grpSp":
                gx = self.xfrm(sp.find("p:grpSpPr/a:xfrm", _NS))
                ce = sp.find("p:grpSpPr/a:xfrm/a:chOff", _NS)
                cx = sp.find("p:grpSpPr/a:xfrm/a:chExt", _NS)
                sub = None
                if gx and ce is not None and cx is not None and int(cx.get("cx")) and int(cx.get("cy")):
                    sx, sy = gx["w"] / (int(cx.get("cx")) / 12700.0), gx["h"] / (int(cx.get("cy")) / 12700.0)
                    ox, oy = int(ce.get("x")) / 12700.0, int(ce.get("y")) / 12700.0
                    sub = (lambda t, gx=gx, sx=sx, sy=sy, ox=ox, oy=oy, tf=tf: (lambda b: tf(b) if tf else b)(
                        {**t, "x": gx["x"] + (t["x"] - ox) * sx, "y": gx["y"] + (t["y"] - oy) * sy, "w": t["w"] * sx, "h": t["h"] * sy}))
                self.shapes(sp, th, ctx, rels, own_chain_for, out, sub or tf, False)
                continue
            if tag not in ("sp", "pic", "cxnSp", "graphicFrame"):
                continue
            hidden = sp.find("p:nvSpPr/p:cNvPr", _NS)
            if hidden is not None and hidden.get("hidden") in ("1", "true"):
                continue
            ph_el = self.ph_of(sp) if tag in ("sp", "pic") else None
            if ph_el is not None and (ctx.get("skipph") or ph_el.get("type") in ("sldNum", "dt", "ftr")):
                continue
            chain = own_chain_for(ph_el) if ph_el is not None else []
            spPr = sp.find("p:spPr", _NS)
            if tag == "graphicFrame":
                xf = self.xfrm(sp.find("p:xfrm", _NS))
            else:
                xf = self.xfrm(spPr.find("a:xfrm", _NS)) if spPr is not None else None
            if xf is None:
                for c in reversed(chain):
                    xf = self.xfrm(c.find("p:spPr/a:xfrm", _NS))
                    if xf:
                        break
            if xf is None:
                continue
            if tf:
                xf = tf(xf)
            if tag == "graphicFrame":
                tbl = sp.find(".//a:tbl", _NS)
                if tbl is not None:
                    out.append(self.table(tbl, xf, th, ctx))
                continue
            style = sp.find("p:style", _NS)
            if tag == "pic":
                b = sp.find("p:blipFill/a:blip", _NS)
                mid = self.media(rels.get(b.get(_RID))) if b is not None and rels.get(b.get(_RID)) else ""
                if not mid:
                    continue
                it = dict(xf, k="pic", m=mid)
                sr = sp.find("p:blipFill/a:srcRect", _NS)
                if sr is not None:
                    it["cr"] = [int(sr.get(k, "0")) / 100000.0 for k in ("l", "t", "r", "b")]
                am = b.find("a:alphaModFix", _NS)
                if am is not None:
                    it["al"] = int(am.get("amt", "100000")) / 100000.0
                filt = []
                lum = b.find("a:lum", _NS)
                if lum is not None:
                    br, co = int(lum.get("bright", "0")) / 100000.0, int(lum.get("contrast", "0")) / 100000.0
                    filt.append(f"brightness({1 + br:.3f}) contrast({1 + co:.3f})")
                if b.find("a:grayscl", _NS) is not None:
                    filt.append("grayscale(1)")
                if b.find("a:biLevel", _NS) is not None:
                    filt.append("grayscale(1) contrast(5)")
                if filt:
                    it["fl"] = " ".join(filt)
                ln = self.line(spPr, th, None)
                if ln:
                    it["ln"] = ln
                out.append(it)
                continue
            phc = None
            fr = style.find("a:fontRef", _NS) if style is not None else None
            if fr is not None:
                c = self.color(next(iter(fr), None), th)
                phc = c
            ctx2 = dict(ctx, phc=phc)
            if tag == "cxnSp" or (spPr is not None and spPr.find("a:prstGeom", _NS) is not None and spPr.find("a:prstGeom", _NS).get("prst") in ("line", "straightConnector1")):
                ln = self.line(spPr, th, style) or {"c": "#000000", "a": 1.0, "w": 1.0}
                out.append(dict(xf, k="ln", ln=ln))
                continue
            geom = spPr.find("a:prstGeom", _NS) if spPr is not None else None
            g = geom.get("prst") if geom is not None else "rect"
            it = dict(xf, k="sh", g=g)
            if geom is not None and g == "roundRect":
                av = geom.find("a:avLst/a:gd", _NS)
                it["adj"] = int(av.get("fmla", "val 16667").split()[-1]) / 100000.0 if av is not None else 0.16667
            fl = self.fill(spPr, th, rels, ph=phc)
            if fl is None and style is not None:
                fr2 = style.find("a:fillRef", _NS)
                if fr2 is not None and fr2.get("idx", "0") != "0":
                    c = self.color(next(iter(fr2), None), th)
                    if c:
                        fl = {"c": c[0], "a": c[1]}
            if fl and not fl.get("none"):
                it["f"] = fl
            ln = self.line(spPr, th, style, phc)
            if ln:
                it["ln"] = ln
            t = self.text(sp, th, ctx2, "text" if sp.find("p:nvSpPr/p:cNvSpPr", _NS) is not None and sp.find("p:nvSpPr/p:cNvSpPr", _NS).get("txBox") == "1" else "shape", ph_el, chain)
            if t:
                it["t"] = t
            if "f" in it or "ln" in it or "t" in it:
                out.append(it)

    def table(self, tbl, xf, th, ctx):
        cols = [int(g.get("w")) / 12700.0 for g in tbl.findall("a:tblGrid/a:gridCol", _NS)]
        rows = []
        for tr in tbl.findall("a:tr", _NS):
            row = {"h": int(tr.get("h", "0")) / 12700.0, "cells": []}
            for tc in tr.findall("a:tc", _NS):
                fake = ET.Element("{%s}sp" % _NS["p"])
                fake.append(tc.find("a:txBody", _NS) if tc.find("a:txBody", _NS) is not None else ET.Element("x"))
                tbx = fake.find("a:txBody", _NS)
                if tbx is not None:
                    tbx.tag = "{%s}txBody" % _NS["p"]
                t = self.text(fake, th, dict(ctx, phc=None), "shape", None, [])
                tcPr = tc.find("a:tcPr", _NS)
                fl = self.fill(tcPr, th, {}) if tcPr is not None else None
                row["cells"].append({"t": t, "f": fl if fl and "c" in fl else None})
            rows.append(row)
        return dict(xf, k="tbl", cols=cols, rows=rows)

    # -- one slide -----------------------------------------------------------------------------------------------
    def slide(self, part):
        root = _xml(self.z, part)
        rels = _rels(self.z, part)
        lay_p = next((p for t, p in rels.values() if t == "slideLayout"), None)
        lay = _xml(self.z, lay_p) if lay_p else None
        lrels = _rels(self.z, lay_p) if lay_p else {}
        mas_p = next((p for t, p in lrels.values() if t == "slideMaster"), None)
        mas = _xml(self.z, mas_p) if mas_p else None
        mrels = _rels(self.z, mas_p) if mas_p else {}
        th = self.theme_of(mas_p) if mas_p else {"c": {}, "maj": "Calibri", "min": "Calibri", "map": {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}}
        ms = {}
        if mas is not None:
            for nm, key in (("titleStyle", "title"), ("bodyStyle", "body"), ("otherStyle", "other")):
                ms[key] = self.levels(mas.find("p:txStyles/p:" + nm, _NS), th, None)
        ctx = {"mstyles": ms, "phc": None}
        pp = {"w": self.W / 12700.0, "h": self.H / 12700.0, "items": []}
        # background: slide, then layout, then master
        for r_, rl in ((root, rels), (lay, lrels), (mas, mrels)):
            bg = r_.find("p:cSld/p:bg", _NS) if r_ is not None else None
            if bg is not None:
                bf = self.fill(bg.find("p:bgPr", _NS), th, rl)
                if bf is None:
                    br = bg.find("p:bgRef", _NS)
                    c = self.color(next(iter(br), None), th) if br is not None else None
                    bf = {"c": c[0], "a": c[1]} if c else None
                if bf:
                    pp["bg"] = bf
                    break
        if "bg" not in pp:
            pp["bg"] = {"c": "#ffffff", "a": 1.0}

        def chain_for(ph_el):
            ls = self.find_ph(lay, ph_el)
            ms_ = self.find_ph(mas, ph_el)
            return [x for x in (ms_, ls) if x is not None]
        showm = root.get("showMasterSp") != "0"
        showl = lay is None or lay.get("showMasterSp") != "0"
        if mas is not None and showm and showl:
            self.shapes(mas.find("p:cSld/p:spTree", _NS), th, dict(ctx, skipph=True), mrels, lambda p: [], pp["items"])
        if lay is not None and showm:
            self.shapes(lay.find("p:cSld/p:spTree", _NS), th, dict(ctx, skipph=True), lrels, lambda p: [], pp["items"])
        title, body = [], []
        tree = root.find("p:cSld/p:spTree", _NS)
        self.shapes(tree, th, ctx, rels, chain_for, pp["items"])
        for sp in tree.iter("{%s}sp" % _NS["p"]):
            ph = self.ph_of(sp)
            paras = [_para_text(p) for p in sp.findall("p:txBody/a:p", _NS)]
            paras = [t for t in paras if t]
            if ph is not None and ph.get("type") in ("sldNum", "dt", "ftr"):
                continue
            (title if ph is not None and ph.get("type") in ("title", "ctrTitle") else body).extend(paras)
        return pp, "\n".join(title), "\n".join(body)


def _para_text(p):
    out = []
    for e in p.iter():
        tag = e.tag.rsplit("}", 1)[-1]
        if tag == "t" and e.text:
            out.append(e.text)
        elif tag == "br":
            out.append("\n")
    return "".join(out).replace("\x0b", "\n").strip()


def api_deck_pptx(name, data):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("That does not look like a PowerPoint (.pptx) file. If it is an old .ppt, open it in PowerPoint and save it as .pptx first.")
    deck = _Deck(z)
    prel = _rels(z, "ppt/presentation.xml")
    order = []
    for e in deck.pres.iter("{" + _NS["p"] + "}sldId"):
        r = prel.get(e.get("{" + _NS["r"] + "}id"))
        if r and r[1] in deck.names:
            order.append(r[1])
    if not order:
        order = sorted((n for n in deck.names if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
    if not order:
        raise ValueError("There are no slides in that file.")
    slides, skipped = [], 0
    for part in order[:300]:
        root = _xml(z, part)
        if root is not None and root.get("show") == "0":
            skipped += 1                                                   # a slide hidden in PowerPoint
            continue
        pp, title, body = deck.slide(part)
        text = (title + "\n" + body).strip()
        lab = ((title or body).splitlines() or [""])[0][:40]
        slides.append({"id": uuid.uuid4().hex[:8], "text": text, "label": lab, "pp": pp})
    nm = os.path.splitext(os.path.basename(name))[0][:60] or "PowerPoint"
    with LOCK:
        r = api_deck_save({"deck": {"id": "", "name": nm, "slides": slides}})
    r.update(slides=len(slides), pictures=deck.pics, skipped=skipped)
    return r


def api_deck_delete(req):
    DECKS["decks"] = [d for d in DECKS["decks"] if d["id"] != req.get("id")]
    _write(DECKS_PATH, DECKS)
    if LIVE.get("slide") and LIVE["slide"].get("deck") == req.get("id"):
        LIVE.update(mode="blank", slide=None)
    bump()
    return {"ok": True}


def api_deck_show(req):
    d = _find_deck(req.get("deck"))
    if not d or not d["slides"]:
        raise ValueError("That deck has no slides yet.")
    i = max(0, min(len(d["slides"]) - 1, int(req.get("idx", 0))))
    LIVE.update(mode="slide", slide=_slide_live(d, i))
    bump()
    return {"ok": True}


def slide_step(what):
    sl = LIVE.get("slide")
    d = _find_deck(sl.get("deck")) if sl else None
    if not d:
        return {"ok": True}
    j = next((i for i, x in enumerate(d["slides"]) if x["id"] == sl.get("id")), sl.get("idx", 0))
    fwd = what in ("next", "page+", "verse+")
    j += 1 if fwd else -1 if what in ("prev", "page-", "verse-") else 0
    if j >= len(d["slides"]) and fwd and str(d["id"]).startswith("song:"):      # end of a song: go on to the next one in the set list
        ids = SONGS["setlist"]
        k = ids.index(d["id"][5:]) if d["id"][5:] in ids else -1
        nd = _find_deck("song:" + ids[k + 1]) if 0 <= k + 1 < len(ids) else None
        if nd and nd["slides"]:
            LIVE["slide"] = _slide_live(nd, 0)
            bump()
        return {"ok": True}
    if 0 <= j < len(d["slides"]):
        LIVE["slide"] = _slide_live(d, j)
        bump()
    return {"ok": True}


# =============================================================================
#  3a-4. QUOTES (quotable lines sent in by the sermon app, or typed/pasted here)
# =============================================================================
QUOTES_PATH = os.path.join(APP_DIR, "quotes.json")
QUOTES = _read(QUOTES_PATH, {"quotes": [], "key": "", "size": 100})
if not isinstance(QUOTES, dict) or not isinstance(QUOTES.get("quotes"), list):
    QUOTES = {"quotes": [], "key": "", "size": 100}
QUOTES.setdefault("size", 100)
if not QUOTES.get("key"):
    QUOTES["key"] = uuid.uuid4().hex[:20]
    _write(QUOTES_PATH, QUOTES)
QV = [len(QUOTES["quotes"])]          # a counter the page watches, so new quotes appear by themselves
QPP = [False]                         # True while a quote is showing in ProPresenter


def _find_quote(qid):
    return next((x for x in QUOTES["quotes"] if x["id"] == qid), None)


def _attrib(x):
    by, ref = x.get("by", ""), x.get("ref", "")
    return " · ".join(p for p in (by, ref) if p)


def quote_slide(x):
    a = _attrib(x)
    body = "“" + x["text"] + "”" + (("\n\n— " + a) if a else "")
    return _clean_slide({"id": "q", "text": body, "label": "Quote", "size": QUOTES.get("size", 100)})


def _quote_add_one(d):
    text = re.sub(r"[ \t]+", " ", str(d.get("text") or d.get("quote") or "").strip())[:1000]
    if not text:
        return None
    text = text.strip("“”\" ")
    by = str(d.get("by") or d.get("speaker") or "")[:80].strip()
    ref = str(d.get("ref") or d.get("reference") or "")[:80].strip()
    dup = next((x for x in QUOTES["quotes"][:8] if x["text"] == text), None)
    if dup:
        return dup
    x = {"id": uuid.uuid4().hex[:8], "text": text, "by": by, "ref": ref, "ts": int(time.time()), "star": False}
    QUOTES["quotes"].insert(0, x)
    del QUOTES["quotes"][400:]
    return x


def api_quote_add(req):
    items = req.get("quotes") if isinstance(req.get("quotes"), list) else [req]
    added = [x for x in (_quote_add_one(d) for d in items[:50] if isinstance(d, dict)) if x]
    if not added:
        raise ValueError("There was no quote text to add.")
    _write(QUOTES_PATH, QUOTES)
    QV[0] += 1
    bump()
    return {"ok": True, "added": len(added)}


def api_quote_list(req):
    return {"ok": True, "quotes": QUOTES["quotes"], "key": QUOTES["key"], "size": QUOTES["size"], "qport": QPORT[0]}


def api_quote_edit(req):
    x = _find_quote(req.get("id"))
    if req.get("delete"):
        QUOTES["quotes"] = [q for q in QUOTES["quotes"] if q["id"] != req.get("id")]
    elif x is not None:
        if "star" in req:
            x["star"] = bool(req["star"])
        for k, n in (("text", 1000), ("by", 80), ("ref", 80)):
            if k in req:
                x[k] = str(req[k] or "")[:n]
    if "size" in req:
        try:
            QUOTES["size"] = int(max(50, min(200, float(req["size"]))))
        except (TypeError, ValueError):
            pass
    _write(QUOTES_PATH, QUOTES)
    QV[0] += 1
    bump()
    return {"ok": True}


def _pp_clear_quiet():
    try:
        pp_call("GET", f"/v1/message/{quote(PP['msg'], safe='')}/clear", log=False)
    except ValueError:
        pass


def api_quote_show(req):
    x = _find_quote(req.get("id"))
    if not x:
        raise ValueError("That quote is not in the list any more.")
    to = req.get("to") if req.get("to") in ("own", "pp", "both") else "own"
    if to in ("pp", "both"):
        if not PP["enabled"]:
            raise ValueError("ProPresenter is not switched on yet. Set it up on the ProPresenter tab first.")
        try:
            pp_call("POST", f"/v1/message/{quote(PP['msg'], safe='')}/trigger",
                    pp_message_body(PP["msg"], "“" + x["text"] + "”", _attrib(x)))
        except ValueError as e:
            raise ValueError(pp_explain(e))
        QPP[0] = True
    if to in ("own", "both"):
        d = {"id": "quote:" + x["id"], "name": "Quote", "slides": [quote_slide(x)]}
        LIVE.update(mode="slide", slide=_slide_live(d, 0))
    bump()
    return {"ok": True}


def api_quote_ppclear(req):
    QPP[0] = False
    _pp_clear_quiet()
    return {"ok": True}


# =============================================================================
#  3a-5. SERMON (listens to the message, writes it out with whisper.cpp, flags quotable lines)
# =============================================================================
SERM_PATH = os.path.join(APP_DIR, "sermon.json")
SESS_PATH = os.path.join(APP_DIR, "sermon_session.json")
SERM_TMP = os.path.join(APP_DIR, "sermon_tmp")
CNW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SC = {"whisper": "", "model": "", "ffmpeg": "", "lang": "en", "threads": 4, "apikey": "", "claude": "claude-sonnet-5-5", "use_ai": True, "vocab": "", "careful": True, "speed": "fast", "model_rec": "",
      "stt": "local", "dgkey": "", "dgmodel": "nova-3", "dgstream": True,
      "ai": "claude", "gkey": "", "gmodel": "gemini-flash-latest", "ourl": "http://127.0.0.1:11434", "omodel": "llama3.2:3b"}
_sc = _read(SERM_PATH, {})
if isinstance(_sc, dict):
    SC.update({k: v for k, v in _sc.items() if k in SC})
if SC.get("speed") not in ("careful", "balanced", "fast"):
    SC["speed"] = "fast"
EMPTY_A = {"quotes": [], "keywords": [], "points": [], "scripture": [], "summary": ""}
SERMON = {"segs": [], "ai": None, "aerr": "", "ai_busy": False, "ai_at": 0, "aw": 0, "note": "", "noting": False, "status": "", "err": "",
          "mic": False, "queue": 0, "progress": None, "hidden": [], "found": None, "finding": False, "check": None, "base": 0, "cancel": False, "job": ""}
_ss = _read(SESS_PATH, {})
if isinstance(_ss, dict):
    SERMON["segs"] = [x for x in (_ss.get("segs") or []) if isinstance(x, dict) and x.get("text")][:5000]
    SERMON["ai"] = _ss.get("ai") if isinstance(_ss.get("ai"), dict) else None
    SERMON["note"] = str(_ss.get("note") or "")
    SERMON["hidden"] = list(_ss.get("hidden") or [])[:500]
    SERMON["aw"] = int(_ss.get("aw") or 0)
SV = [1]
SQ = queue.Queue()
AI_GAP = float(os.environ.get("SUNDAY_AI_GAP", "45"))


def sbump():
    SV[0] += 1
    bump()


def _sess_save():
    _write(SESS_PATH, {"segs": SERMON["segs"], "ai": SERMON["ai"], "note": SERMON["note"], "hidden": SERMON["hidden"], "aw": SERMON["aw"]})


def _full_text():
    return " ".join(x["text"] for x in SERMON["segs"])


def _norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


_SERM_BOOKS = ("Genesis Exodus Leviticus Numbers Deuteronomy Joshua Judges Ruth Samuel Kings Chronicles Ezra Nehemiah Esther Job Psalms Psalm Proverbs "
          "Ecclesiastes Song Isaiah Jeremiah Lamentations Ezekiel Daniel Hosea Joel Amos Obadiah Jonah Micah Nahum Habakkuk Zephaniah Haggai Zechariah "
          "Malachi Matthew Mark Luke John Acts Romans Corinthians Galatians Ephesians Philippians Colossians Thessalonians Timothy Titus Philemon "
          "Hebrews James Peter Jude Revelation").split()
_REF = re.compile(r"\b((?:[1-3]|first|second|third|1st|2nd|3rd)?\s?(?:" + "|".join(_SERM_BOOKS) + r"))\s+(?:chapter\s+)?(\d{1,3})(?:\s*(?::|verses?|verse)\s*(\d{1,3})(?:\s*(?:-|to|through)\s*(\d{1,3}))?)?", re.I)
_STOP = set("""about above after again against all also always among and any are because been before being below between both but can could did does doing down during each even
every few for from further get got had has have having her here him his how into its just like made make many may more most much must myself not now off once only other our out over own
same she should some such than that the their them then there these they this those through too under until very was were what when where which while who whom why will with would you your
yeah okay really thing things going know one two say said says come came want need let lets don't it's i'm that's we're you're he's she's there's say just right well""".split())
_THEO = set("god jesus christ lord grace faith love hope cross spirit sin mercy gospel forgive forgiven forgiveness prayer truth holy salvation saved heaven kingdom father savior saviour blood resurrection".split())


def _split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"“'])", text.strip())
    return [p.strip() for p in parts if p.strip()]


def local_analyze(text):
    """Quick checks that need no internet: quotable-looking sentences, frequent words, scripture mentions."""
    sents = _split_sentences(text)
    scored = []
    for i, sn in enumerate(sents):
        w = re.findall(r"[A-Za-z']+", sn)
        n = len(w)
        if n < 6 or n > 30:
            continue
        low = sn.lower()
        sc = 0
        if re.search(r"\b(not|isn't|aren't|never|no longer|won't|can't|doesn't)\b.{2,70}\b(but|it's|it is|he's|he is|you're|you are|we're|instead|rather)\b", low):
            sc += 3
        if sum(1 for x in w if x.lower() in _THEO) >= 1:
            sc += 2
        if sum(1 for x in w if x.lower() in _THEO) >= 3:
            sc += 1
        if re.match(r"(god|jesus|grace|faith|love|the cross|he|christ)\b.{0,12}\b(is|are|was|will|has|loves|saves|gives|never|always)\b", low):
            sc += 2
        if n <= 18:
            sc += 1
        if re.search(r"\b(you|we|your|our)\b", low):
            sc += 1
        if re.match(r"(so|and|but|um|uh|well|okay|you know|now|then|because|yeah)\b", low):
            sc -= 2
        if sn.endswith("?"):
            sc -= 2
        if re.search(r"\b(turn to|open your bible|let's pray|good morning|amen)\b", low):
            sc -= 4
        scored.append((sc, i, sn))
    words = max(1, len(re.findall(r"\w+", text)))
    cap = max(2, min(14, words // 110))
    best = sorted([x for x in scored if x[0] >= 4], key=lambda x: (-x[0], x[1]))[:cap]
    quotes = [{"text": sn.strip(), "why": ""} for _, _, sn in sorted(best, key=lambda x: x[1])]
    freq = {}
    for t in re.findall(r"[A-Za-z']{4,}", text.lower()):
        if t not in _STOP:
            freq[t] = freq.get(t, 0) + 1
    kws = [k for k, c in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0])) if c >= 2][:12]
    refs = []
    for m in _REF.finditer(text):
        book = re.sub(r"\s+", " ", m.group(1)).strip().title()
        r = f"{book} {m.group(2)}" + (f":{m.group(3)}" + (f"-{m.group(4)}" if m.group(4) else "") if m.group(3) else "")
        if r not in refs:
            refs.append(r)
    return {"quotes": quotes, "keywords": kws, "points": [], "scripture": refs[:20], "summary": ""}


def _shown():
    """What the page shows: the AI's notes when there are some, with the local checks filling any gaps."""
    loc = local_analyze(_full_text())
    ai = SERMON["ai"] or {}
    out = {"src": "claude" if ai else "local"}
    for k in ("quotes", "keywords", "points", "scripture"):
        out[k] = ai.get(k) or loc[k]
    out["scripture"] = list(dict.fromkeys((ai.get("scripture") or []) + loc["scripture"]))[:20]
    out["summary"] = ai.get("summary", "")
    hid = set(SERMON["hidden"])
    out["quotes"] = [dict(q, id=hashlib.md5(_norm(q["text"]).encode()).hexdigest()[:8]) for q in out["quotes"]]
    out["quotes"] = [q for q in out["quotes"] if q["id"] not in hid]
    return out


def _clean_path(p):
    return str(p or "").strip().strip('"').strip("'").strip()


def _wav_bytes_text(pcm, path):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm)


def _prev_tail():
    with LOCK:
        return SERMON["segs"][-1]["text"][-220:] if SERMON["segs"] else ""


_BOOK_HINT = "Romans, Ephesians, Philippians, Colossians, Galatians, Corinthians, Thessalonians, Deuteronomy, Leviticus, Habakkuk, Zechariah, Ecclesiastes, Hebrews."


_CAPTION = re.compile(r"[\(\[\*][^\)\]\*]{0,60}[\)\]\*]")                  # (applause) [music] *sigh* - whisper's guesses at non-speech


def _collapse_loops(t):
    """Whisper sometimes gets stuck and repeats one sentence or phrase many times. Keep at most two."""
    parts = re.split(r"(?<=[.!?])\s+", t)
    out = []
    for x in parts:
        if len(out) >= 2 and _norm(x) and _norm(x) == _norm(out[-1]) == _norm(out[-2]):
            continue
        out.append(x)
    t = " ".join(out)
    t = re.sub(r"(\b[\w' ,]{3,60}?[.,!?]?)(\s+\1){2,}", r"\1\2", t, flags=re.I)         # a phrase said three or more times in a row
    return t


def _looped(raw, clean):
    return len(clean) < len(raw) * 0.7 and len(raw) > 120


def _whisper_run(wav, model, prompt, beam, noctx=True):
    cmd = [SC["whisper"], "-m", model, "-f", wav, "-l", (SC["lang"] or "en"), "-nt", "-np", "-t", str(int(SC["threads"] or 4))]
    extra = (["--prompt", prompt] if prompt else []) + ["-bs", str(beam)]
    if noctx:
        extra += ["-mc", "0"]                                                   # no carry-over between its own windows: stops runaway repeats
    extra += ["-sns", "-nth", "0.5"]                                            # skip noises, be stricter about "is this speech"
    r = None
    for _ in range(6):                                                          # an older build may not know some options: drop them one by one
        r = subprocess.run(cmd + extra, capture_output=True, timeout=900, creationflags=CNW)
        err = (r.stderr + r.stdout).decode("utf8", "replace")
        m = re.search(r"unknown (?:argument|option)\s*:?\s*(\S+)", err, re.I)
        if r.returncode == 0 or not m or m.group(1) not in extra:
            break
        i = extra.index(m.group(1))
        del extra[i:i + (2 if m.group(1) in ("--prompt", "-bs", "-mc", "-nth") else 1)]
    return r


def _whisper_text(wav, prev="", model=None, quick=False, usectx=True):
    if SC.get("stt") == "deepgram":
        return _dg_text(wav)
    if not (SC["whisper"] and os.path.isfile(SC["whisper"])):
        raise ValueError("The whisper program was not found. Check the paths in Settings, Sermon tab.")
    model = model if (model and os.path.isfile(model)) else SC["model"]
    if not (model and os.path.isfile(model)):
        raise ValueError("The whisper model file was not found. Check the paths in Settings, Sermon tab.")
    base = " ".join(x for x in (SC.get("vocab", ""), _BOOK_HINT) if x).strip()
    prompt = (base + " " + (prev[-220:] if usectx else "")).strip()[-(430 if quick else 700):]
    try:
        r = _whisper_run(wav, model, prompt, 1 if quick else 5)
    except subprocess.TimeoutExpired:
        raise ValueError("Whisper took too long on one piece. Try a smaller model.")
    except OSError as e:
        raise ValueError("Could not run whisper: " + str(e))
    out = r.stdout.decode("utf8", "replace")
    if "deprecated" in (out + r.stderr.decode("utf8", "replace")).lower() and len(out.strip()) < 400 and r.returncode != 0:
        raise ValueError("That whisper program is the old 'main' one. Use whisper-cli.exe instead.")
    if r.returncode != 0 and not out.strip():
        raise ValueError("Whisper stopped with an error: " + r.stderr.decode("utf8", "replace").strip()[-200:])
    raw = re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", " ", out)).strip()
    t = re.sub(r"\s+", " ", _CAPTION.sub(" ", raw)).strip()
    t2 = _collapse_loops(t)
    bad = _looped(t, t2) or (len(raw) > 0 and len(t) < 8 and not quick and usectx)      # stuck in a loop, or only a caption came back
    t = t2
    if bad and not quick and prompt != base:                                    # try again once without the earlier text as a hint
        try:
            return _whisper_text(wav, "", model, quick, False)
        except ValueError:
            pass
    if t.lower().strip(" .!,") in ("thank you", "thanks for watching", "you", "bye", "thank you for watching"):
        return ""
    if prompt and len(t) < len(prompt) + 20 and _norm(t) and _norm(t) in _norm(prompt):        # it only repeated what it was told
        return ""
    return t


def _add_seg(text, t, live=False):
    if not text:
        return
    prev = ""
    with LOCK:
        prev = SERMON["segs"][-1]["text"] if SERMON["segs"] else ""
        SERMON["segs"].append({"i": len(SERMON["segs"]), "t": int(t), "text": text})
        SERMON["err"] = ""
        _sess_save()
        sbump()
    if live:
        try:
            cap_push(text)
        except Exception:                                                       # noqa: BLE001
            pass
        try:
            heard_scan(text, prev)
        except Exception:                                                       # noqa: BLE001  listening must never stop the transcript
            pass
    ai_maybe(False)


# ---- Deepgram (cloud speech-to-text, optional) ----
_DG_TERMS = ["Habakkuk", "Zephaniah", "Haggai", "Obadiah", "Nahum", "Malachi", "Zechariah", "Deuteronomy", "Leviticus", "Ecclesiastes", "Lamentations",
             "Ezekiel", "Jeremiah", "Philemon", "Philippians", "Colossians", "Thessalonians", "Ephesians", "Galatians", "Corinthians", "Hebrews", "Revelation",
             "Holy Ghost", "Hallelujah"]


def _dg_url(extra=()):
    base = os.environ.get("SUNDAY_DEEPGRAM_BASE") or "https://api.deepgram.com"
    model = re.sub(r"[^A-Za-z0-9._-]", "", SC.get("dgmodel") or "") or "nova-3"
    lang = SC.get("lang") or "en"
    q = [("model", model), ("language", "multi" if lang == "auto" else lang), ("smart_format", "true"), ("punctuate", "true")] + list(extra)
    if model.startswith("nova-3"):                                              # nova-3 can be told words to listen for
        seen, terms = set(), []
        for t in [x.strip() for x in re.split(r"[,;\n]", SC.get("vocab", ""))] + _DG_TERMS:
            if t and t.lower() not in seen and len(t) <= 40:
                seen.add(t.lower())
                terms.append(t)
        q += [("keyterm", t) for t in terms[:60]]
    return base + "/v1/listen?" + urllib.parse.urlencode(q)


def _dg_post(url, data, ctype, size, timeout):
    if not SC.get("dgkey"):
        raise ValueError("Add your Deepgram key in Settings, Sermon tab.")
    rq = urllib.request.Request(url, data=data, method="POST", headers={"Authorization": "Token " + SC["dgkey"], "Content-Type": ctype, "Content-Length": str(size)})
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise ValueError("Deepgram did not accept the key. Check that you pasted all of it.")
        if e.code == 402:
            raise ValueError("Your Deepgram credit has run out. Add credit on the Deepgram website.")
        if e.code == 429:
            raise ValueError("Deepgram is busy or its limit was reached. Wait a moment and try again.")
        raise ValueError(f"Deepgram answered {e.code}")
    except (OSError, ValueError) as e:
        raise ValueError("Could not reach Deepgram. Check the internet connection. " + str(e)[:80])


def _dg_alt(j):
    try:
        return j["results"]["channels"][0]["alternatives"][0]
    except (KeyError, IndexError, TypeError):
        return {}


def _dg_text(wav):
    with open(wav, "rb") as f:
        data = f.read()
    return re.sub(r"\s+", " ", _dg_alt(_dg_post(_dg_url(), data, "audio/wav", len(data), 60)).get("transcript", "")).strip()


# ---- Deepgram live streaming: one WebSocket held open while the microphone is listening ----
import base64, hashlib, socket, ssl, struct


class _WS:
    """A very small WebSocket client (client side only), written with the standard library."""
    def __init__(self, url, headers, timeout=15):
        u = urllib.parse.urlparse(url)
        tls = u.scheme in ("wss", "https")
        host, port = u.hostname, u.port or (443 if tls else 80)
        raw = socket.create_connection((host, port), timeout=timeout)
        self.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host) if tls else raw
        key = base64.b64encode(os.urandom(16)).decode()
        path = (u.path or "/") + ("?" + u.query if u.query else "")
        hs = [f"GET {path} HTTP/1.1", f"Host: {u.netloc}", "Upgrade: websocket", "Connection: Upgrade", f"Sec-WebSocket-Key: {key}", "Sec-WebSocket-Version: 13"]
        hs += [f"{k}: {v}" for k, v in headers.items()]
        self.sock.sendall(("\r\n".join(hs) + "\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            c = self.sock.recv(4096)
            if not c:
                break
            buf += c
            if len(buf) > 65536:
                break
        head, _, self._rest = buf.partition(b"\r\n\r\n")
        line = head.split(b"\r\n")[0].decode("latin1", "replace")
        m = re.match(r"HTTP/1\.\d (\d+)", line)
        self.status = int(m.group(1)) if m else 0
        if self.status != 101:
            self.close()
            raise ValueError(str(self.status or "no answer"))
        self.sock.settimeout(1.0)
        self.closed = False
        self._lock = threading.Lock()

    def _read(self, n):
        out = b""
        while len(out) < n:
            if self._rest:
                take, self._rest = self._rest[:n - len(out)], self._rest[n - len(out):]
                out += take
                continue
            try:
                c = self.sock.recv(n - len(out))
            except socket.timeout:
                if self.closed:
                    raise OSError("closed")
                if not out:
                    raise
                continue
            if not c:
                raise OSError("connection closed")
            out += c
        return out

    def send(self, data, op=2):
        if isinstance(data, str):
            data, op = data.encode(), 1
        n = len(data)
        head = bytes([0x80 | op])
        head += bytes([0x80 | n]) if n < 126 else (b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n))
        mask = os.urandom(4)
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data)) if n < 4096 else _xor_mask(data, mask)
        with self._lock:
            self.sock.sendall(head + mask + body)

    def recv(self):
        """Next text message, or None on a quiet second. Raises OSError when the connection is gone."""
        msg, first = b"", None
        while True:
            try:
                h = self._read(2)
            except socket.timeout:
                return None
            fin, op, ln = h[0] & 0x80, h[0] & 0x0F, h[1] & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._read(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._read(8))[0]
            data = self._read(ln) if ln else b""
            if op == 8:
                raise OSError("closed by Deepgram")
            if op == 9:
                self.send(data, 10)
                continue
            if op == 10:
                continue
            if op in (1, 2):
                first = op
            msg += data
            if fin:
                return msg.decode("utf8", "replace") if first == 1 else ""

    def close(self):
        self.closed = True
        try:
            self.sock.close()
        except OSError:
            pass


def _xor_mask(data, mask):
    k = (mask * (len(data) // 4 + 1))[:len(data)]
    return (int.from_bytes(data, "big") ^ int.from_bytes(k, "big")).to_bytes(len(data), "big")


class DGLive:
    """Streams the microphone to Deepgram and files each finished phrase as it arrives."""
    def __init__(self):
        self.q = queue.Queue(maxsize=400)
        self.on = False
        self.t0 = 0.0
        self.base = 0
        self.thread = None
        self.ws = None
        self.up = False

    def start(self):
        self.stop()
        self.q = queue.Queue(maxsize=400)
        self.on = True
        self.t0 = time.time()
        self.base = SERMON["base"]
        SERMON["interim"] = ""
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        was = self.on
        self.on = False
        if was and self.thread:
            self.q.put(None)
            self.thread.join(4)
        SERMON["interim"] = ""

    def push(self, pcm):
        if self.on:
            try:
                self.q.put_nowait(pcm)
            except queue.Full:
                pass

    def _url(self):
        u = _dg_url([("encoding", "linear16"), ("sample_rate", "16000"), ("channels", "1"), ("interim_results", "true"),
                     ("endpointing", "400"), ("utterance_end_ms", "1000")])
        return re.sub(r"^http", "ws", u)

    def _err(self, msg):
        with LOCK:
            SERMON["err"] = msg
            sbump()

    def _run(self):
        fails = 0
        while self.on:
            try:
                ws = _WS(self._url(), {"Authorization": "Token " + SC["dgkey"]})
            except ValueError as e:
                code = str(e)
                if code in ("401", "403"):
                    self._err("Deepgram did not accept the key. Check that you pasted all of it.")
                    self.on = False
                    return
                if code == "402":
                    self._err("Your Deepgram credit has run out. Add credit on the Deepgram website.")
                    self.on = False
                    return
                fails += 1
                self._err("Could not start live listening with Deepgram (" + code + "). Trying again...")
            except OSError as e:
                fails += 1
                self._err("Could not reach Deepgram. Check the internet connection. " + str(e)[:60])
            else:
                fails = 0
                self.ws = ws
                self._err("")
                self._session(ws)
                ws.close()
            if fails >= 6:
                self._err("Live listening could not connect to Deepgram. Press Stop, then Listen to try again.")
                self.on = False
                return
            for _ in range(min(10, 2 + fails * 2)):
                if not self.on:
                    return
                time.sleep(0.5)

    def _session(self, ws):
        stop = threading.Event()

        def sender():
            last = time.time()
            try:
                while not stop.is_set():
                    try:
                        d = self.q.get(timeout=3)
                    except queue.Empty:
                        ws.send(json.dumps({"type": "KeepAlive"}))
                        continue
                    if d is None:
                        ws.send(json.dumps({"type": "CloseStream"}))
                        return
                    ws.send(d)
            except OSError:
                stop.set()

        th = threading.Thread(target=sender, daemon=True)
        th.start()
        closing_at = 0
        try:
            while not stop.is_set():
                if not self.on and not closing_at:
                    closing_at = time.time()
                if closing_at and time.time() - closing_at > 3:
                    break
                m = ws.recv()
                if m:
                    self._msg(m)
        except OSError:
            pass
        finally:
            stop.set()
            self.q.put(None) if not self.on else None

    def _msg(self, m):
        try:
            j = json.loads(m)
        except ValueError:
            return
        if j.get("type") != "Results":
            return
        try:
            alt = j["channel"]["alternatives"][0]
        except (KeyError, IndexError, TypeError):
            alt = {}
        text = re.sub(r"\s+", " ", alt.get("transcript", "") or "").strip()
        if not j.get("is_final"):
            if text != SERMON.get("interim", ""):
                SERMON["interim"] = text
                now = time.time()
                if now - getattr(self, "_ib", 0) > 0.35:
                    self._ib = now
                    sbump()
            return
        SERMON["interim"] = ""
        if text:
            _add_seg(text, self.base + max(0.0, float(j.get("start") or 0) if j.get("start") is not None else time.time() - self.t0), live=True)
        else:
            sbump()


DGL = DGLive()


def dg_stream_push(raw):
    DGL.push(raw)
    return {"ok": True}



def _transcribe_file_dg(path):
    try:
        with LOCK:
            SERMON["status"] = "Sending the recording to Deepgram..."
            sbump()
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            alt = _dg_alt(_dg_post(_dg_url(), f, mimetypes.guess_type(path)[0] or "application/octet-stream", size, 3600))
        base = SERMON["segs"][-1]["t"] + 30 if SERMON["segs"] else 0
        buckets = {}
        for w in alt.get("words") or []:
            buckets.setdefault(int(float(w.get("start", 0)) // 30), []).append(w.get("punctuated_word") or w.get("word", ""))
        if buckets:
            for i in sorted(buckets):
                _add_seg(" ".join(buckets[i]), base + i * 30)
        elif alt.get("transcript"):
            _add_seg(alt["transcript"], base)
    finally:
        with contextlib.suppress(OSError):
            os.remove(path)
        with LOCK:
            SERMON["progress"] = None
            SERMON["status"] = ""
            sbump()
        ai_maybe(True)


def _transcribe_pcm(pcm, t):
    samples = array.array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    if not samples:
        return
    rms = (sum(x * x for x in samples[::8]) / max(1, len(samples[::8]))) ** 0.5
    if rms < 35:                                    # silence: do not waste time (and whisper makes things up on silence)
        return
    os.makedirs(SERM_TMP, exist_ok=True)
    p = os.path.join(SERM_TMP, "chunk-" + uuid.uuid4().hex[:8] + ".wav")
    _wav_bytes_text(pcm, p)
    try:
        t0 = time.time()
        txt = _whisper_text(p, _prev_tail(), None, SC.get("speed") == "fast")
        with LOCK:
            SERMON["lag"] = [round(time.time() - t0, 1), round(len(samples) / 16000, 1)]
        _add_seg(txt, t, True)
    finally:
        with contextlib.suppress(OSError):
            os.remove(p)


def _transcribe_file(path):
    if SC.get("stt") == "deepgram":
        return _transcribe_file_dg(path)
    if not (SC["ffmpeg"] and os.path.isfile(SC["ffmpeg"])):
        raise ValueError("ffmpeg was not found. Check the paths in Settings, Sermon tab.")
    out = os.path.join(SERM_TMP, "f" + uuid.uuid4().hex[:6])
    os.makedirs(out, exist_ok=True)
    try:
        with LOCK:
            SERMON["status"] = "Preparing the recording..."
            sbump()
        r = subprocess.run([SC["ffmpeg"], "-y", "-i", path, "-vn", "-af", "highpass=f=80,lowpass=f=7600,dynaudnorm=f=200:g=15:p=0.9", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", "-f", "segment", "-segment_time", "30",
                            "-reset_timestamps", "1", os.path.join(out, "s%05d.wav")], capture_output=True, timeout=3600, creationflags=CNW)
        files = sorted(f for f in os.listdir(out) if f.endswith(".wav"))
        if not files:
            raise ValueError("ffmpeg could not read that file: " + r.stderr.decode("utf8", "replace").strip()[-160:])
        base = SERMON["segs"][-1]["t"] + 30 if SERMON["segs"] else 0
        for i, f in enumerate(files):
            if SERMON["cancel"]:
                break
            with LOCK:
                SERMON["progress"] = {"done": i, "total": len(files)}
                SERMON["status"] = f"Transcribing the recording ({i + 1} of {len(files)})..."
                sbump()
            _add_seg(_whisper_text(os.path.join(out, f), "", SC.get("model_rec"), False, False), base + i * 30)
    finally:
        shutil.rmtree(out, ignore_errors=True)
        with contextlib.suppress(OSError):
            os.remove(path)
        with LOCK:
            SERMON["progress"] = None
            SERMON["status"] = ""
            sbump()
        ai_maybe(True)


def sermon_worker():
    while True:
        job = SQ.get()
        try:
            if job[0] == "pcm":
                _transcribe_pcm(job[1], job[2])
            elif job[0] == "file":
                SERMON["cancel"] = False
                _transcribe_file(job[1])
        except ValueError as e:
            with LOCK:
                SERMON["err"] = str(e)
                sbump()
        except Exception as e:                                                  # noqa: BLE001
            with LOCK:
                SERMON["err"] = "Something unexpected went wrong: " + str(e)
                sbump()
        finally:
            with LOCK:
                SERMON["queue"] = SQ.qsize()
                sbump()
            if job[0] == "pcm" and SQ.empty() and not SERMON["mic"]:
                ai_maybe(True)



# ---- listening for scripture: spoken references open by themselves, quoted text asks first ----
HEARD = []                       # recent things the app heard: [{id, kind, label, ref, text, heard, state, t}]
HEARD_OPEN = []                  # passages put on screen from speech: (book, chapter, first verse or None, last verse or None, time)
AUTO = {"w": [], "n": 0, "mark": 0, "t": 0.0}   # words heard from the microphone, for following the reading
HEARD_SEEN = {}                  # key -> time, so the same reference is not handled twice in a row
_ONES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
         "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_PREFIX = {"first": 1, "second": 2, "third": 3, "1st": 1, "2nd": 2, "3rd": 3}
_SPOKEN_BOOKS = {}
for _b, _r, _k in _BOOKS:
    _SPOKEN_BOOKS[_b.lower()] = (_b, _r)
for _k, _b in (("psalms", "Psalm"), ("song of songs", "Song of Solomon"), ("songs of solomon", "Song of Solomon"), ("song of solomon", "Song of Solomon"),
               ("revelations", "Revelation"), ("the revelation", "Revelation"), ("revelation of john", "Revelation"), ("acts of the apostles", "Acts"),
               ("proverb", "Proverbs"), ("lamentation", "Lamentations"), ("philippian", "Philippians"), ("ecclesiastes", "Ecclesiastes")):
    _bb = next((x for x in _BOOKS if x[0] == _b), None)
    if _bb:
        _SPOKEN_BOOKS[_k] = (_bb[0], _bb[1])
for _k, (_b, _r) in list(ALIASES.items()):                           # Spanish, French, Swahili and Creole names, spoken: "Juan 3:16", "Mateo cinco"
    if len(_k) >= 5 and _k not in _SPOKEN_BOOKS and (_b, _r) in {(x[0], x[1]) for x in _BOOKS_X}:
        _SPOKEN_BOOKS[_k] = (_b, _r)


def spoken_register(bible):
    """A loaded Bible's own book names can be spoken too ('Farawa 1:1'); only one-word names, so the speech reader can find them."""
    for canon, nm in (bible.names or {}).items():
        k = re.sub(r"[^a-z]", "", _fold(nm))
        base = re.sub(r"^[1-3]\s*", "", canon)
        bb = next((x for x in _BOOKS if x[0].lower() == base.lower() or (base == "Psalms" and x[0] == "Psalm")), None)
        if bb and len(k) >= 4 and re.fullmatch(r"[a-z]+", _fold(re.sub(r"^[1-3]\s*", "", nm)).replace(" ", "")) and k not in ALIASES:
            _SPOKEN_BOOKS.setdefault(_fold(re.sub(r"^[1-3]\s*", "", nm)).strip(), (bb[0], bb[1]))


_AMBIG = {"Job", "Mark", "Acts", "Amos", "James", "John", "Luke", "Ruth", "Jude", "Numbers", "Judges", "Joel", "Titus", "Esther", "Daniel", "Matthew", "Kings", "Samuel", "Peter", "Timothy", "Hebrews", "Philemon"}
_FUZZ_BOOKS = [k for k in _SPOKEN_BOOKS if " " not in k and len(k) >= 6]
_STRONG = {"turn", "turning", "open", "opened", "flip", "look", "looking", "go", "find", "read", "reading", "bible", "scripture", "passage", "text"}
_WEAK = {"in", "from", "to", "book", "gospel", "letter", "epistle", "at"}


def _read_small(tk, i):
    """A number below 100 spoken in words, starting at tokens[i] -> (value, next index) or None."""
    if i >= len(tk) or tk[i][0] != "w":
        return None
    w = tk[i][1]
    if w in _TENS:
        v, i = _TENS[w], i + 1
        if i < len(tk) and tk[i][0] == "w" and tk[i][1] in _ONES and _ONES[tk[i][1]] < 10:
            v, i = v + _ONES[tk[i][1]], i + 1
        return v, i
    if w in _ONES:
        return _ONES[w], i + 1
    return None


def _speech_tokens(text):
    raw = re.findall(r"\d+(?:st|nd|rd)?|[a-z]+(?:'[a-z]+)?|[:,\-\u2013\u2014]", text.lower())
    seq = [("w", x) for x in raw]
    tk, i = [], 0
    while i < len(raw):
        w = raw[i]
        if re.fullmatch(r"\d+(?:st|nd|rd)", w):
            tk.append(("o", int(re.match(r"\d+", w).group())))
        elif w.isdigit():
            tk.append(("n", int(w)))
        elif w in (":", ",", "-", "\u2013", "\u2014"):
            tk.append(("p", ":" if w in (":", ",") else "-"))
        elif w in _TENS or w in _ONES:
            if w in _ONES and _ONES[w] < 10 and i + 1 < len(raw) and raw[i + 1] == "hundred":
                v, j = _ONES[w] * 100, i + 2
                if j < len(raw) and raw[j] == "and":
                    j += 1
                r = _read_small(seq, j)
                if r:
                    v, j = v + r[0], r[1]
                tk.append(("n", v))
                i = j
                continue
            r = _read_small(seq, i)
            tk.append(("n", r[0]))
            i = r[1]
            continue
        else:
            tk.append(("w", w))
        i += 1
    return tk


_ACCENT = {"tree": "three", "tirty": "thirty", "dirty": "thirty", "tirteen": "thirteen", "tirtin": "thirteen", "fiften": "fifteen", "sixten": "sixteen",
           "sixtin": "sixteen", "seventin": "seventeen", "eighten": "eighteen", "ninten": "nineteen", "fordy": "forty", "fotty": "forty", "fifti": "fifty",
           "sixti": "sixty", "sevinti": "seventy", "eighti": "eighty", "ninety": "ninety", "wan": "one", "tuenty": "twenty", "twenti": "twenty", "twinty": "twenty",
           "sebin": "seven", "sevin": "seven", "nain": "nine", "tin": "ten", "elevin": "eleven", "twelf": "twelve"}


def _accent_fix(text):
    """Numbers spoken with a strong accent often come out spelt as they sound ("tree", "tirty"). Only touched right after a Bible book name."""
    ws = re.findall(r"\S+", text)
    out, left = [], 0
    for w in ws:
        lw = re.sub(r"[^a-z']", "", w.lower()).replace("'", "")
        if lw in _SPOKEN_BOOKS or lw in ("chapter", "verse", "verses"):
            left = 7
        elif left:
            left -= 1
            if lw in _ACCENT:
                w = _ACCENT[lw] + re.sub(r"^[A-Za-z']+", "", w)
        out.append(w)
    return " ".join(out)


def spoken_refs(text):
    """Find Bible references a speaker calls out: 'John 3:16', 'John three sixteen', 'turn to Psalm 23', 'first Corinthians 13 verses 4 to 7'.
    Returns [(book, ranges, strong)]: strong=True when the verse was given or the speaker clearly said to turn to it."""
    tk = _speech_tokens(_accent_fix(_fold(text)))
    for i, t in enumerate(tk):                                       # a book name Whisper spelt a little wrong: "Roman's 8", "Philipians 4"
        if t[0] == "w" and i + 1 < len(tk) and tk[i + 1][0] == "n" and t[1] not in _SPOKEN_BOOKS:
            w = t[1].replace("'", "")
            if w in _SPOKEN_BOOKS:
                tk[i] = ("w", w)
            elif len(w) >= 6:
                m = difflib.get_close_matches(w, _FUZZ_BOOKS, n=1, cutoff=0.84)
                if m:
                    tk[i] = ("w", m[0])
    out, n = [], len(tk)
    i = 0
    while i < n:
        hit = None
        for k in (4, 3, 2, 1):
            if i + k <= n and all(t[0] == "w" for t in tk[i:i + k]):
                nm = " ".join(t[1] for t in tk[i:i + k])
                if nm in _SPOKEN_BOOKS:
                    hit = (nm, k)
                    break
        if not hit:
            i += 1
            continue
        nm, k = hit
        base, rule = _SPOKEN_BOOKS[nm]
        pre = None
        if i > 0 and (tk[i - 1][0] in ("n", "o") and 1 <= tk[i - 1][1] <= 3 or (tk[i - 1][0] == "w" and tk[i - 1][1] in _PREFIX)):
            pre = tk[i - 1][1] if tk[i - 1][0] != "w" else _PREFIX[tk[i - 1][1]]
            if i > 1 and tk[i - 2][0] == "w" and tk[i - 2][1] in ("verse", "verses", "chapter"):
                pre = None
        if rule == 2 and not pre:
            i += k
            continue
        book = _canon(base, str(pre) if (pre and rule) else None, rule) if rule else base
        if not book:
            i += k
            continue
        j = i + k
        had_ch = False
        if j < n and tk[j] == ("w", "chapter"):
            had_ch, j = True, j + 1
        if book in ONE_CHAPTER and j + 1 < n and tk[j] == ("w", "verse") and tk[j + 1][0] == "n":
            j += 1
        if j >= n or tk[j][0] != "n":
            i += k
            continue
        ch = tk[j][1]
        j += 1
        verse = v2 = None
        if j + 1 < n and tk[j] in (("w", "and"), ("w", "at"), ("w", "in"), ("w", "from")) and tk[j + 1][0] == "w" and tk[j + 1][1] in ("verse", "verses", "versus"):
            j += 1                                                       # "Psalm 49 and verse 20"
        if book in ONE_CHAPTER:
            verse, ch = ch, 1
        if verse is not None:
            pass
        elif j < n and tk[j] == ("p", ":"):
            if j + 1 < n and tk[j + 1][0] == "n":
                verse, j = tk[j + 1][1], j + 2
            elif j + 2 < n and tk[j + 1][0] == "w" and tk[j + 1][1] in ("verse", "verses", "versus") and tk[j + 2][0] == "n":
                verse, j = tk[j + 2][1], j + 3                           # "Psalm 49, verse 20"
        elif j < n and tk[j][0] == "w" and tk[j][1] in ("verse", "verses", "versus"):
            if j + 1 < n and tk[j + 1][0] == "n":
                verse, j = tk[j + 1][1], j + 2
        elif j < n and tk[j][0] == "n" and not had_ch:
            verse, j = tk[j][1], j + 1                                   # "John three sixteen"
        if verse is not None and j < n and ((tk[j][0] == "w" and tk[j][1] in ("to", "through", "thru")) or tk[j] == ("p", "-")):
            if j + 1 < n and tk[j + 1][0] == "n" and tk[j + 1][1] >= verse:
                v2, j = tk[j + 1][1], j + 2
        if verse is not None:
            ranges, strong = [(ch, verse, ch, v2 or verse)], True
        else:
            before = {t[1] for t in tk[max(0, i - 6):i] if t[0] == "w"}
            strong = bool(before & _STRONG) or had_ch or book not in _AMBIG
            if not (strong or before & _WEAK):
                i = j
                continue
            ranges = [(ch, None, ch, None)]
        out.append((book, ranges, strong))
        i = j
    return out


# -- finding verses that are being read aloud or paraphrased
_WSTOP = set(SEARCH_STOP) | set("""a an the and but for nor yet so of to in on at by with from into unto upon that this these those there their they them then than what when where which who whom whose
will would shall should can could may might must do does did done have has had been being was were are not our your his her its you thou thee thy thine ye we us me my mine him she it said say saith""".split())
_IDX = {}


def _stem(w):
    for suf in ("eth", "est", "ing", "ed", "es", "s", "th"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            w = w[:-len(suf)]
            break
    return w.rstrip("e")


def _content(text):
    return [_stem(w) for w in re.findall(r"[a-z']+", text.lower().replace("'s", "")) if len(w) > 2 and w not in _WSTOP]


def _bible_idx(bb):
    key = (bb.id, bb.count)
    ix = _IDX.get(key)
    if ix:
        return ix
    meta, vst, post = [], [], {}
    for book in CANON:
        for c, vs in (bb.books.get(book) or {}).items():
            for v, t in vs.items():
                st = set(_content(t))
                if len(st) < 3:
                    continue
                n = len(meta)
                meta.append((book, c, v))
                vst.append(st)
                for w in st:
                    post.setdefault(w, []).append(n)
    N = max(1, len(meta))
    idf = {w: math.log(N / len(p)) for w, p in post.items()}
    ix = {"meta": meta, "vst": vst, "post": post, "idf": idf}
    for k in [k for k in _IDX if k[0] == bb.id]:
        _IDX.pop(k, None)
    _IDX[key] = ix
    return ix


def quoted_verses(text, bb):
    """Verses that this speech reads out or closely paraphrases -> [(score, book, c, v)] best first."""
    ix = _bible_idx(bb)
    words = re.findall(r"[a-z']+", text.lower())
    if len(words) < 8:
        return []
    wins = [words[a:a + 20] for a in range(0, max(1, len(words) - 12), 6)]
    best = {}
    for win in wins:
        S = set(_content(" ".join(win)))
        if len(S) < 4:
            continue
        idf = ix["idf"]
        tot = sum(idf.get(w, 4.0) for w in S) or 1.0
        cnt = {}
        for w in S:
            p = ix["post"].get(w)
            if p and len(p) <= 900:
                for n in p:
                    cnt[n] = cnt.get(n, 0) + 1
        for n, c in cnt.items():
            if c < 4:
                continue
            vs = ix["vst"][n]
            m = S & vs
            if len(m) < (4 if len(vs) <= 6 else 5):
                continue
            mi = sum(idf[w] for w in m)
            wc = mi / tot
            vc = mi / (sum(idf[w] for w in vs) or 1.0)
            if (wc >= 0.6 and vc >= 0.35) or (wc >= 0.5 and vc >= 0.55):
                sc = wc * 0.5 + vc * 0.5
                if sc > best.get(n, 0):
                    best[n] = sc
    res = sorted(((sc, ) + ix["meta"][n] for n, sc in best.items()), reverse=True)
    return res[:3]


def _heard_add(kind, label, ref, text, heard, state):
    e = {"id": new_id(), "kind": kind, "label": label, "ref": ref, "text": text[:300], "heard": heard[:160], "state": state, "t": time.time()}
    HEARD.insert(0, e)
    del HEARD[30:]
    return e


def _heard_seen(key, secs):
    now = time.time()
    for k in [k for k, t in HEARD_SEEN.items() if now - t > 900]:
        HEARD_SEEN.pop(k, None)
    if key in HEARD_SEEN and now - HEARD_SEEN[key] < secs:
        return True
    HEARD_SEEN[key] = now
    return False


def _covers(lb, book, c, v):
    """Does an opened reference like 'John 3:16-18' include this verse?"""
    try:
        for b, ranges, _ in parse_query(lb):
            if b == book:
                for c1, v1, c2, v2 in ranges:
                    if c1 <= c <= c2 and (v1 is None or c > c1 or v >= v1) and (v2 is None or c < c2 or v <= v2):
                        return True
    except ValueError:
        pass
    return False


def spoken_nav(text, ctx_refs=()):
    """The speaker moves around the passage that is on screen: 'next verse', 'previous verse', 'go back a verse', 'verse 17', 'verses 4 to 7',
    'chapter 5 verse 3' (no book name). Returns a label such as 'John 3:17' to open, or None."""
    with LOCK:
        if LIVE.get("mode") != "scripture" or not LIVE.get("book") or not LIVE.get("chapter") or not LIVE.get("verse"):
            return None
        book, c, v = LIVE["book"], LIVE["chapter"], LIVE["verse"]
    tk = _speech_tokens(_accent_fix(text))
    n = len(tk)
    seen_v = {r[0][1] for _, r, _ in ctx_refs if r and r[0][1]} | {r[0][3] for _, r, _ in ctx_refs if r and r[0][3]}

    def ok(ch, a, b):
        try:
            get_bible(ACTIVE["id"]).verses(book, [(ch, a, ch, b)])
            return True
        except ValueError:
            return False

    def lab(ch, a, b):
        return _ref_label(book, [(ch, a, ch, b)])
    for i, t in enumerate(tk):
        if t[0] != "w":
            continue
        w = t[1]
        nxt = tk[i + 1] if i + 1 < n else None
        if w in ("verse", "versus") and i > 0 and tk[i - 1][0] == "w" and tk[i - 1][1] in ("next", "following"):
            return lab(c, v + 1, v + 1) if ok(c, v + 1, v + 1) else (lab(c + 1, 1, 1) if ok(c + 1, 1, 1) else None)
        if w in ("verse", "versus") and i > 0 and tk[i - 1][0] == "w" and tk[i - 1][1] in ("previous", "preceding"):
            return lab(c, v - 1, v - 1) if v > 1 and ok(c, v - 1, v - 1) else None
        if w in ("verse", "versus") and i > 0:                                      # "go back a verse", "back one verse"
            k = i - 1
            if tk[k] in (("w", "a"), ("n", 1)):
                k -= 1
            if k >= 0 and tk[k] == ("w", "back") and k < i - 1:
                return lab(c, v - 1, v - 1) if v > 1 and ok(c, v - 1, v - 1) else None
        ch, vi = c, None
        if w == "chapter" and nxt and nxt[0] == "n" and i + 3 < n + 0 and tk[i + 2] in (("w", "verse"), ("w", "versus"), ("p", ":")) and tk[i + 3][0] == "n":
            ch, vi = nxt[1], i + 3
        elif w in ("verse", "verses", "versus") and nxt and nxt[0] == "n":
            vi = i + 1
        if vi is None:
            continue
        a = tk[vi][1]
        b = a
        if vi + 2 < n and (tk[vi + 1] in (("w", "to"), ("w", "through"), ("w", "thru"), ("p", "-"))) and tk[vi + 2][0] == "n" and tk[vi + 2][1] >= a:
            b = tk[vi + 2][1]
        if ch == c and (a in seen_v or (a == v and b == a)):
            continue                                                                # already on it, or it belongs to a reference named in full
        if ok(ch, a, b):
            return lab(ch, a, b)
    return None


def _wnorm(t):
    return re.findall(r"[a-z0-9']+", _accent_fix(t).lower().replace("\u2019", "'"))


def _weq(a, b):
    return a == b or (len(a) > 4 and len(b) > 4 and a[:4] == b[:4] and abs(len(a) - len(b)) <= 3)


def _read_match(heard, target):
    """How many of the first words of `target` were heard, in order, in `heard`? -> (matched, needed)."""
    tw = _wnorm(target)[:8]
    if len(tw) < 3:
        return 0, 99
    need = min(5, max(3, int(len(tw) * 0.7 + 0.5)))
    got, j = 0, 0
    for w in tw:
        k = j
        while k < len(heard) and not _weq(w, heard[k]):
            k += 1
        if k < len(heard):
            got += 1
            j = k + 1
    return got, need


def follow_reading(text):
    """The minister reads the verse after the one on screen -> put that verse on screen (Settings: autoadv). Never raises."""
    AUTO["w"].extend(_wnorm(text))
    AUTO["n"] += len(_wnorm(text))
    del AUTO["w"][:-80]
    if SETTINGS.get("autoadv", "off") != "on" or not BIBLE.loaded:
        return
    now = time.time()
    with LOCK:
        if LIVE.get("mode") != "scripture" or not LIVE.get("book") or now - AUTO["t"] < 2.0:
            return
        fresh = max(0, AUTO["n"] - AUTO["mark"])
        heard = AUTO["w"][-min(len(AUTO["w"]), fresh, 26):] if fresh else []
        if len(heard) < 3:
            return
        b, c, v = LIVE["book"], LIVE["chapter"], LIVE["verse"]
        cur = get_bible(_vid())
        cands = []
        if SETTINGS.get("view", "verse") == "verse" or not LIVE_PAGES:
            try:
                n1 = cur.nxt(b, c, v)
                n2 = cur.nxt(*n1) if n1 else None
            except KeyError:
                n1 = n2 = None
            for i, n in enumerate((n1, n2)):
                if n:
                    cands.append((n, i, _vtext(cur, *n)))
        elif LIVE.get("page", 0) + 1 < len(LIVE_PAGES):
            pg = LIVE_PAGES[LIVE["page"] + 1]
            cands.append((LIVE["page"] + 1, 0, " ".join(x["t"] for x in pg[:2])))
        for tgt, skip, vt in cands:
            got, need = _read_match(heard, vt)
            if got >= need + skip:
                if isinstance(tgt, int):
                    set_page(tgt)
                else:
                    show_cursor(*tgt)
                AUTO["mark"] = AUTO["n"]
                AUTO["t"] = now
                return


def heard_scan(text, prev=""):
    """Look at new words from the live microphone. Called after every transcribed piece; never raises."""
    if not BIBLE.loaded or not text:
        return
    try:
        follow_reading(text)
    except Exception:                                                               # noqa: BLE001
        pass
    mode_ref, mode_txt = SETTINGS.get("hear_ref", "auto"), SETTINGS.get("hear_txt", "ask")
    if mode_ref == "off" and mode_txt == "off":
        return
    ctx = " ".join(prev.split()[-10:] + [text]) if prev else text
    snippet = " ".join(text.split()[:30])
    handled = set()
    opened = []
    with LOCK:
        if mode_ref != "off":
            for book, ranges, strong in spoken_refs(ctx):
                label = _ref_label(book, ranges)
                try:
                    get_bible(ACTIVE["id"]).verses(book, ranges)
                except ValueError:
                    continue
                handled.add((book, ranges[0][0], ranges[0][1]))
                if _heard_seen("r:" + label, 120):
                    continue
                if strong and mode_ref == "auto":
                    opened.append((label, snippet))
                else:
                    _heard_add("ref", label, label, "", snippet, "ask")
    if mode_ref != "off":
        try:
            if not spoken_refs(text):
                nl = spoken_nav(text, spoken_refs(ctx))
                if nl and not _heard_seen("n:" + nl, 1.5):
                    if mode_ref == "auto":
                        opened.append((nl, snippet))
                    else:
                        with LOCK:
                            _heard_add("ref", nl, nl, "", snippet, "ask")
        except Exception:                                                           # noqa: BLE001  never stop the listening
            pass
    for label, snip in opened:
        try:
            api_show({"q": label})
            with LOCK:
                HEARD_OPEN.append((label, time.time()))
                del HEARD_OPEN[:-10]
                _heard_add("ref", label, label, "", snip, "opened")
        except ValueError:
            pass
    if mode_txt != "off":
        recent = " ".join(x["text"] for x in SERMON["segs"][-8:])           # live phrases are short: a long verse spans several of them
        if text[-30:] not in recent[-60:]:
            recent += " " + text
        wide = " ".join(recent.split()[-34:])
        for bid, bb in list(BIBLES.items()):
            found = quoted_verses(ctx, bb) or (quoted_verses(wide, bb) if len(wide.split()) > len(ctx.split()) else [])
            if not found:
                continue
            sc, book, c, v = found[0]
            if (book, c, v) in handled or any(h[0] == book and h[1] == c and h[2] in (None, v) for h in handled):
                break
            label = vref(book, c, v)
            if any(time.time() - t0 < 300 and (lb == label or lb == f"{book} {c}" or _covers(lb, book, c, v)) for lb, t0 in HEARD_OPEN):
                break                                                        # it was just opened by name: no need to ask again
            with LOCK:
                if _heard_seen("t:" + label, 300):
                    break
                vtxt = (bb.books.get(book, {}).get(c, {}) or {}).get(v, "")
                _heard_add("text", label, label, vtxt, snippet, "ask")
            break
    with LOCK:
        bump()


def api_heard_act(req):
    i, act = str(req.get("id") or ""), req.get("act")
    e = next((x for x in HEARD if str(x["id"]) == i), None)
    if not e:
        raise ValueError("That is no longer in the list.")
    if act == "show":
        api_show({"q": e["ref"]})
        e["state"] = "shown"
    elif act == "queue":
        api_queue_add({"q": e["ref"]})
        e["state"] = "queued"
    else:
        e["state"] = "ignored"
        HEARD_SEEN["r:" + e["ref"]] = time.time() + 480
        HEARD_SEEN["t:" + e["ref"]] = time.time() + 300
    bump()
    return {"ok": True}


def api_heard_set(req):
    if req.get("hear_ref") in ("auto", "ask", "off"):
        SETTINGS["hear_ref"] = req["hear_ref"]
    if req.get("autoadv") in ("on", "off"):
        SETTINGS["autoadv"] = req["autoadv"]
        AUTO["mark"] = AUTO["n"]
    if req.get("hear_txt") in ("ask", "off"):
        SETTINGS["hear_txt"] = req["hear_txt"]
    _write(SETTINGS_PATH, SETTINGS)
    bump()
    return {"ok": True}


def api_heard_try(req):
    """Type what a preacher might say, to see what the app would do (no microphone needed)."""
    need_bible()
    t = str(req.get("text") or "")[:1500]
    if not t.strip():
        raise ValueError("Type a sentence first.")
    heard_scan(t, "")
    return {"ok": True}


def api_heard_clear(req):
    HEARD.clear()
    HEARD_SEEN.clear()
    bump()
    return {"ok": True}


# ---- Claude (optional): flags quotable lines and keeps running notes --------
AI_SYS = ("You help a church media team during a live sermon. You are given the notes so far (JSON) and the NEW transcript text since then. "
          "Return ONLY one JSON object, with no other text, using these keys: "
          "summary (2 to 4 sentences covering the whole message so far); "
          "points (array of short strings: the main points in order; if the speaker numbered or itemised things, keep those items in the speaker's order and wording); "
          "quotes (array of up to 12 objects {text, why}: short, powerful, standalone lines worth putting on a screen; text MUST be copied word for word from the transcript, "
          "one or two sentences, under 30 words; why is 3 to 8 words); keywords (array of up to 12 important words or short phrases); "
          "scripture (array of Bible references mentioned, like 'Romans 8:1'). Keep earlier good quotes unless clearly weak. "
          "The transcript is speech-to-text and may have small errors. Never invent content.")
NOTE_SYS = ("Write clean, well-formatted sermon notes in Markdown from this transcript of a message. Give a title, the main scripture, then the points in order. "
            "If the speaker itemised things (for example 'three reasons'), itemise them the same way with their sub-points. Put the most quotable lines in as bold quote lines. "
            "Finish with a short summary and application. Do not invent anything the speaker did not say. The transcript is speech-to-text and may have small errors.")


AI_NAME = {"claude": "Claude", "gemini": "Gemini", "ollama": "Ollama"}


def _ai_name():
    return AI_NAME.get(SC.get("ai"), "Claude")


def _http_json(url, headers, body, timeout, who):
    rq = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers=dict(headers, **{"content-type": "application/json"}))
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = ""
        with contextlib.suppress(Exception):
            j = json.loads(e.read())
            err = j.get("error", {})
            detail = err.get("message", "") if isinstance(err, dict) else str(err)
        if who == "Gemini" and e.code == 429:
            raise ValueError("Gemini's free limit was reached for now. Wait a minute and try again.")
        if who == "Gemini" and e.code in (400, 403) and "key" in detail.lower():
            raise ValueError("Gemini did not accept the key. Check that you pasted it all.")
        if who == "Ollama" and e.code == 404:
            raise ValueError(f"Ollama does not have the model '{SC['omodel']}'. In a Command Prompt run:  ollama pull {SC['omodel']}")
        raise ValueError(f"{who} answered {e.code}" + (": " + detail[:160] if detail else ""))
    except (OSError, ValueError) as e:
        if who == "Ollama":
            raise ValueError("Could not reach Ollama. Open the Ollama app (or run 'ollama serve') and try again.")
        raise ValueError(f"Could not reach {who}: " + str(e)[:120])


def claude_call(system, user, max_tokens, timeout=90):
    base = os.environ.get("SUNDAY_API_BASE", "https://api.anthropic.com").rstrip("/")
    d = _http_json(base + "/v1/messages", {"x-api-key": SC["apikey"], "anthropic-version": "2023-06-01"},
                   {"model": SC["claude"] or "claude-sonnet-5-5", "max_tokens": max_tokens, "system": system,
                    "messages": [{"role": "user", "content": user}]}, timeout, "Claude")
    return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")


def gemini_call(system, user, max_tokens, as_json, timeout=120):
    base = os.environ.get("SUNDAY_GEMINI_BASE", "https://generativelanguage.googleapis.com").rstrip("/")
    cfg = {"maxOutputTokens": max_tokens * 2 + 1500, "temperature": 0.3}
    if as_json:
        cfg["responseMimeType"] = "application/json"
    d = _http_json(f"{base}/v1beta/models/{SC['gmodel'] or 'gemini-flash-latest'}:generateContent", {"x-goog-api-key": SC["gkey"]},
                   {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}], "generationConfig": cfg}, timeout, "Gemini")
    c = (d.get("candidates") or [{}])[0]
    t = "".join(x.get("text", "") for x in (c.get("content") or {}).get("parts", []))
    if not t:
        raise ValueError("Gemini sent nothing back" + (" (" + str(c.get("finishReason")) + ")" if c.get("finishReason") else "") + ".")
    return t


def ollama_call(system, user, max_tokens, as_json):
    base = (SC["ourl"] or "http://127.0.0.1:11434").rstrip("/")
    body = {"model": SC["omodel"], "stream": False, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"num_ctx": 6144, "temperature": 0.2, "num_predict": max_tokens}}
    if as_json:
        body["format"] = "json"
    d = _http_json(base + "/api/chat", {}, body, 1500, "Ollama")
    return (d.get("message") or {}).get("content", "")


def llm_call(system, user, max_tokens, as_json=False, timeout=None):
    p = SC.get("ai", "claude")
    if p == "gemini":
        return gemini_call(system, user, max_tokens, as_json, timeout or 120)
    if p == "ollama":
        return ollama_call(system, user, max_tokens, as_json)
    return claude_call(system, user, max_tokens, timeout or 90)


def _json_from(t):
    t = t.strip()
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b < a:
        raise ValueError(_ai_name() + "'s answer was not in the expected shape.")
    return json.loads(t[a:b + 1])


def ai_ready():
    p = SC.get("ai", "claude")
    have = SC["apikey"] if p == "claude" else SC["gkey"] if p == "gemini" else (SC["omodel"] and SC["ourl"])
    return bool(SC["use_ai"] and have)


def ai_maybe(force):
    with LOCK:
        if not ai_ready() or SERMON["ai_busy"]:
            return
        local = SC.get("ai") == "ollama"
        if local and (SERMON["mic"] or not SQ.empty()):
            return                                   # Ollama waits until listening has stopped, so Whisper keeps all the computer
        allw = _full_text().split()
        words = len(allw)
        new = words - SERMON["aw"]
        if new < (1 if force else 40) or (not force and not local and time.time() - SERMON["ai_at"] < AI_GAP):
            return
        SERMON["ai_busy"] = True
        if local:                                    # small sections, one after another
            chunk = allw[SERMON["aw"]:SERMON["aw"] + 800]
            words = SERMON["aw"] + len(chunk)
            args = (" ".join(chunk), dict(SERMON["ai"] or EMPTY_A), words)
            SERMON["status"] = f"Ollama is reading the sermon ({words} of {len(allw)} words)..."
        else:
            segs = SERMON["segs"]
            tail, n = [], 0
            for x in reversed(segs):                # only the part the AI has not seen yet
                tail.insert(0, x["text"])
                n += len(x["text"].split())
                if n >= new:
                    break
            args = (" ".join(tail), dict(SERMON["ai"] or EMPTY_A), words)
        sbump()
    threading.Thread(target=_ai_worker, args=args, daemon=True).start()


def _ai_worker(new_text, prev, words):
    err, res = "", None
    try:
        txt = llm_call(AI_SYS, "NOTES SO FAR:\n" + json.dumps(prev) + "\n\nNEW TRANSCRIPT:\n" + new_text, 2500, True)
        d = _json_from(txt)
        with LOCK:
            full = _norm(_full_text())
        qs = []
        for q in (d.get("quotes") or [])[:16]:
            t = str((q or {}).get("text") if isinstance(q, dict) else q or "").strip()
            if t and _norm(t) in full:                       # only lines that were really said
                qs.append({"text": t, "why": str(q.get("why") or "")[:60] if isinstance(q, dict) else ""})
        res = {"summary": str(d.get("summary") or "")[:1200], "points": [str(x)[:200] for x in (d.get("points") or [])][:30], "quotes": qs,
               "keywords": [str(x)[:40] for x in (d.get("keywords") or [])][:12], "scripture": [str(x)[:40] for x in (d.get("scripture") or [])][:20]}
    except ValueError as e:
        err = str(e)
    except Exception as e:                                                      # noqa: BLE001
        err = _ai_name() + "'s notes failed: " + str(e)[:100]
    with LOCK:
        SERMON["ai_busy"] = False
        SERMON["ai_at"] = time.time()
        if str(SERMON["status"]).startswith("Ollama"):
            SERMON["status"] = ""
        if res is not None:
            SERMON["ai"], SERMON["aw"], SERMON["aerr"] = res, words, ""
            _sess_save()
        else:
            SERMON["aerr"] = err
        sbump()
    if res is not None and len(_full_text().split()) - words >= 40:
        ai_maybe(False)


def _local_note():
    a = _shown()
    L = ["# Sermon notes", ""]
    if a["scripture"]:
        L += ["**Scripture:** " + ", ".join(a["scripture"]), ""]
    if a["points"]:
        L += ["## Points", ""] + [f"{i + 1}. {p}" for i, p in enumerate(a["points"])] + [""]
    if a["quotes"]:
        L += ["## Quotable lines", ""] + [f"> **{q['text']}**" + "\n" for q in a["quotes"]]
    if a["keywords"]:
        L += ["**Key words:** " + ", ".join(a["keywords"]), ""]
    L += ["## Transcript", "", _full_text()]
    return "\n".join(L)


def _note_worker():
    err = ""
    note = ""
    try:
        if SC.get("ai") == "ollama":                 # a small local model cannot read a whole sermon at once: write from the notes it made
            for _ in range(40):
                with LOCK:
                    left = len(_full_text().split()) - SERMON["aw"]
                if left < 40:
                    break
                ai_maybe(True)
                time.sleep(1)
                while SERMON["ai_busy"]:
                    time.sleep(1)
                if SERMON["aerr"]:
                    raise ValueError(SERMON["aerr"])
            a = _shown()
            note = llm_call(NOTE_SYS, "These are the notes made from the sermon so far (JSON). Write the final notes from them.\n" + json.dumps(a), 1800).strip()
        else:
            with LOCK:
                full = _full_text()
            note = llm_call(NOTE_SYS, full[-90000:], 4000, timeout=300).strip()
    except ValueError as e:
        err = str(e)
    except Exception as e:                                                     # noqa: BLE001  never leave the button stuck on "Writing the note..."
        err = "Something went wrong while writing the note: " + str(e)[:150]
    with LOCK:
        SERMON["noting"] = False
        if note:
            SERMON["note"], SERMON["aerr"] = note, ""
            _sess_save()
        else:
            e0 = (err or "No note came back.").strip()
            SERMON["aerr"] = e0 + ("" if SERMON["note"] else ("" if e0[-1] in ".!?" else ".") + " Here is a plain note made without AI instead.")
            if not SERMON["note"]:
                SERMON["note"] = _local_note()
                _sess_save()
        sbump()


def _model_rank(p):
    n = os.path.basename(p).lower()
    order = ["small.en", "base.en", "medium.en", "small", "base", "medium", "large", "tiny.en", "tiny"]
    for i, k in enumerate(order):
        if "ggml-" + k in n:
            return (i, len(n))
    return (len(order), len(n))


def _model_tip(p):
    n = os.path.basename(p or "").lower()
    if not n:
        return ""
    if "tiny" in n:
        return "This is the smallest model. It is fast but makes many mistakes. small.en or medium.en are far more accurate."
    if "turbo" in n:
        return "The best choice: close to the most accurate model, and much faster than the other large ones."
    if "base" in n:
        return "This is a small model and will make mistakes on names and fast speech. small.en or medium.en are much more accurate."
    if "small" in n:
        return "A good balance for live use."
    if "medium" in n or "large" in n:
        return "Very accurate, but needs a fast computer to keep up live. It is great for recordings."
    return ""


# ---- finding the programs ----------------------------------------------------
def _find_worker():
    found = {"whisper": [], "ffmpeg": [], "model": []}
    seen = set()
    roots = []
    env_roots = os.environ.get("SUNDAY_FIND_ROOTS")
    if env_roots:
        roots = [(r, 8) for r in env_roots.split(os.pathsep) if r]
    else:
        roots.append((os.path.expanduser("~"), 7))
        if os.name == "nt":
            for d in "CDEFG":
                if os.path.isdir(d + ":\\"):
                    roots.append((d + ":\\", 5))
    for exe in ("whisper-cli", "whisper-cli.exe", "ffmpeg", "ffmpeg.exe"):
        p = shutil.which(exe)
        if p:
            found["whisper" if exe.startswith("whisper") else "ffmpeg"].append(p)
    skip = {"library"} if sys.platform == "darwin" else set()
    skip |= {"windows", "$recycle.bin", "node_modules", ".git", "appdata", "system volume information", "winsxs", "site-packages", ".cache", "proc", "sys"}
    deadline = time.time() + 35
    for root, depth in roots:
        base_depth = root.rstrip("\\/").count(os.sep)
        for dp, dn, fn in os.walk(root):
            if time.time() > deadline:
                break
            if dp.rstrip("\\/").count(os.sep) - base_depth >= depth:
                dn[:] = []
            dn[:] = [d for d in dn if d.lower() not in skip]
            for f in fn:
                lo = f.lower()
                full = os.path.join(dp, f)
                if full in seen:
                    continue
                if lo in ("whisper-cli.exe", "whisper-cli") or (lo == "main.exe" and "whisper" in dp.lower()):
                    seen.add(full)
                    found["whisper"].append(full)
                elif lo in ("ffmpeg.exe", "ffmpeg"):
                    seen.add(full)
                    found["ffmpeg"].append(full)
                elif lo.startswith("ggml-") and lo.endswith(".bin") and "silero" not in lo:
                    seen.add(full)
                    found["model"].append(full)
    found["whisper"].sort(key=lambda p: (os.path.basename(p).lower().startswith("main"), len(p)))
    found["ffmpeg"].sort(key=len)
    found["model"].sort(key=_model_rank)
    with LOCK:
        SERMON["found"], SERMON["finding"] = {k: v[:8] for k, v in found.items()}, False
        for k, key in (("whisper", "whisper"), ("ffmpeg", "ffmpeg"), ("model", "model")):
            if not (SC[key] and os.path.isfile(SC[key])) and found[k]:
                SC[key] = found[k][0]
        _write(SERM_PATH, SC)
        sbump()


# ---- API ---------------------------------------------------------------------
def api_sermon_get(req):
    a = _shown()
    cfg = {k: v for k, v in SC.items() if k != "apikey"}
    cfg.pop("gkey", None)
    cfg.pop("dgkey", None)
    cfg["has_dgkey"] = bool(SC["dgkey"])
    cfg["has_key"] = bool(SC["apikey"])
    cfg["has_gkey"] = bool(SC["gkey"])
    return {"ok": True, "cfg": cfg, "segs": SERMON["segs"], "a": a, "aerr": SERMON["aerr"], "ai_busy": SERMON["ai_busy"], "note": SERMON["note"],
            "noting": SERMON["noting"], "status": SERMON["status"], "err": SERMON["err"], "mic": SERMON["mic"], "queue": SERMON["queue"], "lag": SERMON.get("lag"),
            "progress": SERMON["progress"], "found": SERMON["found"], "finding": SERMON["finding"], "check": SERMON["check"], "ai_on": ai_ready(),
            "sv": SV[0], "interim": SERMON.get("interim", "")}


def api_sermon_settings(req):
    for k in ("whisper", "model", "ffmpeg", "model_rec"):
        if k in req:
            SC[k] = _clean_path(req[k])
    if "lang" in req:
        SC["lang"] = re.sub(r"[^a-z-]", "", str(req["lang"]).lower())[:8] or "en"
    if "claude" in req:
        SC["claude"] = re.sub(r"[^A-Za-z0-9._:-]", "", str(req["claude"]))[:60] or "claude-sonnet-5-5"
    if "use_ai" in req:
        SC["use_ai"] = bool(req["use_ai"])
    if "careful" in req:
        SC["careful"] = bool(req["careful"])
    if req.get("speed") in ("careful", "balanced", "fast"):
        SC["speed"] = req["speed"]
    if "vocab" in req:
        SC["vocab"] = re.sub(r"\s+", " ", str(req["vocab"] or "")).strip()[:600]
    if req.get("ai") in ("claude", "gemini", "ollama"):
        SC["ai"] = req["ai"]
    if req.get("stt") in ("local", "deepgram"):
        SC["stt"] = req["stt"]
    if "dgkey" in req and req["dgkey"] is not None:
        SC["dgkey"] = re.sub(r"\s", "", str(req["dgkey"]))[:200]
    if "dgstream" in req:
        SC["dgstream"] = bool(req["dgstream"])
    if "dgmodel" in req:
        SC["dgmodel"] = re.sub(r"[^A-Za-z0-9._-]", "", str(req["dgmodel"]))[:30] or "nova-3"
    if "gkey" in req and req["gkey"] is not None:
        SC["gkey"] = str(req["gkey"]).strip()[:300]
    if "gmodel" in req:
        SC["gmodel"] = re.sub(r"[^A-Za-z0-9._:-]", "", str(req["gmodel"]))[:60] or "gemini-flash-latest"
    if "omodel" in req:
        SC["omodel"] = re.sub(r"[^A-Za-z0-9._:/-]", "", str(req["omodel"]))[:60] or "llama3.2:3b"
    if "ourl" in req:
        u = str(req["ourl"]).strip()
        SC["ourl"] = u if re.fullmatch(r"https?://[\w.\-\[\]]+(:\d+)?/?", u) else "http://127.0.0.1:11434"
    if "apikey" in req and req["apikey"] is not None:
        SC["apikey"] = str(req["apikey"]).strip()[:300]
    if "threads" in req:
        with contextlib.suppress(TypeError, ValueError):
            SC["threads"] = int(max(1, min(32, int(req["threads"]))))
    _write(SERM_PATH, SC)
    sbump()
    return {"ok": True}


def api_sermon_find(req):
    if not SERMON["finding"]:
        SERMON["finding"] = True
        threading.Thread(target=_find_worker, daemon=True).start()
    sbump()
    return {"ok": True}


def api_sermon_check(req):
    res = []
    dg = SC.get("stt") == "deepgram"
    if dg:
        try:
            silent = io.BytesIO()
            with wave.open(silent, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(b"\0" * 16000)
            d = silent.getvalue()
            _dg_post(_dg_url(), d, "audio/wav", len(d), 30)
            res.append({"label": "Deepgram", "ok": True, "msg": "Connected. It listens for you instead of the Whisper program."})
        except ValueError as e:
            res.append({"label": "Deepgram", "ok": False, "msg": str(e)})
    for label, key, args in (() if dg else (("Whisper program", "whisper", ["-h"]), ("ffmpeg", "ffmpeg", ["-version"]))):
        p = SC[key]
        if not p:
            res.append({"label": label, "ok": False, "msg": "Not set yet."})
        elif not os.path.isfile(p):
            res.append({"label": label, "ok": False, "msg": "No file at that path."})
        else:
            try:
                r = subprocess.run([p] + args, capture_output=True, timeout=15, creationflags=CNW)
                out = (r.stdout + r.stderr).decode("utf8", "replace")
                bad = key == "whisper" and "deprecated" in out.lower() and "usage" not in out.lower()
                res.append({"label": label, "ok": not bad, "msg": "This is the old 'main' program. Use whisper-cli.exe." if bad else "Works."})
            except (OSError, subprocess.TimeoutExpired) as e:
                res.append({"label": label, "ok": False, "msg": "Could not run it: " + str(e)[:80]})
    m = SC["model"]
    if not dg:
        res.append({"label": "Model file", "ok": bool(m and os.path.isfile(m)), "msg": (("%s, %d MB. " % (os.path.basename(m), os.path.getsize(m) // 1048576)) + _model_tip(m)) if m and os.path.isfile(m) else ("Not set yet." if not m else "No file at that path.")})
    if ai_ready():
        nm = _ai_name()
        try:
            llm_call("Reply with the single word: ok", "Say ok.", 20)
            res.append({"label": nm, "ok": True, "msg": "Connected. It is used for quote flagging and notes." + (" It reads the sermon after you press Stop." if SC.get("ai") == "ollama" else "")})
        except ValueError as e:
            res.append({"label": nm, "ok": False, "msg": str(e)})
    else:
        res.append({"label": "Notes", "ok": True, "msg": "No AI chosen. Quotes are flagged with simple checks only."})
    SERMON["check"] = res
    sbump()
    return {"ok": True}


def api_sermon_mic(req):
    on = bool(req.get("on"))
    stream = False
    if on:
        if SC.get("stt") == "deepgram":
            if not SC.get("dgkey"):
                raise ValueError("Add your Deepgram key in Settings, Sermon tab, first.")
        else:
            for k, n in (("whisper", "the whisper program"), ("model", "the whisper model file")):
                if not (SC[k] and os.path.isfile(SC[k])):
                    raise ValueError(f"Set {n} first (open Settings, Sermon tab, and press Find them for me).")
        SERMON["base"] = SERMON["segs"][-1]["t"] + 10 if SERMON["segs"] else 0
        SERMON["err"] = ""
        stream = SC.get("stt") == "deepgram" and bool(SC.get("dgstream", True))
        if stream:
            DGL.start()
    elif DGL.on:
        threading.Thread(target=DGL.stop, daemon=True).start()
    SERMON["mic"] = on
    sbump()
    if not on:
        threading.Thread(target=lambda: (time.sleep(2), SQ.empty() and ai_maybe(True)), daemon=True).start()
    return {"ok": True, "stream": stream}


def api_sermon_clear(req):
    SERMON["cancel"] = True
    SERMON["mic"] = False
    with contextlib.suppress(queue.Empty):
        while True:
            SQ.get_nowait()
    SERMON.update(segs=[], ai=None, aerr="", note="", noting=False, status="", err="", queue=0, progress=None, hidden=[], aw=0)
    _sess_save()
    sbump()
    return {"ok": True}


def api_sermon_dismiss(req):
    i = str(req.get("id") or "")
    if i and i not in SERMON["hidden"]:
        SERMON["hidden"].append(i)
        _sess_save()
        sbump()
    return {"ok": True}


def api_sermon_send(req):
    text = str(req.get("text") or "").strip()
    ref = str(req.get("ref") or "")
    to = req.get("to")
    x = _quote_add_one({"text": text, "ref": ref})
    if not x:
        raise ValueError("There was no text to send.")
    _write(QUOTES_PATH, QUOTES)
    QV[0] += 1
    if to in ("own", "pp", "both"):
        return api_quote_show({"id": x["id"], "to": to})
    bump()
    return {"ok": True}


def api_sermon_note(req):
    if not SERMON["segs"]:
        raise ValueError("There is nothing transcribed yet.")
    if ai_ready():
        if not SERMON["noting"]:
            SERMON["noting"] = True
            threading.Thread(target=_note_worker, daemon=True).start()
    else:
        SERMON["note"] = _local_note()
        _sess_save()
    sbump()
    return {"ok": True}


def sermon_handle_audio(raw, query):
    if len(raw) < 16000 * 2 * 0.8:
        return {"ok": True}
    try:
        t0 = float(parse_qs(query).get("t0", ["0"])[0])
    except ValueError:
        t0 = 0
    SQ.put(("pcm", raw, SERMON["base"] + max(0, t0)))
    with LOCK:
        SERMON["queue"] = SQ.qsize()
        sbump()
    return {"ok": True}


def sermon_handle_upload(rfile, n, query):
    if SC.get("stt") == "deepgram":
        if not SC.get("dgkey"):
            raise ValueError("Add your Deepgram key in Settings, Sermon tab, first.")
    elif not (SC["ffmpeg"] and os.path.isfile(SC["ffmpeg"])):
        raise ValueError("ffmpeg was not found. Set it in Settings, Sermon tab, first.")
    if SC.get("stt") != "deepgram" and not (SC["whisper"] and os.path.isfile(SC["whisper"]) and SC["model"] and os.path.isfile(SC["model"])):
        raise ValueError("Set the whisper program and model in Settings, Sermon tab, first.")
    os.makedirs(SERM_TMP, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(parse_qs(query).get("name", ["recording"])[0]))[-60:]
    path = os.path.join(SERM_TMP, uuid.uuid4().hex[:6] + "-" + name)
    left = n
    with open(path, "wb") as f:
        while left > 0:
            b = rfile.read(min(1 << 20, left))
            if not b:
                break
            f.write(b)
            left -= len(b)
    SQ.put(("file", path))
    with LOCK:
        SERMON["status"] = "Recording received. Starting..."
        SERMON["queue"] = SQ.qsize()
        sbump()
    return {"ok": True}


# =============================================================================
#  3a-3. CAMERA AND MICROPHONE (the Output screen's browser opens the devices itself)
# =============================================================================
CAMSTAT = {"ok": True, "msg": "", "at": 0}
_DEVID = re.compile(r"[^A-Za-z0-9+/=_.:{}#-]")


def api_cam(req):
    c = LIVE["cam"]
    for k in ("on", "audio", "mirror"):
        if k in req:
            c[k] = bool(req[k])
    if req.get("layout") in ("full", "corner", "audio"):
        c["layout"] = req["layout"]
    if req.get("corner") in ("br", "bl", "tr", "tl"):
        c["corner"] = req["corner"]
    if "size" in req:
        try:
            c["size"] = int(max(15, min(60, float(req["size"]))))
        except (TypeError, ValueError):
            pass
    for k in ("video", "mic"):
        if k in req:
            c[k] = _DEVID.sub("", str(req[k] or ""))[:300]
    bump()
    return {"ok": True, "cam": dict(c)}


def api_cam_report(req):
    ok, msg = bool(req.get("ok")), str(req.get("msg") or "")[:200]
    if (ok, msg) != (CAMSTAT["ok"], CAMSTAT["msg"]):
        CAMSTAT.update(ok=ok, msg=msg, at=time.time())
        bump()
    return {"ok": True}


# =============================================================================
#  3a-2. SONG LYRICS (a song is parts - verse, chorus... - in an order, shown as slides)
# =============================================================================
SONGS_PATH = os.path.join(APP_DIR, "songs.json")
SONGS = _read(SONGS_PATH, {"songs": [], "setlist": []})
if not isinstance(SONGS, dict) or not isinstance(SONGS.get("songs"), list):
    SONGS = {"songs": [], "setlist": []}
SONGS.setdefault("setlist", [])


def _find_song(sid):
    return next((x for x in SONGS["songs"] if x["id"] == sid), None)


def song_slides(sg):
    parts = {p["id"]: p for p in sg["parts"]}
    n = max(1, min(8, int(sg.get("lines") or 4)))
    out = []
    for j, pid in enumerate(sg["order"]):
        p = parts.get(pid)
        if not p:
            continue
        lines = [ln.rstrip() for ln in p["text"].split("\n") if ln.strip()]
        if not lines:
            continue
        k = -(-len(lines) // n)
        per = -(-len(lines) // k)
        for c in range(k):
            chunk = lines[c * per:(c + 1) * per]
            if chunk:
                out.append({"id": f"{j}-{c}", "text": "\n".join(chunk), "label": p["label"],
                            "bg": sg.get("bg", ""), "color": sg.get("color", ""), "size": sg.get("size", 100), "align": sg.get("align", ""),
                            "valign": sg.get("valign", ""), "media": "", "caps": bool(sg.get("caps"))})
    if sg.get("blank", True):
        out.append({"id": "end", "text": "", "label": "Blank", "bg": "#000000", "color": "", "size": 100, "align": "", "valign": "",
                    "media": "", "caps": False})
    return out


def _clean_song(x):
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(x.get("id") or ""))[:12] or "s" + uuid.uuid4().hex[:8]
    parts, seen = [], set()
    for p in (x.get("parts") or [])[:60]:
        pid = re.sub(r"[^A-Za-z0-9_-]", "", str(p.get("id") or ""))[:12] or uuid.uuid4().hex[:8]
        while pid in seen:
            pid = uuid.uuid4().hex[:8]
        seen.add(pid)
        parts.append({"id": pid, "label": (str(p.get("label") or "Part").strip() or "Part")[:30], "text": str(p.get("text") or "")[:3000]})
    order = [o for o in (x.get("order") or []) if o in seen][:200] or [p["id"] for p in parts]
    bg = str(x.get("bg") or "")
    col = str(x.get("color") or "")
    try:
        size = int(max(50, min(200, float(x.get("size") or 100))))
        lines = int(max(1, min(8, float(x.get("lines") or 4))))
    except (TypeError, ValueError):
        size, lines = 100, 4
    return {"id": sid, "title": (str(x.get("title") or "Untitled song").strip() or "Untitled song")[:80], "author": str(x.get("author") or "")[:60],
            "parts": parts, "order": order, "lines": lines, "size": size, "caps": bool(x.get("caps")), "blank": x.get("blank", True) is not False,
            "bg": bg if _HEX.match(bg) or (bg.startswith("media:") and _media_path(bg[6:])[0]) else "",
            "color": col if _HEX.match(col) else "",
            "align": x.get("align") if x.get("align") in ("left", "center", "right") else "",
            "valign": x.get("valign") if x.get("valign") in ("top", "middle", "bottom") else ""}


def _with_slides(sg):
    return dict(sg, slides=song_slides(sg))


def api_song_list(req):
    return {"ok": True, "songs": [_with_slides(x) for x in SONGS["songs"]], "setlist": SONGS["setlist"]}


def api_song_save(req):
    sg = _clean_song(req.get("song") or {})
    old = _find_song(sg["id"])
    if old:
        SONGS["songs"][SONGS["songs"].index(old)] = sg
    else:
        if len(SONGS["songs"]) >= 1500:
            raise ValueError("The song library is full.")
        SONGS["songs"].append(sg)
    _write(SONGS_PATH, SONGS)
    cur = LIVE.get("slide")
    if LIVE["mode"] == "slide" and cur and cur.get("deck") == "song:" + sg["id"]:        # keep the screen in step with edits
        d = _find_deck("song:" + sg["id"])
        if d["slides"]:
            j = next((i for i, v in enumerate(d["slides"]) if v["id"] == cur.get("id")), min(cur.get("idx", 0), len(d["slides"]) - 1))
            LIVE["slide"] = _slide_live(d, j)
        else:
            LIVE.update(mode="blank", slide=None)
    bump()
    return {"ok": True, "id": sg["id"], "song": _with_slides(sg)}


def api_song_delete(req):
    SONGS["songs"] = [x for x in SONGS["songs"] if x["id"] != req.get("id")]
    SONGS["setlist"] = [i for i in SONGS["setlist"] if i != req.get("id")]
    _write(SONGS_PATH, SONGS)
    if LIVE.get("slide") and LIVE["slide"].get("deck") == "song:" + str(req.get("id")):
        LIVE.update(mode="blank", slide=None)
    bump()
    return {"ok": True}


def api_song_setlist(req):
    SONGS["setlist"] = [i for i in (req.get("ids") or []) if _find_song(i)][:80]
    _write(SONGS_PATH, SONGS)
    return {"ok": True, "setlist": SONGS["setlist"]}


# =============================================================================
#  3b. PROPRESENTER 7 (its official network interface, built from the public documentation)
# =============================================================================
PP = {"enabled": False, "host": "127.0.0.1", "port": 50000, "route": "own", "msg": "Scripture",
      "connected": False, "version": "", "error": "", "pres": "", "current": "", "next": "",
      "capture": "", "onair": False, "capture_ok": True}
PP_LOG = []
PP_SEQ = [0]
CLEAR_LAYERS = ["slide", "media", "messages", "props", "announcements"]


def pp_public():
    return {k: PP[k] for k in PP}


def pp_save():
    _write(PP_PATH, {k: PP[k] for k in ("enabled", "host", "port", "route", "msg")})


def pp_log(method, path, status, note=""):
    PP_LOG.insert(0, {"t": time.strftime("%H:%M:%S"), "m": method, "p": path, "s": status, "n": str(note)[:180]})
    del PP_LOG[60:]


class PPError(ValueError):
    """A reply from ProPresenter that was not a success (keeps its status and text)."""
    def __init__(self, msg, status=None, text=""):
        super().__init__(msg)
        self.status, self.text = status, text


def pp_call(method, path, body=None, timeout=3.0, log=True):
    """One request to ProPresenter. Returns the decoded JSON (or None). Raises ValueError with a plain message."""
    if not PP["host"]:
        raise ValueError("Enter ProPresenter's address first (ProPresenter tools, then Connect).")
    url = f"http://{PP['host']}:{PP['port']}{path}"
    data = json.dumps(body).encode("utf8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
        if log:
            pp_log(method, path, status, raw[:120].decode("utf8", "replace"))
        text = raw[:300].decode("utf8", "replace").strip()
        raise PPError(f"ProPresenter answered {status} for {path}"
                      + (". That item was not found." if status == 404 else (f": {text}" if text else ". Check the log tab.")),
                      status, text)
    except (urllib.error.URLError, OSError) as e:
        PP["connected"] = False
        if log:
            pp_log(method, path, "no reply", str(e))
        raise ValueError(f"Could not reach ProPresenter at {PP['host']}:{PP['port']}. "
                         "Is it open, with Network turned on in its preferences?")
    if log:
        pp_log(method, path, status, raw[:120].decode("utf8", "replace") if raw else "ok")
    PP["connected"], PP["error"] = True, ""
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


PP_TOK = {}


def pp_tokens(name):
    """The text-token names of a ProPresenter message (so any message the person made will work)."""
    if name in PP_TOK:
        return PP_TOK[name]
    names = []
    try:
        d = pp_call("GET", f"/v1/message/{quote(name, safe='')}", log=False)
        found = d.get("tokens") if isinstance(d, dict) else None
        if not found and isinstance(d, dict) and isinstance(d.get("message"), dict):
            found = d["message"].get("tokens")
        names = [t["name"] for t in (found or []) if isinstance(t, dict) and t.get("name") and "timer" not in t]
    except ValueError:
        pass
    if names:
        PP_TOK[name] = names
    return names or ["Verse", "Reference"]


def pp_message_body(name, verse, ref):
    toks = pp_tokens(name)
    if len(toks) == 1:                                     # a one-token message: put both in it
        return [{"name": toks[0], "text": {"text": f"{verse}\n{ref}"}}]
    return [{"name": toks[0], "text": {"text": verse}}, {"name": toks[1], "text": {"text": ref}}]


def pp_explain(e):
    msg = str(e)
    if "answered 404" in msg and "/v1/message/" in msg:
        return (f"ProPresenter has no message called '{PP['msg']}'. Open ProPresenter tools, then Connect, "
                "and press 'Create it in ProPresenter' or choose one of your own messages.")
    return msg


def pp_init():
    cfg = _read(PP_PATH, {})
    for k in ("enabled", "host", "port", "route", "msg"):
        if k in cfg:
            PP[k] = cfg[k]


def pp_sync():
    """Mirror what is on the scripture screen to ProPresenter (a message with Verse and Reference tokens)."""
    if not (PP["enabled"] and PP["route"] in ("pp", "both")):
        return
    PP_SEQ[0] += 1
    seq = PP_SEQ[0]
    text, label = " ".join(v["t"] for v in LIVE["text"]), LIVE["label"]
    if LIVE.get("text2"):
        text = f"{LIVE['ver']}: {text}\n{LIVE['ver2']}: " + " ".join(v["t"] for v in LIVE["text2"])
        label = f"{label} ({LIVE['ver']} / {LIVE['ver2']})"
    elif SETTINGS.get("show_version") and LIVE.get("ver") and len(BIBLES) > 1:
        label = f"{label} ({LIVE['ver']})"
    args = (seq, LIVE["mode"], label, text)
    threading.Thread(target=_pp_sync_worker, args=args, daemon=True).start()


def _pp_sync_worker(seq, mode, label, text):
    time.sleep(0.12)
    if seq != PP_SEQ[0]:
        return                                                   # a newer change replaced this one
    old = PP["error"]
    try:
        name = quote(PP["msg"], safe="")
        if mode == "scripture":
            pp_call("POST", f"/v1/message/{name}/trigger", pp_message_body(PP["msg"], text, label))
        else:
            pp_call("GET", f"/v1/message/{name}/clear")
        PP["error"] = ""
    except ValueError as e:
        PP["error"] = pp_explain(e)
    if PP["error"] != old:
        bump()


def pp_poll():
    """Every 2 seconds, ask ProPresenter what is on its screen (so the control panel can show it)."""
    while True:
        time.sleep(2)
        if not PP["enabled"]:
            continue
        before = (PP["connected"], PP["pres"], PP["current"], PP["next"], PP["version"], PP["capture"], PP["onair"])
        try:
            if not PP["version"]:
                v = pp_call("GET", "/version", timeout=2, log=False) or {}
                PP["version"] = v.get("host_description") or v.get("name") or "connected"
            sl = pp_call("GET", "/v1/status/slide", timeout=2, log=False) or {}
            PP["current"] = str((sl.get("current") or {}).get("text") or "").strip()[:400]
            PP["next"] = str((sl.get("next") or {}).get("text") or "").strip()[:400]
            cur = pp_call("GET", "/v1/presentation/current", timeout=2, log=False) or {}
            pres = cur.get("presentation") if isinstance(cur, dict) else None
            PP["pres"] = str(((pres or {}).get("id") or {}).get("name") or "")
            if PP["capture_ok"]:
                try:
                    cs = pp_call("GET", "/v1/capture/status", timeout=2, log=False)
                    txt = json.dumps(cs)[:200] if cs is not None else ""
                    PP["capture"] = txt
                    PP["onair"] = bool(re.search(r'"(?:status|state)"\s*:\s*"(?:active|recording|streaming|started|running|live)"', txt.lower()))
                except PPError as e:
                    if e.status == 404:
                        PP["capture_ok"] = False
                    PP["capture"], PP["onair"] = "", False
        except ValueError as e:
            PP["connected"] = False
            PP["error"] = PP["error"] or str(e)
        if before != (PP["connected"], PP["pres"], PP["current"], PP["next"], PP["version"], PP["capture"], PP["onair"]):
            bump()


def _guess_default(name):
    n = name.lower()
    if n.startswith(("visible", "show", "enable", "allow", "can_", "is_", "has_")):
        return True
    if any(w in n for w in ("timeout", "duration", "count", "index", "delay", "seconds")):
        return 0
    return ""


def walk_py(o, out=None):
    """Every item with a name and an id inside ProPresenter's replies (the same idea as the page's walk())."""
    out = [] if out is None else out
    if isinstance(o, list):
        for x in o:
            walk_py(x, out)
    elif isinstance(o, dict):
        i = o.get("id")
        if isinstance(i, dict) and (i.get("uuid") or i.get("name")):
            out.append({"uuid": i.get("uuid") or i.get("name"), "name": i.get("name") or "(unnamed)", "raw": o})
        elif isinstance(o.get("uuid"), str) and o.get("name"):
            out.append({"uuid": o["uuid"], "name": o["name"], "raw": o})
        for k, v in o.items():
            if k != "id":
                walk_py(v, out)
    return out


def selftest():
    """Read-only checks of the app and of ProPresenter. Nothing on the screens changes."""
    res, cache, state = [], {}, {}

    def add(group, name, status, detail="", hint=""):
        res.append({"group": group, "name": name, "status": status, "detail": detail, "hint": hint})

    def get(path):
        if path not in cache:
            cache[path] = pp_call("GET", path, timeout=4)
        return cache[path]

    def attempt(group, name, fn):
        try:
            fn()
        except PPError as e:
            add(group, name, "fail", f"ProPresenter answered {e.status} for this request.",
                "This ProPresenter version may not offer it, or the item does not exist." if e.status == 404 else (e.text or ""))
        except ValueError as e:
            add(group, name, "fail", str(e))
        except Exception as e:                                           # noqa: BLE001
            add(group, name, "fail", "Unexpected problem: " + str(e))

    # ---- this computer
    G = "This computer"
    vers = ", ".join(f"{b.abbr} ({b.count:,} verses)" for b in BIBLES.values())
    add(G, "Bible", "ok" if BIBLE.loaded else "fail", vers or "No Bible is loaded.",
        "" if BIBLE.loaded else "Load a Bible file in Settings, then Bible versions.")
    nout = sum(1 for t in OUT_SEEN.values() if time.time() - t < 12)
    add(G, "Output screen window", "ok" if nout else "warn", "Connected." if nout else "The output window is not open.",
        "" if nout else "Press 'Output screen' at the top and drag that window to the projector (only needed for our own screen).")
    n_act = sum(len(i.get("actions") or []) for i in RUNSHEET["items"])
    add(G, "Service order", "ok" if RUNSHEET["items"] else "info",
        f"{len(RUNSHEET['items'])} items, {n_act} actions." if RUNSHEET["items"] else "No order of service has been set up yet.")

    # ---- ProPresenter
    G = "ProPresenter"
    if not PP["enabled"]:
        add(G, "Connection", "fail", "ProPresenter is not turned on in this app.", "Open the Connect tab, enter the address and port, and tick 'Use ProPresenter'.")
        return res
    t0 = time.time()
    try:
        v = get("/version") or {}
        add(G, "Connection", "ok", f"{v.get('host_description') or v.get('name') or 'ProPresenter'} \u00b7 API {v.get('api_version', '?')} \u00b7 "
            f"{int((time.time() - t0) * 1000)} ms", "")
    except ValueError as e:
        add(G, "Connection", "fail", str(e), "In ProPresenter open Preferences, then Network, and turn Network on. Check the address and port.")
        return res

    def c_status():
        sl, cur = get("/v1/status/slide") or {}, get("/v1/presentation/current") or {}
        txt = str((sl.get("current") or {}).get("text") or "").strip()
        name = str((((cur.get("presentation") or {}) if isinstance(cur, dict) else {}).get("id") or {}).get("name") or "")
        add(G, "What is on screen now", "ok", (f"Presentation '{name}'. " if name else "") + (f"Slide: {txt[:60]}" if txt else "Nothing is on screen (that is fine)."))
    attempt(G, "What is on screen now", c_status)

    def c_songs():
        libs = [x for x in walk_py(get("/v1/libraries")) if x["uuid"]] or [{"uuid": "Default", "name": "Default"}]
        songs = []
        for lib in libs:
            songs += [x for x in walk_py(get(f"/v1/library/{quote(lib['uuid'], safe='')}")) if x["uuid"] != lib["uuid"]]
        state["songs"] = {x["uuid"] for x in songs}
        state["first_song"] = songs[0] if songs else None
        add(G, "Songs and libraries", "ok" if songs else "warn", f"{len(libs)} libraries, {len(songs)} songs found.",
            "" if songs else "No songs were found. Check that your songs are in a ProPresenter library.")
    attempt(G, "Songs and libraries", c_songs)

    def c_slides():
        song = state.get("first_song")
        if not song:
            add(G, "Slides of a song", "info", "No song to look at.")
            return
        d = get(f"/v1/presentation/{quote(song['uuid'], safe='')}") or {}
        p = d.get("presentation") if isinstance(d, dict) and isinstance(d.get("presentation"), dict) else d
        groups = (p or {}).get("groups") or []
        slides = [sl for g in groups for sl in (g.get("slides") or [])]
        texts = [sl for sl in slides if str(sl.get("text") or "").strip()]
        if not slides:
            add(G, "Slides of a song", "warn", f"'{song['name']}': ProPresenter did not list any slides.", "Jumping to a slide may not be possible for this song.")
        elif not texts:
            add(G, "Slides of a song", "warn", f"'{song['name']}': {len(slides)} slides, but no lyrics text came back.", "The lyric preview would be blank. Triggering slides still works.")
        else:
            add(G, "Slides of a song", "ok", f"'{song['name']}': {len(slides)} slides in {len(groups)} sections, lyrics included.")
    attempt(G, "Slides of a song", c_slides)

    def c_playlists():
        pl = get("/v1/playlists")
        items = [x for x in walk_py(pl)]
        add(G, "Playlists", "ok" if items else "info", f"{len(items)} found." if items else "None set up (that is fine).")
    attempt(G, "Playlists", c_playlists)

    for name, path, key in (("Timers", "/v1/timers", "timers"), ("Macros", "/v1/macros", "macros"), ("Looks", "/v1/looks", "looks")):
        def c_list(name=name, path=path, key=key):
            items = walk_py(get(path))
            state[key] = {x["uuid"] for x in items}
            add(G, name, "ok" if items else "info", f"{len(items)} found: " + ", ".join(x["name"] for x in items[:4]) + ("..." if len(items) > 4 else "") if items else "None set up (that is fine).")
        attempt(G, name, c_list)

    def c_media():
        pls = walk_py(get("/v1/media/playlists"))
        keys = set()
        for pl in pls:
            keys |= {f"{pl['uuid']}|{x['uuid']}" for x in walk_py(get(f"/v1/media/playlist/{quote(pl['uuid'], safe='')}")) if x["uuid"] != pl["uuid"]}
        state["media"] = keys
        add(G, "Media playlists", "ok" if pls else "info", f"{len(pls)} playlists, {len(keys)} items." if pls else "None set up (that is fine).")
    attempt(G, "Media playlists", c_media)

    def c_message():
        msgs = walk_py(get("/v1/messages"))
        mine = next((m for m in msgs if m["name"].lower() == PP["msg"].lower()), None)
        if not mine:
            add(G, f"Scripture message '{PP['msg']}'", "fail", "ProPresenter has no message with that name." + (f" It does have: {', '.join(m['name'] for m in msgs[:5])}." if msgs else ""),
                "Open the Connect tab and press 'Create it in ProPresenter', or choose one of your own messages.")
            return
        toks = [t.get("name") for t in (mine["raw"].get("tokens") or []) if isinstance(t, dict) and t.get("name")]
        if len(toks) >= 2:
            add(G, f"Scripture message '{PP['msg']}'", "ok", f"Found. The verse goes in '{toks[0]}' and the reference in '{toks[1]}'.")
        elif len(toks) == 1:
            add(G, f"Scripture message '{PP['msg']}'", "warn", f"Found, but it has one token ('{toks[0]}'): verse and reference will share it.", "Add a second text token for the reference if you want them separate.")
        else:
            add(G, f"Scripture message '{PP['msg']}'", "warn", "Found, but I could not see its text tokens.", "Press 'Send a test verse' in the Connect tab to see whether it works.")
    attempt(G, f"Scripture message '{PP['msg']}'", c_message)

    def c_stage():
        scr, lay = walk_py(get("/v1/stage/screens")), walk_py(get("/v1/stage/layouts"))
        state["screens"], state["layouts"] = {x["uuid"] for x in scr}, {x["uuid"] for x in lay}
        add(G, "Stage screens and layouts", "ok" if scr else "info", f"{len(scr)} stage screens, {len(lay)} layouts." if scr else "No stage screens are set up in ProPresenter.")
    attempt(G, "Stage screens and layouts", c_stage)

    def c_capture():
        try:
            cs = get("/v1/capture/status")
        except PPError as e:
            if e.status == 404:
                add(G, "Live stream / recording status", "info", "This ProPresenter does not report capture status. The ON AIR light will not appear.")
                return
            raise
        txt = json.dumps(cs)[:160]
        known = re.search(r'"(?:status|state)"\s*:\s*"[A-Za-z_]+"', txt)
        if known:
            on = bool(re.search(r'"(?:status|state)"\s*:\s*"(?:active|recording|streaming|started|running|live)"', txt.lower()))
            add(G, "Live stream / recording status", "ok", f"ProPresenter says: {txt}  \u2192 read as {'ON AIR' if on else 'not on air'}.")
        else:
            add(G, "Live stream / recording status", "warn", f"ProPresenter says: {txt}", "I could not recognise this reply, so the ON AIR light may not work. Please send me this line.")
    attempt(G, "Live stream / recording status", c_capture)

    def c_audience():
        a = get("/v1/status/audience_screens")
        add(G, "Audience screens", "ok", "Audience screens are " + ("ON." if a in (True, "true") else "OFF." if a in (False, "false") else f"reported as {a!r}."))
    attempt(G, "Audience screens", c_audience)

    # ---- your service order: does everything an action refers to still exist?
    G = "Your service order"
    for it in RUNSHEET["items"]:
        acts = it.get("actions") or []
        if not acts:
            continue
        problems, notes = [], []
        for a in acts:
            t, d = a.get("type"), describe_action(a)
            if t == "scripture":
                try:
                    for b, r, lab, vid in parse_versioned(a.get("q", "")):
                        get_bible(vid or ACTIVE["id"]).verses(b, r)
                except ValueError as e:
                    problems.append(f"{d}: {e}")
            elif t in ("pp_present", "pp_look", "pp_macro", "pp_timer"):
                key = {"pp_present": "songs", "pp_look": "looks", "pp_macro": "macros", "pp_timer": "timers"}[t]
                if key in state and a.get("id") not in state[key]:
                    problems.append(f"{d}: not found in ProPresenter any more")
            elif t == "pp_media":
                if "media" in state and f"{a.get('playlist')}|{a.get('item')}" not in state["media"]:
                    problems.append(f"{d}: not found in ProPresenter any more")
            elif t == "pp_stage_layout":
                if "screens" in state and (a.get("screen") not in state["screens"] or a.get("layout") not in state["layouts"]):
                    problems.append(f"{d}: screen or layout not found")
            elif t == "pp_capture":
                notes.append(f"{d} will start or stop your live stream / recording on its own")
        ready = f"{len(acts)} action{'s' if len(acts) > 1 else ''} ready."
        if problems:
            add(G, it["title"], "fail", "; ".join(problems), "Open 'Edit order of service' and fix or remove the action marked above.")
        elif notes:
            add(G, it["title"], "warn", ready + " Note: " + "; ".join(notes) + ".", "Make sure that is what you want.")
        else:
            add(G, it["title"], "ok", ready)
    return res


def api_pp(req):
    a, role = req.get("a"), req.get("_role")
    if role == "remote" and a not in ("next", "prev", "clear", "clear_all", "stage_msg", "stage_hide"):
        raise ValueError("The phone remote cannot do that.")
    q = lambda v: quote(str(v), safe="")
    if a == "config":
        for k in ("enabled", "host", "port", "route", "msg"):
            if k in req:
                PP[k] = int(req[k]) if k == "port" else req[k]
        PP["host"] = str(PP["host"]).strip().replace("http://", "").strip("/")
        PP["version"], PP["error"] = "", ""
        PP_TOK.clear()
        pp_save()
        if PP["enabled"]:
            try:
                v = pp_call("GET", "/version") or {}
                PP["version"] = v.get("host_description") or v.get("name") or "connected"
            except ValueError as e:
                PP["error"] = str(e)
        bump()
        return {"ok": True}
    if a == "test":
        v = pp_call("GET", "/version") or {}
        PP["version"] = v.get("host_description") or v.get("name") or "connected"
        bump()
        return {"ok": True, "data": v}
    if a == "messages":
        return {"ok": True, "data": pp_call("GET", "/v1/messages")}
    if a == "test_send":
        PP_TOK.pop(PP["msg"], None)
        try:
            pp_call("POST", f"/v1/message/{q(PP['msg'])}/trigger",
                    pp_message_body(PP["msg"], "This is a test verse from Sunday Control.", "Test 1:1"))
        except ValueError as e:
            raise ValueError(pp_explain(e))
        return {"ok": True, "tokens": pp_tokens(PP["msg"])}
    if a == "test_clear":
        pp_call("GET", f"/v1/message/{q(PP['msg'])}/clear")
        return {"ok": True}
    if a == "setup":
        body = {"id": {"name": PP["msg"], "uuid": "", "index": 0}, "message": "{Verse}\n{Reference}",
                "tokens": [{"name": "Verse", "text": {"text": "Verse"}}, {"name": "Reference", "text": {"text": "Reference"}}],
                "theme": {"name": "", "uuid": "", "index": 0}, "visible_on_network": True}
        for _ in range(8):                               # ProPresenter names any field it still needs; add it and retry
            try:
                return {"ok": True, "data": pp_call("POST", "/v1/messages", body)}
            except PPError as e:
                m = re.search(r"missing field `(\w+)`", e.text or "")
                if e.status != 400 or not m or m.group(1) in body:
                    raise
                body[m.group(1)] = _guess_default(m.group(1))
        raise ValueError("ProPresenter kept asking for more details about the message. Please make it in ProPresenter instead.")
    simple = {"next": ("GET", "/v1/trigger/next"), "prev": ("GET", "/v1/trigger/previous"),
              "playlists": ("GET", "/v1/playlists"), "libraries": ("GET", "/v1/libraries"),
              "timers": ("GET", "/v1/timers"), "macros": ("GET", "/v1/macros"), "looks": ("GET", "/v1/looks"),
              "media_playlists": ("GET", "/v1/media/playlists"), "current": ("GET", "/v1/presentation/current")}
    if a in simple:
        d = pp_call(*simple[a])
        return {"ok": True, "data": d}
    if a == "clear":
        pp_call("GET", f"/v1/clear/layer/{q(req.get('layer', 'slide'))}")
        return {"ok": True}
    if a == "clear_all":
        for layer in CLEAR_LAYERS:
            pp_call("GET", f"/v1/clear/layer/{layer}")
        return {"ok": True}
    paths = {"playlist": "/v1/playlist/{id}", "library": "/v1/library/{id}", "presentation": "/v1/presentation/{id}",
             "media_playlist": "/v1/media/playlist/{id}"}
    if a in paths:
        return {"ok": True, "data": pp_call("GET", paths[a].format(id=q(req["id"])))}
    if a == "present":
        pp_call("GET", f"/v1/presentation/{q(req['id'])}/trigger")
        return {"ok": True}
    if a == "cue":
        pp_call("GET", f"/v1/presentation/{q(req['id'])}/trigger/{int(req['index'])}")
        return {"ok": True}
    if a == "timer":
        if req.get("op") not in ("start", "stop", "reset"):
            raise ValueError("Unknown timer action.")
        pp_call("GET", f"/v1/timer/{q(req['id'])}/{req['op']}")
        return {"ok": True}
    if a == "macro":
        pp_call("GET", f"/v1/macro/{q(req['id'])}/trigger")
        return {"ok": True}
    if a == "look":
        pp_call("GET", f"/v1/look/{q(req['id'])}/trigger")
        return {"ok": True}
    if a == "media":
        pp_call("GET", f"/v1/trigger/media/{q(req['playlist'])}/{q(req['item'])}")
        return {"ok": True}
    if a == "stage_screens":
        return {"ok": True, "data": pp_call("GET", "/v1/stage/screens")}
    if a == "stage_layouts":
        return {"ok": True, "data": pp_call("GET", "/v1/stage/layouts")}
    if a == "stage_layout_get":
        return {"ok": True, "data": pp_call("GET", f"/v1/stage/screen/{q(req['id'])}/layout")}
    if a == "stage_layout_set":
        pp_call("GET", f"/v1/stage/screen/{q(req['id'])}/layout/{q(req['layout'])}")
        return {"ok": True}
    if a == "stage_msg":
        text = str(req.get("text", "")).strip()
        if not text:
            raise ValueError("Type a message first.")
        pp_call("PUT", "/v1/stage/message", text)
        return {"ok": True}
    if a == "stage_hide":
        pp_call("DELETE", "/v1/stage/message")
        return {"ok": True}
    if a == "capture":
        if req.get("op") not in ("start", "stop"):
            raise ValueError("Unknown capture action.")
        pp_call("GET", f"/v1/capture/{req['op']}")
        return {"ok": True}
    if a == "capture_status":
        return {"ok": True, "data": pp_call("GET", "/v1/capture/status")}
    if a == "audience_get":
        return {"ok": True, "data": pp_call("GET", "/v1/status/audience_screens")}
    if a == "audience_set":
        pp_call("PUT", "/v1/status/audience_screens", bool(req.get("on")))
        return {"ok": True}
    if a == "selftest":
        return {"ok": True, "results": selftest()}
    if a == "log":
        return {"ok": True, "log": PP_LOG}
    raise ValueError("Unknown ProPresenter action.")


# =============================================================================
#  4. THE WEB SERVER
# =============================================================================
# =============================================================================
#  SAFE SUNDAYS: pre-service check, backups, restore after a restart
# =============================================================================
BACKUP_DIR = os.path.join(APP_DIR, "backups")
SESSION_LAST = os.path.join(APP_DIR, "session_last.json")
RESTORE = {"pending": False, "saved": 0, "state": {}}              # what was on the screen when the app last closed
_BK_NAMES = {os.path.basename(x) for x in (SETTINGS_PATH, RUNSHEET_PATH, QUEUE_PATH, PP_PATH, DECKS_PATH, QUOTES_PATH, SONGS_PATH, SERM_PATH)}
_SECRET = re.compile(r"key|pass|token|secret", re.I)


def _strip_secrets(d):
    return {k: v for k, v in d.items() if not _SECRET.search(k)}


def backup_bundle(keys=False):
    files = {}
    for path in (SETTINGS_PATH, RUNSHEET_PATH, QUEUE_PATH, PP_PATH, DECKS_PATH, QUOTES_PATH, SONGS_PATH, SERM_PATH):
        d = _read(path, None)
        if d is None:
            continue
        if not keys and os.path.basename(path) in ("sermon.json", "propresenter.json") and isinstance(d, dict):
            d = _strip_secrets(d)
        files[os.path.basename(path)] = d
    return {"app": "Sunday Control backup", "version": APP_VERSION, "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "keys": bool(keys), "files": files}


def auto_backup():
    """One automatic backup a day (without keys), the last seven kept."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    names = sorted(f for f in os.listdir(BACKUP_DIR) if re.fullmatch(r"auto-\d{8}\.json", f))
    today = "auto-" + time.strftime("%Y%m%d") + ".json"
    tp = os.path.join(BACKUP_DIR, today)
    if today not in names or time.time() - os.path.getmtime(tp) > 3600:      # today's copy is refreshed about once an hour while the app runs
        _write(tp, backup_bundle(False))
        if today not in names:
            names.append(today)
    for f in names[:-7]:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(BACKUP_DIR, f))


def _restore_bundle(b):
    if not isinstance(b, dict) or b.get("app") != "Sunday Control backup" or not isinstance(b.get("files"), dict):
        raise ValueError("That is not a Sunday Control backup file.")
    safe = os.path.join(BACKUP_DIR, "before-restore-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(safe, exist_ok=True)
    n = 0
    for name, data in b["files"].items():
        if name not in _BK_NAMES or not isinstance(data, (dict, list)):
            continue
        path = os.path.join(APP_DIR, name)
        if os.path.exists(path):
            shutil.copy2(path, os.path.join(safe, name))
        if name in ("sermon.json", "propresenter.json") and isinstance(data, dict):
            cur = _read(path, {})
            if isinstance(cur, dict):
                for k, v in cur.items():
                    if _SECRET.search(k) and not data.get(k):
                        data[k] = v                                        # keep this computer's keys unless the backup brings its own
        _write(path, data)
        n += 1
    if not n:
        raise ValueError("That backup has nothing in it that this version can restore.")
    return n


def api_backup_export(req):
    with LOCK:
        SETTINGS["last_backup"] = time.time()
        _write(SETTINGS_PATH, SETTINGS)
    return {"ok": True, "bundle": backup_bundle(bool(req.get("keys"))), "name": "SundayControl-backup-" + time.strftime("%Y-%m-%d") + ".json"}


def api_backup_import(req):
    return {"ok": True, "n": _restore_bundle(req.get("bundle")), "restart": True}


def api_backup_list(req):
    out = []
    if os.path.isdir(BACKUP_DIR):
        for f in sorted(os.listdir(BACKUP_DIR), reverse=True):
            if re.fullmatch(r"auto-\d{8}\.json", f):
                out.append({"name": f, "when": time.strftime("%A %d %B %Y", time.strptime(f[5:13], "%Y%m%d"))})
    return {"ok": True, "items": out}


def api_backup_restore(req):
    name = str(req.get("name") or "")
    if not re.fullmatch(r"auto-\d{8}\.json", name) or not os.path.isfile(os.path.join(BACKUP_DIR, name)):
        raise ValueError("That backup is not there any more.")
    return {"ok": True, "n": _restore_bundle(_read(os.path.join(BACKUP_DIR, name), None)), "restart": True}


# ---- the pre-service check ----
def _net_ok(host, port=443, t=2.5):
    try:
        with socket.create_connection((host, port), timeout=t):
            return True
    except OSError:
        return False


def preflight():
    items = []

    def add(i, label, st, msg, fix=""):
        items.append({"id": i, "label": label, "st": st, "msg": msg, "fix": fix})

    net = {}
    jobs = {"net": lambda: _net_ok("1.1.1.1") or _net_ok("8.8.8.8")}
    if SC.get("stt") == "deepgram" and SC.get("dgkey"):
        def dg():
            silent = io.BytesIO()
            with wave.open(silent, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(b"\0" * 16000)
            d = silent.getvalue()
            _dg_post(_dg_url(), d, "audio/wav", len(d), 8)
            return True
        jobs["dg"] = dg
    if SC.get("use_ai") and SC.get("ai") == "ollama":
        def ol():
            with urllib.request.urlopen((SC.get("ourl") or "http://127.0.0.1:11434").rstrip("/") + "/api/tags", timeout=3) as r:
                return r.status == 200
            return False
        jobs["ol"] = ol

    def run(k, fn):
        try:
            net[k] = fn()
        except ValueError as e:
            net[k] = str(e)
        except Exception:                                                 # noqa: BLE001
            net[k] = False
    ths = [threading.Thread(target=run, args=(k, f), daemon=True) for k, f in jobs.items()]
    for t in ths:
        t.start()
    for t in ths:
        t.join(10)

    nout = sum(1 for t in OUT_SEEN.values() if time.time() - t < 12)
    add("out", "Output screen", "ok" if nout else "warn", "Connected." if nout else "The Output window is not open. Ignore this if you only use ProPresenter's own screens.", "" if nout else "out")
    add("bible", "Bible", "ok" if BIBLE.loaded else "bad", ", ".join(f"{b.abbr} ({b.count:,} verses)" for b in BIBLES.values()) or "No Bible is loaded.", "" if BIBLE.loaded else "bible")
    if PP["enabled"]:
        add("pp", "ProPresenter", "ok" if PP["connected"] else "bad", "Connected." if PP["connected"] else "Not reachable. Is ProPresenter open with Network turned on?", "" if PP["connected"] else "pp")
    else:
        add("pp", "ProPresenter", "info", "Not used by this app.")
    with LOCK:
        live_bits = ([f"scripture {LIVE.get('plabel') or LIVE.get('label')}"] if LIVE.get("mode") not in ("blank", "") and LIVE.get("mode") else []) + (["scrolling text"] if TK.get("on") else []) + (["a name bar"] if LT.get("on") else [])
    add("live", "On the screen now", "warn" if live_bits else "ok", ("Showing " + ", ".join(live_bits) + ". Clear it before the service starts.") if live_bits else "Nothing is showing. Good.")
    if SC.get("stt") == "deepgram":
        if not SC.get("dgkey"):
            add("stt", "Speech to words", "bad", "Deepgram is chosen but no key is saved.", "sm")
        elif net.get("dg") is True:
            add("stt", "Speech to words", "ok", "Deepgram is connected.")
        else:
            add("stt", "Speech to words", "bad", net.get("dg") if isinstance(net.get("dg"), str) else "Could not reach Deepgram. Check the internet.", "sm")
    else:
        w_ok, m_ok = bool(SC["whisper"] and os.path.isfile(SC["whisper"])), bool(SC["model"] and os.path.isfile(SC["model"]))
        if w_ok and m_ok:
            add("stt", "Speech to words", "ok", "Whisper is set up: " + os.path.basename(SC["model"]) + ".")
        else:
            add("stt", "Speech to words", "warn", "Whisper is not set up, so listening to the preacher will not work.", "sm")
    cloud = SC.get("stt") == "deepgram" or (SC.get("use_ai") and SC.get("ai") in ("claude", "gemini"))
    if net.get("net"):
        add("net", "Internet", "ok", "Online.")
    else:
        add("net", "Internet", "bad" if cloud else "info", "No internet connection." + (" The online services you chose will not work." if cloud else " Nothing you use needs it."))
    if SC.get("use_ai"):
        if SC.get("ai") == "ollama":
            add("ai", "AI notes", "ok" if net.get("ol") is True else "warn", "Ollama is running." if net.get("ol") is True else "Ollama is not running. Open the Ollama app.", "" if net.get("ol") is True else "sm")
        else:
            add("ai", "AI notes", "ok" if ai_ready() else "warn", ("Written by " + _ai_name() + ".") if ai_ready() else "No key saved for " + _ai_name() + ", so quotes use simple checks only.", "" if ai_ready() else "sm")
    else:
        add("ai", "AI notes", "info", "Off. Quotes are flagged with simple checks.")
    add("order", "Order of service", "ok" if RUNSHEET["items"] else "info", f"{len(RUNSHEET['items'])} items." if RUNSHEET["items"] else "No order of service is set up (optional).")
    add("queue", "Scripture queue", "info", f"{len(QUEUE)} waiting." if QUEUE else "Empty.")
    add("ff", "Video", "ok" if ffmpeg_path() else "warn", "ffmpeg found." if ffmpeg_path() else "ffmpeg was not found, so some videos may not play.")
    with contextlib.suppress(OSError):
        free = shutil.disk_usage(APP_DIR).free
        add("disk", "Disk space", "ok" if free > 1 << 30 else "warn", f"{free / (1 << 30):.1f} GB free." + ("" if free > 1 << 30 else " Recordings need room."))
    auto = sorted(f for f in os.listdir(BACKUP_DIR)) if os.path.isdir(BACKUP_DIR) else []
    recent = [f for f in auto if re.fullmatch(r"auto-\d{8}\.json", f)]
    last = recent[-1][5:13] if recent else ""
    fresh = bool(last) and time.time() - time.mktime(time.strptime(last, "%Y%m%d")) < 3 * 86400
    exp = SETTINGS.get("last_backup") or 0
    add("bk", "Backup", "ok" if fresh else "warn", ("An automatic backup is made every day." if fresh else "No recent automatic backup.") + (" You last saved a copy yourself on " + time.strftime("%d %B", time.localtime(exp)) + "." if exp else " Save a copy to a USB stick in Settings, Backup."), "" if fresh and exp else "bk")
    up = update_public()
    if up["avail"] and not up["skipped"]:
        add("upd", "Updates", "info", f"Version {up['ver']} is available.")
    return items


def api_preflight(req):
    items = preflight()
    return {"ok": True, "items": items, "bad": sum(1 for x in items if x["st"] == "bad"), "warn": sum(1 for x in items if x["st"] == "warn")}


# ---- restore after a restart ----
def session_state():
    s = {}
    if LIVE.get("mode") == "scripture" and LIVE.get("plabel"):
        s["scripture"] = {"label": LIVE["plabel"], "abbr": BIBLES[LIVE["vid"]].abbr if LIVE.get("vid") in BIBLES else ""}
    if TK.get("on") and TK.get("text"):
        s["tk"] = TK["text"]
    if LT.get("on") and (LT.get("l1") or LT.get("l2")):
        s["lt"] = [LT.get("l1", ""), LT.get("l2", "")]
    return s


def session_saver():
    last, tick = None, 0
    while True:
        time.sleep(3)
        tick += 1
        if tick % 600 == 0:
            with contextlib.suppress(Exception):
                auto_backup()
        try:
            with LOCK:
                st = session_state()
            if RESTORE["pending"] and not st:
                continue                                               # do not wipe the saved screen before the person has chosen
            if st != last:
                _write(SESSION_LAST, {"saved": time.time(), "state": st})
                last = st
        except Exception:                                              # noqa: BLE001
            pass


def load_restore():
    d = _read(SESSION_LAST, {})
    st = d.get("state") if isinstance(d, dict) else None
    if isinstance(st, dict) and st and time.time() - float(d.get("saved") or 0) < 12 * 3600:
        RESTORE.update(pending=True, saved=float(d["saved"]), state=st)


def restore_public():
    if not RESTORE["pending"]:
        return None
    st = RESTORE["state"]
    lines = []
    if st.get("scripture"):
        lines.append("scripture " + st["scripture"]["label"] + (" (" + st["scripture"]["abbr"] + ")" if st["scripture"].get("abbr") else ""))
    if st.get("lt"):
        lines.append("name bar " + (st["lt"][0] or st["lt"][1]))
    if st.get("tk"):
        lines.append("scrolling text")
    return {"saved": RESTORE["saved"], "lines": lines}


def api_restore_do(req):
    st, errs = RESTORE["state"], []
    RESTORE["pending"] = False
    if st.get("scripture"):
        try:
            api_show({"q": st["scripture"]["label"] + (" " + st["scripture"]["abbr"] if st["scripture"].get("abbr") else "")})
        except ValueError as e:
            errs.append(str(e))
    if st.get("lt"):
        with contextlib.suppress(ValueError):
            api_lt_show({"l1": st["lt"][0], "l2": st["lt"][1]})
    if st.get("tk"):
        with contextlib.suppress(ValueError):
            api_tk_show({"text": st["tk"]})
    bump()
    if errs:
        raise ValueError("Could not bring back everything: " + errs[0])
    return {"ok": True}


def api_restore_dismiss(req):
    RESTORE["pending"] = False
    bump()
    return {"ok": True}


MASTER_POST = {"/api/lookup": api_lookup, "/api/show": api_show, "/api/queue/add": api_queue_add,
               "/api/queue/edit": api_queue_edit, "/api/step": api_step, "/api/display": api_display, "/api/clear": api_clear,
               "/api/scale": api_scale, "/api/settings": api_settings, "/api/goto": api_goto, "/api/pp": api_pp, "/api/search": api_search,
               "/api/board": api_board, "/api/bgvideo": api_bgvideo, "/api/update": api_update, "/api/layout": api_layout, "/api/screens/set": api_screens_set, "/api/screens/close": api_screens_close, "/api/translate": api_translate, "/api/screens/identify": api_screens_identify, "/api/lt/save": api_lt_save, "/api/lt/delete": api_lt_delete, "/api/lt/show": api_lt_show, "/api/lt/hide": api_lt_hide, "/api/stagemsg": api_stagemsg, "/api/hl": api_hl, "/api/prevscr": api_prevscr, "/api/lt/style": api_lt_style, "/api/heard/act": api_heard_act, "/api/heard/set": api_heard_set, "/api/heard/try": api_heard_try, "/api/heard/clear": api_heard_clear, "/api/tk/save": api_tk_save, "/api/tk/delete": api_tk_delete, "/api/tk/show": api_tk_show, "/api/tk/hide": api_tk_hide, "/api/tk/style": api_tk_style, "/api/media/convert": api_media_convert, "/api/sermon/get": api_sermon_get, "/api/sermon/settings": api_sermon_settings, "/api/sermon/find": api_sermon_find, "/api/sermon/check": api_sermon_check, "/api/sermon/mic": api_sermon_mic, "/api/sermon/clear": api_sermon_clear, "/api/sermon/dismiss": api_sermon_dismiss, "/api/sermon/send": api_sermon_send, "/api/sermon/note": api_sermon_note, "/api/quote/add": api_quote_add, "/api/quote/list": api_quote_list, "/api/quote/edit": api_quote_edit, "/api/quote/show": api_quote_show, "/api/quote/ppclear": api_quote_ppclear, "/api/cam": api_cam, "/api/cam/report": api_cam_report, "/api/song/list": api_song_list, "/api/song/save": api_song_save, "/api/song/delete": api_song_delete, "/api/song/setlist": api_song_setlist, "/api/deck/list": api_deck_list, "/api/deck/save": api_deck_save, "/api/deck/delete": api_deck_delete, "/api/deck/show": api_deck_show, "/api/media/rename": api_media_rename, "/api/media/order": api_media_order, "/api/media/delete": api_media_delete, "/api/media/show": api_media_show, "/api/media/ctl": api_media_ctl, "/api/theme/save": api_theme_save, "/api/theme/delete": api_theme_delete, "/api/plan/clear": api_plan_clear, "/api/plan/preview": api_plan_preview, "/api/plan/apply": api_plan_apply, "/api/bible/set": api_bible_set, "/api/bible/remove": api_bible_remove, "/api/extract": api_extract, "/api/runsheet": api_runsheet,
               "/api/timer": api_timer, "/api/lan": api_lan,
               "/api/preflight": api_preflight, "/api/backup/export": api_backup_export, "/api/backup/import": api_backup_import, "/api/backup/list": api_backup_list,
               "/api/backup/restore": api_backup_restore, "/api/restore/do": api_restore_do, "/api/restore/dismiss": api_restore_dismiss}
REMOTE_POST = {"/api/prevscr", "/api/pp", "/api/search", "/api/bible/set", "/api/lookup", "/api/show", "/api/queue/add", "/api/queue/edit", "/api/step", "/api/display", "/api/clear",
               "/api/scale", "/api/timer"}
REMOTE_GET = {"/remote", "/output", "/stage", "/api/state", "/ping", "/api/chapter", "/api/outputs"}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "SundayControl"

    def log_message(self, *a):
        pass

    def role(self):
        q = parse_qs(urlparse(self.path).query)
        tok = self.headers.get("X-Token") or q.get("t", [""])[0]
        lan = getattr(self.server, "lan", False)
        if QUOTES.get("key") and tok == QUOTES["key"] and urlparse(self.path).path == "/api/quote/add":
            return "quote"                                 # a key that can only add quotes (for the sermon app)
        if not lan and tok == TOKEN:
            return "master"
        if tok == REMOTE_TOKEN and (lan or True):
            return "remote"
        if not lan and tok == DISPLAY_KEY:
            p = urlparse(self.path).path
            if p in ("/output", "/api/state", "/ping") or p.startswith("/media/"):
                return "display"                           # only for looking at the Output page (OBS browser source)
        return None

    def _send(self, code, body, ctype="application/json", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf8")
        elif isinstance(body, str):
            body = body.encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if getattr(self, "_cors", False):
            self.send_header("Access-Control-Allow-Origin", "*")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def _serve_media(self, mid):
        m, p = _media_path(mid)
        if not m or not os.path.isfile(p):
            return self._send(404, "Not found", "text/plain")
        size = os.path.getsize(p)
        etag = '"%x-%x"' % (size, int(os.path.getmtime(p)))
        if self.headers.get("If-None-Match") == etag and not self.headers.get("Range"):
            self.send_response(304)
            self.send_header("ETag", etag)
            self.end_headers()
            return
        start, end, code = 0, size - 1, 200
        mm = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if mm and (mm.group(1) or mm.group(2)):
            a, b = mm.groups()
            start = max(0, size - int(b)) if (not a and b) else int(a)
            if a and b:
                end = min(int(b), size - 1)
            code = 206 if start <= end else 200
        if code == 200:
            start, end = 0, size - 1
        self.send_response(code)
        self.send_header("Content-Type", MEDIA_TYPES.get(m["ext"], "application/octet-stream"))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "private, no-cache")
        self.send_header("ETag", etag)
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with open(p, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except OSError:
            pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/__sunday":                          # lets a second copy of the app find this one
            return self._send(200, "sunday-control", "text/plain")
        if u.path == "/__sunday/show":                     # a second copy asks this one to bring its window forward
            shown = False
            w = NATIVE.get("main")
            if NATIVE["on"] and w is not None:
                with contextlib.suppress(Exception):
                    w.restore()
                    w.show()
                    shown = True
            return self._send(200, "native" if shown else "browser", "text/plain")
        role = self.role()
        if role is None or (role == "remote" and u.path not in REMOTE_GET and not u.path.startswith("/media/")):
            return self._send(403, "Not allowed", "text/plain")
        LAST_SEEN[0] = time.time()
        if u.path.startswith("/media/"):
            return self._serve_media(u.path[7:])
        tok = TOKEN if role == "master" else DISPLAY_KEY if role == "display" else REMOTE_TOKEN
        pages = {"/": PAGE_CONTROL, "/output": PAGE_OUTPUT, "/stage": PAGE_STAGE, "/remote": PAGE_REMOTE}
        if u.path in pages and (u.path != "/" or role == "master"):
            page = pages[u.path]
            if u.path == "/":
                show = bool(SETTINGS.get("splash", True)) and not SPLASH_DONE[0] and (not os.environ.get("SUNDAY_NO_BROWSER") or bool(os.environ.get("SUNDAY_FORCE_SPLASH")))
                SPLASH_DONE[0] = True
                page = page.replace("__SPLASH__", SPLASH_HTML if show else "")
            return self._send(200, page.replace("__COMMON__", COMMON_JS).replace("__LTCSS__", LT_CSS).replace("__TOKEN__", tok),
                              "text/html; charset=utf-8")
        if u.path == "/ping":
            q = parse_qs(u.query)
            if q.get("k", [""])[0] == "out":
                OUT_SEEN[q.get("id", ["x"])[0]] = time.time()
            return self._send(200, {"ok": True})
        if u.path == "/api/outputs":
            now = time.time()
            return self._send(200, {"n": sum(1 for t in OUT_SEEN.values() if now - t < 12)})
        if u.path == "/api/chapter":
            q = parse_qs(u.query)
            book, c = q.get("b", [""])[0], int(q.get("c", ["1"])[0] or 1)
            chs = get_bible(q.get("v", [""])[0] or _vid()).books.get(book)
            if not chs or c not in chs:
                return self._send(200, {"ok": False})
            return self._send(200, {"ok": True, "book": book, "c": c, "chapters": sorted(chs),
                                    "verses": [{"n": n, "t": t} for n, t in sorted(chs[c].items())]})
        if u.path == "/api/state":
            since = int(parse_qs(u.query).get("since", ["0"])[0])
            with COND:
                if since == VER[0]:
                    COND.wait(20)
            LAST_SEEN[0] = time.time()
            return self._send(200, snapshot(role))
        return self._send(404, "Not found", "text/plain")

    def do_OPTIONS(self):
        if urlparse(self.path).path != "/api/quote/add":
            return self._send(404, "Not found", "text/plain")
        self.send_response(204)
        for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Methods", "POST, OPTIONS"),
                     ("Access-Control-Allow-Headers", "Content-Type, X-Token"), ("Access-Control-Allow-Private-Network", "true"),
                     ("Access-Control-Max-Age", "600"), ("Content-Length", "0")):
            self.send_header(k, v)
        self.end_headers()

    def do_POST(self):
        u = urlparse(self.path)
        self._cors = u.path == "/api/quote/add"
        role = self.role()
        if role is None:
            return self._send(403, {"ok": False, "error": "Not allowed"})
        if role == "remote" and u.path not in REMOTE_POST:
            return self._send(403, {"ok": False, "error": "The phone remote cannot do that."})
        LAST_SEEN[0] = time.time()
        n = int(self.headers.get("Content-Length") or 0)
        if u.path == "/api/sermon/upload" and role == "master":
            try:
                return self._send(200, sermon_handle_upload(self.rfile, n, u.query))
            except ValueError as e:
                self.close_connection = True
                return self._send(200, {"ok": False, "error": str(e)})
        if n > MAX_MEDIA and u.path == "/api/media/upload":
            self.close_connection = True
            return self._send(200, {"ok": False, "error": "That file is bigger than 600 MB. Please shrink the video first."})
        raw = self.rfile.read(n) if n else b""
        try:
            if u.path == "/api/sermon/stream" and role == "master":
                return self._send(200, dg_stream_push(raw))
            if u.path == "/api/sermon/audio" and role == "master":
                return self._send(200, sermon_handle_audio(raw, u.query))
            if u.path == "/api/media/upload" and role == "master":
                name = os.path.basename(parse_qs(u.query).get("name", ["media"])[0])
                return self._send(200, api_media_upload(name, raw, parse_qs(u.query).get("conv", [""])[0] == "1"))
            if u.path == "/api/bible/upload" and role == "master":
                name = os.path.basename(parse_qs(u.query).get("name", ["bible"])[0])
                abbr = parse_qs(u.query).get("abbr", [""])[0]
                with LOCK:
                    return self._send(200, api_bible_upload(name, raw, abbr))
            if u.path == "/api/deck/pptx" and role == "master":
                name = os.path.basename(parse_qs(u.query).get("name", ["slides.pptx"])[0])
                return self._send(200, api_deck_pptx(name, raw))
            if u.path == "/api/plan/upload" and role == "master":
                name = os.path.basename(parse_qs(u.query).get("name", ["notes"])[0])
                return self._send(200, api_plan_upload(name, raw))
            if u.path == "/api/extract/upload" and role == "master":
                name = os.path.basename(parse_qs(u.query).get("name", ["notes"])[0])
                return self._send(200, api_extract_upload(name, raw))
            if u.path == "/api/quit" and role == "master":
                self._send(200, {"ok": True})
                threading.Thread(target=lambda: (time.sleep(0.3), os._exit(0)), daemon=True).start()
                return
            if u.path == "/api/open_output_hint":
                return self._send(200, {"ok": True})
            fn = MASTER_POST.get(u.path)
            if fn is None:
                return self._send(404, {"ok": False, "error": "Unknown request"})
            req = json.loads(raw or b"{}")
            req["_role"] = role
            if u.path == "/api/pp":
                return self._send(200, fn(req))
            with LOCK:
                return self._send(200, fn(req))
        except ValueError as e:
            self._send(200, {"ok": False, "error": str(e)})
        except Exception as e:                                           # noqa: BLE001
            self._send(200, {"ok": False, "error": "Something unexpected went wrong: " + str(e),
                             "detail": traceback.format_exc()})


class QuoteHandler(Handler):
    """A second, tiny listener on a fixed port that does one thing: accept quotes (with the quote key)."""
    def role(self):
        q = parse_qs(urlparse(self.path).query)
        tok = self.headers.get("X-Token") or q.get("t", [""])[0]
        return "quote" if (QUOTES.get("key") and tok == QUOTES["key"] and urlparse(self.path).path == "/api/quote/add") else None

    def do_GET(self):
        self._send(404, "Not found", "text/plain")


QPORT = [0]


def start_quote_listener():
    for port in (int(os.environ.get("SUNDAY_QPORT", "47821")), 47822, 47823):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), QuoteHandler)
        except OSError:
            continue
        srv.daemon_threads = True
        srv.lan = False
        QPORT[0] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return


AUTO_EXIT = [True]          # only when it was opened as an ordinary browser tab: quit once that tab has been gone a long while


def watchdog():
    prev = time.time()
    while True:
        time.sleep(5)
        now = time.time()
        if now - prev > 30:                          # the computer was asleep: do not count that as "nobody is using it"
            LAST_SEEN[0] = now
        prev = now
        if AUTO_EXIT[0] and now - LAST_SEEN[0] > 7200:
            os._exit(0)


RUN_PATH = os.path.join(APP_DIR, "running.json")
PREF_PORT = 47800                 # the same address every time, so the browser remembers layout, camera and microphone choices


def _is_ours(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/__sunday", timeout=1.5) as r:
            return r.read() == b"sunday-control"
    except (OSError, ValueError):
        return False


def _find_browser():
    cands = []
    if sys.platform == "darwin":
        for app, exe in (("Google Chrome", "Google Chrome"), ("Microsoft Edge", "Microsoft Edge"), ("Brave Browser", "Brave Browser"), ("Chromium", "Chromium")):
            cands.append(f"/Applications/{app}.app/Contents/MacOS/{exe}")
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            cands += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                      os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    for c in cands:
        if os.path.isfile(c):
            return c
    for n in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(n)
        if p:
            return p
    return ""


def open_ui(url):
    """Open the app in its own window (no tabs or address bar) when Edge or Chrome is there, else in the normal browser."""
    if os.environ.get("SUNDAY_NO_BROWSER"):
        return
    exe = os.environ.get("SUNDAY_BROWSER_CMD") or ("" if os.environ.get("SUNDAY_PLAIN_BROWSER") else _find_browser())
    if exe:
        try:
            subprocess.Popen([exe, "--app=" + url, "--window-size=1500,920"])
            AUTO_EXIT[0] = False                     # a proper app window: it stays until you press Quit
            return
        except OSError:
            pass
    webbrowser.open(url)


NATIVE = {"on": False, "main": None, "wins": {}, "port": 0}


class NativeApi:
    """What the pages can ask the native window to do (only exists inside the app window)."""
    def __init__(self):
        self.win = None

    def toggle_fullscreen(self):
        if self.win is not None:
            self.win.toggle_fullscreen()

    def open_window(self, path, title="Sunday Control", width=1100, height=640):
        return _native_window(str(path), str(title), int(width), int(height))


def _native_window(path, title, w, h):
    import webview
    if not path.startswith("/"):
        return False
    key = path.split("?")[0]
    ex = NATIVE["wins"].get(key)
    if ex is not None:
        try:
            ex.show()
            ex.restore()
            return True
        except Exception:                                                   # noqa: BLE001
            NATIVE["wins"].pop(key, None)
    api = NativeApi()
    win = webview.create_window(title, f"http://127.0.0.1:{NATIVE['port']}{path}", width=w, height=h, js_api=api, background_color="#000000")
    api.win = win
    NATIVE["wins"][key] = win
    with contextlib.suppress(Exception):
        win.events.closed += lambda: NATIVE["wins"].pop(key, None)
    return True


def _log_error(text):
    with contextlib.suppress(Exception):
        os.makedirs(APP_DIR, exist_ok=True)
        with open(os.path.join(APP_DIR, "error.log"), "a", encoding="utf8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")


def native_wanted():
    if "--browser" in sys.argv or os.environ.get("SUNDAY_PLAIN_BROWSER"):
        return False
    return bool(os.environ.get("SUNDAY_NATIVE_TEST")) or not os.environ.get("SUNDAY_NO_BROWSER")


SHOW_REQ = [False]


class _QtHandle:
    """Lets the server thread ask the Qt window to come forward (Qt itself may only be touched from its own thread)."""
    def restore(self):
        pass

    def show(self):
        SHOW_REQ[0] = True


def run_qt(url):
    """Open the app in its own window using the Chromium engine that is built into the app (Qt WebEngine).
    Works offline and does not use Edge or the system's web view. Returns True once the windows have been closed."""
    if "--webview2" in sys.argv:
        return False
    flags = "--autoplay-policy=no-user-gesture-required"
    if "--safe-graphics" in sys.argv or os.path.exists(os.path.join(APP_DIR, "safe_graphics.flag")):                                       # for PCs where the window comes up blank or glitchy
        flags += " --disable-gpu"
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", flags)
    try:
        from PySide6.QtCore import QTimer, QUrl, Qt
        from PySide6.QtGui import QIcon
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
        from PySide6.QtWebEngineWidgets import QWebEngineView
        from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QLabel, QMainWindow, QMessageBox
    except Exception:                                                       # noqa: BLE001
        return False
    started = False
    try:
        if os.name == "nt":
            with contextlib.suppress(Exception):                             # own taskbar identity, so Windows shows our icon and not Python's
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SundayControl.App")
        app = QApplication.instance() or QApplication(sys.argv[:1])
        app.setApplicationName("Sunday Control")
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        icon = None
        with contextlib.suppress(Exception):                                 # the logo is built into the program, so an old icon file lying around can never win
            import base64
            from PySide6.QtGui import QPixmap
            pm = QPixmap()
            if pm.loadFromData(base64.b64decode(ICON_PNG_B64)):
                icon = QIcon(pm)
        if icon is None:
            for cand in (os.path.join(base, "sunday_control.ico"), os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "sunday_control.ico")):
                if os.path.exists(cand):
                    icon = QIcon(cand)
                    break
        if icon is not None:
            app.setWindowIcon(icon)
        store = os.path.join(APP_DIR, "qtweb")
        os.makedirs(store, exist_ok=True)
        profile = QWebEngineProfile("SundayControl", app)
        profile.setPersistentStoragePath(store)                              # keeps layout and device choices between runs
        profile.setCachePath(os.path.join(store, "cache"))
        with contextlib.suppress(Exception):
            profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        windows = []

        def settings_on(page):
            st = page.settings()
            A = QWebEngineSettings.WebAttribute
            for name, val in (("PlaybackRequiresUserGesture", False), ("FullScreenSupportEnabled", True),
                              ("JavascriptCanOpenWindows", True), ("LocalStorageEnabled", True),
                              ("ScreenCaptureEnabled", False), ("JavascriptCanAccessClipboard", True), ("JavascriptCanPaste", True)):
                with contextlib.suppress(Exception):
                    st.setAttribute(getattr(A, name), val)

        class Page(QWebEnginePage):
            def createWindow(self, _kind):                                  # the Output / Stage / Remote windows
                return make_window(None, popup=True).page()

            # the page's own confirm/alert/prompt boxes: plain system look, titled "Sunday Control" (not the long web address)
            def _owner(self):
                return getattr(self, "owner_win", None)                      # set in make_window (the page has no view() in this Qt)

            def javaScriptConfirm(self, origin, msg):
                try:
                    box = QMessageBox(self._owner())
                    box.setWindowTitle("Sunday Control")
                    box.setText(str(msg))
                    box.setIcon(QMessageBox.Icon.Question)
                    box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                    box.setDefaultButton(QMessageBox.StandardButton.No)
                    return box.exec() == QMessageBox.StandardButton.Yes
                except Exception:                                           # noqa: BLE001  fall back to Qt's own box
                    _log_error("confirm box failed, using the standard one:\n" + traceback.format_exc())
                    return super().javaScriptConfirm(origin, msg)

            def javaScriptAlert(self, origin, msg):
                try:
                    box = QMessageBox(self._owner())
                    box.setWindowTitle("Sunday Control")
                    box.setText(str(msg))
                    box.setIcon(QMessageBox.Icon.Information)
                    box.exec()
                except Exception:                                           # noqa: BLE001
                    _log_error("alert box failed, using the standard one:\n" + traceback.format_exc())
                    super().javaScriptAlert(origin, msg)

            def javaScriptPrompt(self, origin, msg, default):
                try:
                    text, ok = QInputDialog.getText(self._owner(), "Sunday Control", str(msg), text=str(default))
                    return ok, text
                except Exception:                                           # noqa: BLE001
                    _log_error("prompt box failed, using the standard one:\n" + traceback.format_exc())
                    return super().javaScriptPrompt(origin, msg, default)

        def allow(page, origin, feature):
            local = origin.host() in ("127.0.0.1", "localhost")
            F = QWebEnginePage.Feature
            media = {getattr(F, n) for n in ("MediaAudioCapture", "MediaVideoCapture", "MediaAudioVideoCapture") if hasattr(F, n)}
            if local and feature in media:
                page.setFeaturePermission(origin, feature, QWebEnginePage.PermissionPolicy.PermissionGrantedByUser)
            else:
                page.setFeaturePermission(origin, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser)

        def on_permission(page, perm):                                       # newer Qt (6.8+)
            ok = perm.origin().host() in ("127.0.0.1", "localhost") and "Media" in str(perm.permissionType())
            perm.grant() if ok else perm.deny()

        def on_download(item):
            name = item.downloadFileName() or "download"
            start = os.path.join(os.path.expanduser("~"), "Downloads", name)
            path, _ = QFileDialog.getSaveFileName(None, "Save", start)
            if not path:
                item.cancel()
                return
            item.setDownloadDirectory(os.path.dirname(path))
            item.setDownloadFileName(os.path.basename(path))
            item.accept()

        profile.downloadRequested.connect(on_download)

        class Win(QMainWindow):
            def __init__(self, main):
                super().__init__()
                self.is_main = main
                if icon is not None:
                    self.setWindowIcon(icon)

            def closeEvent(self, ev):
                if not self.is_main and self in windows:
                    windows.remove(self)                                     # a closed pop-up is really gone, so "Output" can open a new one
                if self.is_main:
                    ans = QMessageBox.question(self, "Sunday Control", "Close Sunday Control? The output screen will go blank.")
                    if ans != QMessageBox.StandardButton.Yes:
                        ev.ignore()
                        return
                    app.quit()
                ev.accept()

        def make_window(target, popup=False, show=True):
            w = Win(main=not popup)
            if popup:
                with contextlib.suppress(Exception):
                    w.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)   # closing it destroys it (otherwise it only hides)
            view = QWebEngineView(w)
            page = Page(profile, view)
            view.setPage(page)
            page.owner_win = w
            settings_on(page)
            crashes, fails = [], [0]

            def on_stopped(status, code, v=view):                            # the web engine behind the window died: the window goes blank, so bring it back
                now = time.time()
                crashes[:] = [t for t in crashes if now - t < 180] + [now]
                _log_error("The window's web engine stopped (status %s, code %s). Restarting the page." % (status, code))
                if len(crashes) >= 2:                                        # twice in a few minutes: graphics driver trouble, so next start uses safe graphics
                    with contextlib.suppress(Exception):
                        os.makedirs(APP_DIR, exist_ok=True)
                        with open(os.path.join(APP_DIR, "safe_graphics.flag"), "w") as f:
                            f.write("1")
                if len(crashes) <= 4:
                    QTimer.singleShot(700, v.reload)

            def on_loaded(ok, v=view, tgt=target):                           # the page did not load (for example the server was still starting)
                if ok:
                    fails[0] = 0
                    return
                fails[0] += 1
                _log_error("The page did not load (try %d)." % fails[0])
                if tgt and fails[0] <= 6:
                    QTimer.singleShot(1500, lambda: v.load(QUrl(tgt)))
            with contextlib.suppress(Exception):
                page.renderProcessTerminated.connect(on_stopped)
            with contextlib.suppress(Exception):
                page.loadFinished.connect(on_loaded)
            w.setCentralWidget(view)
            w.setStyleSheet("QMainWindow{background:#0b0d14}")        # only the window itself: a bare rule would turn every pop-up dark-on-dark
            w.resize(1500, 920) if not popup else w.resize(1100, 640)
            if not popup:
                w.setMinimumSize(1000, 640)
            if hasattr(page, "permissionRequested"):
                page.permissionRequested.connect(lambda perm, p=page: on_permission(p, perm))
            elif hasattr(page, "featurePermissionRequested"):
                page.featurePermissionRequested.connect(lambda origin, feat, p=page: allow(p, origin, feat))
            page.titleChanged.connect(lambda t, win=w: win.setWindowTitle(t or "Sunday Control"))
            page.geometryChangeRequested.connect(lambda r, win=w: win.resize(r.size()))
            with contextlib.suppress(Exception):
                page.windowCloseRequested.connect(w.close)                  # window.close() from the page

            def fullscreen(req, win=w):                                      # double-click on the output screen
                req.accept()
                win.showFullScreen() if req.toggleOn() else win.showNormal()
            page.fullScreenRequested.connect(fullscreen)
            windows.append(w)
            if show:
                w.show()
            if target:
                view.load(QUrl(target))
            return view

        main_view = make_window(url)
        main = main_view.window()
        NATIVE["on"] = True
        NATIVE["main"] = _QtHandle()

        def tick():
            if SHOW_REQ[0]:
                SHOW_REQ[0] = False
                main.showNormal()
                main.raise_()
                main.activateWindow()
        timer = QTimer()
        timer.timeout.connect(tick)
        timer.start(300)

        # ---- Output and Stage full screen on the display the user picked ----
        scr_wins, ident_t, keep = {}, [0.0], []
        base_url = url.split("/?")[0]

        def qt_screens():
            res = []
            prim = app.primaryScreen()
            for i, sc in enumerate(app.screens()):
                g, dpr = sc.geometry(), (sc.devicePixelRatio() or 1)
                res.append({"id": sc.name() or ("screen%d" % (i + 1)), "n": i + 1, "w": int(round(g.width() * dpr)),
                            "h": int(round(g.height() * dpr)), "main": sc == prim, "name": (sc.model() or "").strip()})
            return res

        def alive(w):
            try:
                return w.isVisible()
            except RuntimeError:                                            # the window was closed and deleted
                return False

        def scr_close(which):
            ent = scr_wins.pop(which, None)
            if ent:
                with contextlib.suppress(Exception):
                    ent[0].close()

        def scr_place(w, sc):
            w.showNormal()
            w.setScreen(sc)
            w.move(sc.geometry().topLeft())
            w.showFullScreen()

        def scr_open(which, sc, sid):
            view = make_window(None, popup=True, show=False)
            w = view.window()
            w.setWindowTitle("Sunday Control - " + ("Output" if which == "output" else "Stage screen"))
            with contextlib.suppress(Exception):
                w.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
            w.setStyleSheet("QMainWindow{background:#000}")
            scr_place(w, sc)
            view.load(QUrl("%s/%s?t=%s&fs=%s" % (base_url, which, TOKEN, which)))
            scr_wins[which] = [w, sid]

        def scr_identify():
            for i, sc in enumerate(app.screens()):
                lab = QLabel(str(i + 1))
                lab.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
                lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lab.setStyleSheet("background:#5a44e3;color:#ffffff;font:700 120px 'Segoe UI';border-radius:28px")
                g = sc.geometry()
                lab.setGeometry(g.x() + g.width() // 2 - 130, g.y() + g.height() // 2 - 130, 260, 260)
                lab.show()
                keep.append(lab)
                QTimer.singleShot(2200, lab.close)
            QTimer.singleShot(2600, lambda: keep.clear())

        booted = [False]

        def scr_tick():
            try:
                SCREENS[:] = qt_screens()
                qs = {(sc.name() or ("screen%d" % (i + 1))): sc for i, sc in enumerate(app.screens())}
                with LOCK:
                    c = scr_cfg()
                changed = False
                if not booted[0]:
                    booted[0] = True
                    if len(qs) < 2 and (c["output"]["on"] or c["stage"]["on"]):   # never cover the only screen when the app starts
                        c["output"]["on"] = c["stage"]["on"] = False
                        changed = True
                for which in ("output", "stage"):
                    want, ent = c[which], scr_wins.get(which)
                    if ent and not alive(ent[0]):
                        scr_wins.pop(which, None)
                        ent = None
                        if want["on"]:                                       # the user closed it some other way (for example Alt+F4)
                            want["on"] = False
                            changed = True
                    sc = qs.get(want["screen"])
                    if want["on"] and sc is not None:
                        if ent is None:
                            scr_open(which, sc, want["screen"])
                        elif ent[1] != want["screen"]:
                            scr_place(ent[0], sc)
                            ent[1] = want["screen"]
                    elif ent:
                        scr_close(which)
                if changed:
                    with LOCK:
                        _scr_store(c)
                        bump()
                if SCR_IDENT[0] > ident_t[0]:
                    ident_t[0] = SCR_IDENT[0]
                    scr_identify()
            except Exception:                                               # noqa: BLE001
                _log_error("Screens:\n" + traceback.format_exc())
        scr_timer = QTimer()
        scr_timer.timeout.connect(scr_tick)
        scr_timer.start(700)
        started = True
        app.exec()
        return True
    except Exception:                                                       # noqa: BLE001
        NATIVE["on"] = False
        NATIVE["main"] = None
        _log_error("The built-in window failed:\n" + traceback.format_exc())
        return started


def run_native(url):
    """Open the app in its own window using the system's web view. Returns True once the windows have been closed."""
    try:
        import webview
    except Exception:                                                       # noqa: BLE001
        return False
    try:
        NATIVE["on"] = True
        api = NativeApi()
        win = webview.create_window("Sunday Control", url, width=1500, height=920, min_size=(1000, 640), js_api=api,
                                    confirm_close=True, background_color="#0b0d14")
        api.win = win
        NATIVE["main"] = win
        with contextlib.suppress(Exception):
            webview.settings["ALLOW_DOWNLOADS"] = True
        store = os.path.join(APP_DIR, "webview")
        os.makedirs(store, exist_ok=True)
        gui = "edgechromium" if os.name == "nt" else None                 # never fall back to the old Internet Explorer engine
        try:
            webview.start(gui=gui, private_mode=False, storage_path=store)  # keeps layout and device choices between runs
        except TypeError:
            webview.start(gui=gui)
        return True
    except Exception:                                                       # noqa: BLE001
        NATIVE["on"] = False
        NATIVE["main"] = None
        _log_error("Native window failed, using the browser instead:\n" + traceback.format_exc())
        return False


def _ask_show(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/__sunday/show", timeout=2) as r:
            return r.read() == b"native"
    except (OSError, ValueError):
        return False


def selftest():
    """Used by the automatic build to check that the program and its built-in browser engine were packed correctly."""
    problems = []
    try:
        import PySide6.QtWebEngineCore                                      # noqa: F401
        import PySide6.QtWebEngineWidgets                                   # noqa: F401
        import PySide6.QtWidgets                                            # noqa: F401
    except Exception as e:                                                  # noqa: BLE001
        problems.append("the window engine could not be loaded: " + repr(e))
    base = getattr(sys, "_MEIPASS", None)
    if base:
        found = [f for _r, _d, fs in os.walk(base) for f in fs if f.lower().startswith("qtwebengineprocess")]
        if not found:
            problems.append("QtWebEngineProcess is missing from the package")
        if not os.path.exists(os.path.join(base, "sunday_control.ico")):
            problems.append("the icon file is missing from the package")
    text = "OK" if not problems else "PROBLEMS: " + "; ".join(problems)
    out = os.environ.get("SUNDAY_SELFTEST_OUT")
    if out:
        with open(out, "w", encoding="utf8") as f:
            f.write(text)
    else:
        print(text)
    return 0 if not problems else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    env_port = os.environ.get("SUNDAY_PORT")
    ports = [int(env_port)] if env_port else [PREF_PORT + i for i in range(6)] + [0]
    server = None
    for p in ports:
        try:
            server = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            if p and not os.environ.get("SUNDAY_PRINT_URL") and _is_ours(p):       # already running: just bring up its window
                run = _read(RUN_PATH, {})
                if isinstance(run, dict) and run.get("port") == p and run.get("url"):
                    if not _ask_show(p):
                        open_ui(run["url"])
                    return
    if server is None:
        raise OSError("Could not find a free port to start on.")
    init_state()
    if os.environ.get("SUNDAY_NO_BROWSER") and not os.environ.get("SUNDAY_FORCE_GUIDE"):
        SETTINGS["setup_done"] = True                                   # test runs: no first-run pop-up in the way
    with contextlib.suppress(Exception):
        auto_backup()
        load_restore()
    media_cleanup()
    with contextlib.suppress(Exception):                                   # use the ffmpeg that comes with the app for sermon recordings too
        b = _bundled_ffmpeg()
        if b and not (SC.get("ffmpeg") and os.path.isfile(SC["ffmpeg"])):
            SC["ffmpeg"] = b
    pp_init()
    threading.Thread(target=pp_poll, daemon=True).start()
    threading.Thread(target=stage_watch, daemon=True).start()
    server.daemon_threads = True
    server.lan = False
    url = f"http://127.0.0.1:{server.server_address[1]}/?t={TOKEN}"
    _write(RUN_PATH, {"port": server.server_address[1], "url": url, "pid": os.getpid()})
    if os.environ.get("SUNDAY_PRINT_URL"):
        print(url, REMOTE_TOKEN, flush=True)
    start_quote_listener()
    threading.Thread(target=sermon_worker, daemon=True).start()
    threading.Thread(target=session_saver, daemon=True).start()
    threading.Thread(target=watchdog, daemon=True).start()
    threading.Thread(target=update_loop, daemon=True).start()
    NATIVE["port"] = server.server_address[1]
    st = threading.Thread(target=server.serve_forever, daemon=True)
    st.start()
    if native_wanted():
        AUTO_EXIT[0] = False
        if run_qt(url) or run_native(url):
            os._exit(0)                                 # the app window was closed
        AUTO_EXIT[0] = True
    open_ui(url)
    st.join()


# =============================================================================
#  5. THE PAGES
# =============================================================================
LT_CSS = r"""
.ltroot{--u:10px;--lta:#6d5dfc;--lts:1;display:flex;box-sizing:border-box;pointer-events:none;font-family:"Segoe UI",system-ui,Arial,sans-serif;position:absolute;left:0;right:0;bottom:7%;padding:0 6%}
#lt.ltroot{position:fixed;bottom:var(--lte,7vmin);padding:0 6vmin;z-index:8}
#lt.ltroot.top{bottom:auto;top:var(--lte,7vmin)}.ltprev .ltroot.top{bottom:auto;top:var(--lte,9%)}
.ltroot.l{justify-content:flex-start}.ltroot.c{justify-content:center;text-align:center}.ltroot.r{justify-content:flex-end;text-align:right}
.ltroot.top .ltb{transform:translateY(calc(var(--u)*-4))}
.ltb{max-width:82%;color:#fff;opacity:0;transform:translateY(calc(var(--u)*4));transition:transform .5s cubic-bezier(.2,.8,.2,1),opacity .4s;padding:calc(var(--u)*1.4*var(--lts)) calc(var(--u)*3*var(--lts))}
.ltroot.on .ltb{opacity:1;transform:none}
.ltroot.swap{display:grid;grid-template-columns:minmax(0,1fr)}.ltroot.swap.l{justify-items:start}.ltroot.swap.c{justify-items:center}.ltroot.swap.r{justify-items:end}
.ltroot.swap .ltb{grid-area:1/1;transition:transform var(--fxd,.6s) cubic-bezier(.2,.8,.2,1),opacity var(--fxd,.6s) ease}
.ltroot.swap .ltb.fxin.fx-roll{opacity:0;transform:translateY(calc(var(--u)*6))}.ltroot.swap .ltb.fxout.fx-roll{opacity:0;transform:translateY(calc(var(--u)*-6))}
.ltroot.swap .ltb.fxin.fx-slide{opacity:0;transform:translateX(calc(var(--u)*14))}.ltroot.swap .ltb.fxout.fx-slide{opacity:0;transform:translateX(calc(var(--u)*-14))}
.ltroot.swap .ltb.fxin.fx-fade,.ltroot.swap .ltb.fxout.fx-fade{opacity:0;transform:none}
.lt1{font-weight:700;font-size:calc(var(--u)*4.6*var(--lts));line-height:1.15}
.lt2{font-size:calc(var(--u)*3*var(--lts));opacity:.9;margin-top:calc(var(--u)*.4*var(--lts));line-height:1.2}
.s-bar{background:rgba(8,10,18,.85);border-left:calc(var(--u)*1.1*var(--lts)) solid var(--lta)}
.ltroot.r .s-bar{border-left:0;border-right:calc(var(--u)*1.1*var(--lts)) solid var(--lta)}
.s-box{background:var(--lta)}
.s-clean{padding-left:0;padding-right:0;text-shadow:0 calc(var(--u)*.2) calc(var(--u)*1.2) rgba(0,0,0,.9),0 0 calc(var(--u)*.4) rgba(0,0,0,.8)}
.s-clean .lt1{display:inline-block;border-bottom:calc(var(--u)*.55*var(--lts)) solid var(--lta);padding-bottom:calc(var(--u)*.3)}
"""

COMMON_JS = r"""
function ltBuild(root,l1,l2,c,u){
  root.className='ltroot '+({left:'l',center:'c',right:'r'}[c.pos]||'l')+(c.vpos==='top'?' top':'')+(root.classList.contains('on')?' on':'');
  root.style.setProperty('--lta',c.accent||'#6d5dfc');root.style.setProperty('--lte',((c.edge==null?7:c.edge)*u)+'px');root.style.setProperty('--lts',(c.size||100)/100);root.style.setProperty('--u',u+'px');
  root.innerHTML='<div class="ltb s-'+(c.style||'bar')+'"><div class="lt1">'+esc(l1)+'</div>'+(l2?'<div class="lt2">'+esc(l2)+'</div>':'')+'</div>';
}
const THEME_DEF={layers:[],lwlayers:[],box:null,bgType:'color',bg:'#000000',bg2:'#1a1a40',angle:160,bgImage:'',dim:0.35,color:'#ffffff',font:'Segoe UI',weight:500,italic:false,caps:false,shadow:false,outline:0,outlineColor:'#000000',lineH:1.25,valign:'middle',align:'center',padX:6,padY:5,maxSize:16,refShow:true,refColor:'#ffffff',refSize:3.6,refPos:'br'};
const BUILTIN_THEMES=[{id:'dark',name:'White on black',builtin:1},{id:'navy',name:'White on navy',bg:'#0b1f4d',builtin:1},{id:'light',name:'Dark on white',bg:'#ffffff',color:'#111111',refColor:'#111111',builtin:1},
 {id:'royal',name:'Gold on deep blue',bgType:'gradient',bg:'#0a1740',bg2:'#1b0f3a',color:'#ffe9a8',refColor:'#f5c542',shadow:true,builtin:1},
 {id:'warm',name:'Warm sunrise',bgType:'gradient',bg:'#3a1c0f',bg2:'#8a3b12',angle:200,color:'#fff4e0',refColor:'#ffd9a0',shadow:true,builtin:1}];
function themeBgCss(t,mediaUrl){const img=t.bgType==='image'&&t.bgImage&&mediaUrl?'url("'+mediaUrl(t.bgImage)+'") center/cover no-repeat, ':'';return img+(t.bgType==='gradient'?'linear-gradient('+t.angle+'deg,'+t.bg+','+t.bg2+')':t.bg);}
function themeOf(s){const f=BUILTIN_THEMES.concat(s.themes||[]).find(t=>t.id===s.theme)||BUILTIN_THEMES[0];const t=Object.assign({},THEME_DEF,f);if(f.builtin){t.font=s.font||t.font;t.align=s.align||t.align;}return t;}
function clrMenu(anchor,send){   /* the small menu next to Clear: take away one layer, or all */
  let m=document.getElementById('clrMenu');if(m){m.remove();return;}
  m=document.createElement('div');m.id='clrMenu';m.style.cssText='position:fixed;z-index:99;min-width:170px;background:#1b2130;color:#e8ecf5;border:1px solid #262d3d;border-radius:10px;padding:4px;box-shadow:0 8px 28px rgba(0,0,0,.5);font:14px system-ui,sans-serif';
  [['text','Clear words'],['media','Clear background'],['cam','Clear camera'],['all','Clear all']].forEach(([l,t])=>{const b=document.createElement('button');b.textContent=t;b.style.cssText='display:block;width:100%;text-align:left;background:none;border:0;color:inherit;font:inherit;padding:9px 12px;border-radius:7px;cursor:pointer';
    b.onmouseenter=()=>b.style.background='rgba(124,108,240,.28)';b.onmouseleave=()=>b.style.background='none';b.onclick=()=>{m.remove();send(l);};m.appendChild(b);});
  document.body.appendChild(m);const r=anchor.getBoundingClientRect();m.style.left=Math.max(6,Math.min(innerWidth-m.offsetWidth-6,r.right-m.offsetWidth))+'px';
  const below=r.bottom+m.offsetHeight+8<innerHeight;m.style.top=(below?r.bottom+4:r.top-m.offsetHeight-4)+'px';
  setTimeout(()=>document.addEventListener('click',function f(e){if(!m.contains(e.target)){m.remove();document.removeEventListener('click',f);}}),0);}
function thGeom(el,it){el.style.left=it.x+'%';el.style.top=it.y+'%';el.style.width=it.w+'%';el.style.height=it.h+'%';el.style.transform=it.rot?'rotate('+it.rot+'deg)':'';}
function thItem(it,mu){
  const d=document.createElement('div');d.className='thi';d.dataset.id=it.id;d.style.cssText='position:absolute;box-sizing:border-box;pointer-events:none;';thGeom(d,it);d.style.opacity=(it.op==null?100:it.op)/100;
  if(it.k==='shape'){d.style.background=it.fill2?'linear-gradient('+(it.angle==null?90:it.angle)+'deg,'+it.fill+','+it.fill2+')':it.fill;
    if(it.bw>0)d.style.border=it.bw+'cqmin solid '+it.bc;d.style.borderRadius=it.g==='ellipse'?'50%':(it.g==='round'?(it.rad*0.5)+'cqmin':'0');}
  else if(it.k==='text'){d.style.display='flex';d.style.alignItems='center';d.style.justifyContent={left:'flex-start',center:'center',right:'flex-end'}[it.al]||'center';
    const s=document.createElement('div');s.textContent=it.t;s.style.cssText='width:100%;white-space:pre-wrap;line-height:1.1;text-align:'+(it.al||'center')+';font-size:'+it.size+'cqh;color:'+it.color+';font-family:"'+it.font+'",system-ui,Arial,sans-serif;font-weight:'+(it.bold?700:400)+';font-style:'+(it.italic?'italic':'normal')+(it.shadow?';text-shadow:0 .04em .14em rgba(0,0,0,.75)':'');d.appendChild(s);}
  else if(it.m){const e=document.createElement(it.k==='vid'?'video':'img');if(it.k==='vid'){e.muted=true;e.loop=true;e.autoplay=true;e.playsInline=true;e.setAttribute('muted','');}
    e.src=mu(it.m);e.draggable=false;e.style.cssText='width:100%;height:100%;display:block;object-fit:'+(it.fit==='fill'?'fill':it.fit||'cover');d.appendChild(e);if(it.k==='vid')e.play&&e.play().catch(()=>{});}
  return d;}
function thLayers(host,list,mu){if(!host)return;const k=JSON.stringify(list||[]);if(host._k===k)return;host._k=k;host.innerHTML='';host.style.containerType='size';(list||[]).forEach(it=>host.appendChild(thItem(it,mu)));}
function applyTheme(t,E,u,mediaUrl){
  if(E.layB)thLayers(E.layB,(t.layers||[]).filter(i=>i.z!=='front'),mediaUrl);
  if(E.layF)thLayers(E.layF,(t.layers||[]).filter(i=>i.z==='front'),mediaUrl);
  {const bx=t.box,uw=u==='vmin'?'vw':'cqw',uh=u==='vmin'?'vh':'cqh',R=E.root.style;   /* the verse area: the screen's padding, so the text still fits itself inside it */
   R.setProperty('--ax',bx?bx.x+uw:'0px');R.setProperty('--ay',bx?bx.y+uh:'0px');R.setProperty('--ar',bx?Math.max(0,100-bx.x-bx.w)+uw:'0px');R.setProperty('--ab',bx?Math.max(0,100-bx.y-bx.h)+uh:'0px');}
  const r=E.root,img=t.bgType==='image'&&t.bgImage&&mediaUrl?'url("'+mediaUrl(t.bgImage)+'") center/cover no-repeat, ':'';
  r.style.background=img+(t.bgType==='gradient'?'linear-gradient('+t.angle+'deg,'+t.bg+','+t.bg2+')':t.bg);
  E.dim.style.background=img?'rgba(0,0,0,'+t.dim+')':'transparent';
  r.style.color=t.color;r.style.fontFamily='"'+t.font+'",system-ui,Arial,sans-serif';
  const x=E.txt.style;x.textAlign=t.align;x.fontWeight=t.weight;x.fontStyle=t.italic?'italic':'normal';x.lineHeight=t.lineH;x.textTransform=t.caps?'uppercase':'none';
  x.textShadow=t.shadow?'0 .04em .14em rgba(0,0,0,.75)':'none';x.webkitTextStroke=t.outline>0?t.outline+'px '+t.outlineColor:'0';x.paintOrder='stroke fill';
  E.box.style.alignItems={top:'flex-start',middle:'center',bottom:'flex-end'}[t.valign];E.box.style.padding=t.padY+u+' '+t.padX+u+' 1'+u;
  const f=E.ref.style;f.display=t.refShow?'block':'none';f.color=t.refColor;f.fontSize='max('+t.refSize+u+','+(u==='vmin'?18:6)+'px)';const rtop=t.refPos[0]==='t';f.textAlign={br:'right',bl:'left',bc:'center',tc:'center',tl:'left',tr:'right'}[t.refPos]||'right';f.order=rtop?-1:0;f.padding=rtop?(t.padY+u+' '+t.padX+u+' 1'+u):('1'+u+' '+t.padX+u+' '+t.padY+u);f.textShadow=x.textShadow;
}
const T="__TOKEN__";
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,body){
  try{const r=await fetch(path+(path.includes('?')?'&':'?')+'t='+T,{method:body===undefined?'GET':'POST',
    headers:{'X-Token':T,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});return await r.json();}
  catch(e){return {ok:false,error:'Lost contact with the app.'};}
}
let V=0,SK=0,ST=null;
function startPoll(cb){(async function loop(){for(;;){try{
  const r=await fetch(`/api/state?since=${V}&t=${T}`);const j=await r.json();V=j.v;SK=j.now*1000-Date.now();ST=j;cb(j);
 }catch(e){await new Promise(r=>setTimeout(r,1200));}}})();}
const nowMs=()=>Date.now()+SK;
const pad=n=>String(n).padStart(2,'0');
const fmtDate=ms=>new Date(ms).toLocaleDateString(undefined,{weekday:'short',day:'numeric',month:'short'});
const fmtClock=ms=>{const d=new Date(ms);return pad(d.getHours())+':'+pad(d.getMinutes())+':'+pad(d.getSeconds());};
const fmtHM=ms=>{const d=new Date(ms);return pad(d.getHours())+':'+pad(d.getMinutes());};
function fmtDur(sec){const neg=sec<0;sec=Math.abs(Math.round(sec));return (neg?'-':'')+Math.floor(sec/60)+':'+pad(sec%60);}
function timerInfo(S,now){
  const items=S.runsheet.items,t=S.timer,i=t.idx,out={items,idx:i,started:i>=0,finished:items.length>0&&i>=items.length};
  if(!out.started||out.finished||!items.length)return out;
  const it=items[i],dur=it.min*60+(t.extra[String(it.id)]||0),st=t.starts[i];
  out.cur=it;out.dur=dur;out.elapsed=now/1000-st;out.remaining=dur-out.elapsed;out.next=items[i+1]||null;
  let plan=t.anchor;for(let k=0;k<i;k++)plan+=items[k].min*60;
  out.behind=st-plan;
  let left=out.remaining;for(let k=i+1;k<items.length;k++)left+=items[k].min*60;
  out.endEst=now+left*1000;return out;
}
function behindText(b){const a=Math.abs(Math.round(b));if(a<20)return 'on time';return (b>0?'behind by ':'ahead by ')+fmtDur(a);}
setInterval(()=>fetch('/ping?t='+T).catch(()=>{}),15000);
/* ---- slides imported from PowerPoint: drawn from their layout, the way PowerPoint shows them ---- */
function ppCol(c,a){if(!c)return 'transparent';if(a==null||a>=1)return c;const n=parseInt(c.slice(1),16);return 'rgba('+(n>>16&255)+','+(n>>8&255)+','+(n&255)+','+a+')';}
function ppFill(f,mu){if(!f||f.none)return 'transparent';if(f.g){const st=f.g.map(g=>ppCol(g[1],g[2])+' '+g[0]+'%').join(',');return 'linear-gradient('+((f.ang||0)+90)+'deg,'+st+')';}
  if(f.m)return 'url("'+mu(f.m)+'") 0 0/100% 100% no-repeat';return ppCol(f.c,f.a);}
function ppRender(host,pp,mu){
  host.innerHTML='';const W=host.clientWidth,H=host.clientHeight;if(!W||!H||!pp)return;
  host.style.display='flex';host.style.alignItems='center';host.style.justifyContent='center';
  const ar=pp.w/pp.h;let sw=W,sh=W/ar;if(sh>H){sh=H;sw=H*ar;}const k=sw/pp.w;
  const st=document.createElement('div');st.style.cssText='position:relative;flex:none;overflow:hidden;width:'+sw+'px;height:'+sh+'px;background:'+ppFill(pp.bg,mu);host.appendChild(st);
  const fitQ=[];
  const place=(el,it)=>{el.style.position='absolute';el.style.left=(it.x*k)+'px';el.style.top=(it.y*k)+'px';el.style.width=(it.w*k)+'px';el.style.height=(it.h*k)+'px';
    const tr=[];if(it.rot)tr.push('rotate('+it.rot+'deg)');if(it.fh)tr.push('scaleX(-1)');if(it.fv)tr.push('scaleY(-1)');if(tr.length)el.style.transform=tr.join(' ');};
  const lnCss=(el,ln)=>{if(!ln)return;el.style.boxSizing='border-box';el.style.border=Math.max(0.5,ln.w*k)+'px '+(ln.d==='dash'?'dashed':ln.d==='dot'?'dotted':'solid')+' '+ppCol(ln.c,ln.a);};
  const paras=(box,t,it,scale)=>{box.innerHTML='';const fs=(scale||1)*(t.fs||1);
    box.style.cssText+=';display:flex;flex-direction:column;justify-content:'+({c:'center',b:'flex-end',t:'flex-start'}[t.an])+';padding:'+t.ins.map(v=>v*k+'px').join(' ')+';box-sizing:border-box;overflow:visible';
    t.paras.forEach(p=>{const d=document.createElement('div');const big=Math.max(1,...p.runs.map(r=>r.sz||18),p.esz||18)*fs;
      let lh=1.2;if(p.ls){lh=p.ls[0]==='%'?(p.ls[1]-((t.lr||0)*100))/100*1.2:null;}
      d.style.cssText='text-align:'+({l:'left',c:'center',r:'right',j:'justify'}[p.al]||'left')+';white-space:'+(t.wrap?'pre-wrap':'pre')+';overflow-wrap:break-word;'+(lh?'line-height:'+lh+';':'line-height:'+(p.ls[1]*k)+'px;');
      if(p.sb)d.style.marginTop=(p.sb[0]==='pt'?p.sb[1]*k:p.sb[1]/100*big*k)+'px';if(p.sa)d.style.marginBottom=(p.sa[0]==='pt'?p.sa[1]*k:p.sa[1]/100*big*k)+'px';
      if(p.mar||p.bu){d.style.paddingLeft=(p.mar||0)*k+'px';if(p.ind)d.style.textIndent=p.ind*k+'px';}
      let any=false;if(p.bu){const b=document.createElement('span');b.textContent=p.bu+'\u00a0';b.style.fontSize=(p.runs[0]?p.runs[0].sz:18)*fs*k+'px';if(p.runs[0]&&p.runs[0].c)b.style.color=p.runs[0].c;d.appendChild(b);}
      p.runs.forEach(r=>{if(r.t==='\n'){d.appendChild(document.createElement('br'));return;}any=true;const s=document.createElement(r.bl>0?'sup':'span');s.textContent=r.cap==='all'?r.t.toUpperCase():r.t;
        const sz=(r.sz||18)*fs*k;s.style.fontSize=(r.bl?sz*0.7:sz)+'px';if(r.b)s.style.fontWeight='700';if(r.i)s.style.fontStyle='italic';
        const dec=[];if(r.u)dec.push('underline');if(r.s)dec.push('line-through');if(dec.length)s.style.textDecoration=dec.join(' ');if(r.c)s.style.color=ppCol(r.c,r.ca);if(r.f)s.style.fontFamily="'"+r.f+"',Calibri,Arial,sans-serif";if(r.sp)s.style.letterSpacing=r.sp*k+'px';d.appendChild(s);});
      if(!any&&!p.bu){d.innerHTML='&nbsp;';d.style.fontSize=(p.esz||18)*fs*k+'px';}box.appendChild(d);});};
  const text=(box,t,it)=>{paras(box,t,it,1);if(t.af){fitQ.push(()=>{let sc=1;for(let n=0;n<14&&box.scrollHeight>box.clientHeight+1&&sc>0.3;n++){sc*=0.93;paras(box,t,it,sc);}});}};
  const drawLine=it=>{const ln=it.ln||{},x2=it.x+it.w,y2=it.y+it.h;const sv=document.createElementNS('http://www.w3.org/2000/svg','svg');sv.setAttribute('width',sw);sv.setAttribute('height',sh);sv.style.cssText='position:absolute;left:0;top:0;overflow:visible;pointer-events:none';
    const l=document.createElementNS('http://www.w3.org/2000/svg','line');const ax=it.fh?x2:it.x,bx=it.fh?it.x:x2,ay=it.fv?y2:it.y,by=it.fv?it.y:y2;
    l.setAttribute('x1',ax*k);l.setAttribute('y1',ay*k);l.setAttribute('x2',bx*k);l.setAttribute('y2',by*k);l.setAttribute('stroke',ppCol(ln.c,1));l.setAttribute('stroke-opacity',ln.a==null?1:ln.a);l.setAttribute('stroke-width',Math.max(0.5,(ln.w||1)*k));
    if(ln.d)l.setAttribute('stroke-dasharray',ln.d==='dot'?'1 3':'6 4');sv.appendChild(l);st.appendChild(sv);};
  pp.items.forEach(it=>{
    if(it.k==='ln'){drawLine(it);return;}
    if(it.k==='pic'){const b=document.createElement('div');place(b,it);b.style.overflow='hidden';if(it.al!=null)b.style.opacity=it.al;
      const im=document.createElement('img');im.src=mu(it.m);im.draggable=false;const c=it.cr||[0,0,0,0],fw=1-c[0]-c[2]||1,fh=1-c[1]-c[3]||1;
      im.style.cssText='position:absolute;display:block;max-width:none;width:'+(100/fw)+'%;height:'+(100/fh)+'%;left:'+(-c[0]/fw*100)+'%;top:'+(-c[1]/fh*100)+'%;'+(it.fl?'filter:'+it.fl+';':'');b.appendChild(im);lnCss(b,it.ln);st.appendChild(b);return;}
    if(it.k==='tbl'){const b=document.createElement('div');place(b,it);const sum=it.cols.reduce((a,c)=>a+c,0)||1;let y=0;
      it.rows.forEach(r=>{let x=0;r.cells.forEach((c,ci)=>{const w=(it.cols[ci]||0)*it.w/sum,cell=document.createElement('div');cell.style.cssText='position:absolute;left:'+x*k+'px;top:'+y*k+'px;width:'+w*k+'px;height:'+r.h*k+'px;box-sizing:border-box;border:'+Math.max(.5,k)+'px solid rgba(128,128,128,.5);'+(c.f?'background:'+ppFill(c.f,mu)+';':'');
        if(c.t)text(cell,c.t,it);b.appendChild(cell);x+=w;});y+=r.h;});st.appendChild(b);return;}
    const b=document.createElement('div');place(b,it);
    if(it.f)b.style.background=ppFill(it.f,mu);lnCss(b,it.ln);
    if(it.g==='ellipse')b.style.borderRadius='50%';else if(it.g==='roundRect')b.style.borderRadius=(it.adj||0.16667)*Math.min(it.w,it.h)*k+'px';
    else if(it.g==='triangle'){b.style.clipPath='polygon(50% 0,100% 100%,0 100%)';}else if(it.g==='diamond'){b.style.clipPath='polygon(50% 0,100% 50%,50% 100%,0 50%)';}
    if(it.t)text(b,it.t,it);st.appendChild(b);});
  fitQ.forEach(f=>f());
}
"""

PAGE_OUTPUT = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Output</title>
<style>
html,body{margin:0;height:100%;overflow:hidden;cursor:none}
body{display:flex;flex-direction:column;background:#000;color:#fff;font-family:"Segoe UI",system-ui,Arial,sans-serif;transition:background .15s}
body.theme-dark{background:#000;color:#fff}body.theme-navy{background:#0b1f4d;color:#fff}body.theme-light{background:#fff;color:#111}
body.black{background:#000!important}
#box{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;padding:5vmin 6vmin 1vmin}
#txt{width:100%;line-height:1.25;font-weight:500}
#txt sup{font-size:.55em;opacity:.7;margin-right:.15em;vertical-align:.45em}
.hl{border-radius:0;padding:0;-webkit-box-decoration-break:clone;box-decoration-break:clone}.vb{margin:0 0 .55em}.vt{font-size:.42em;letter-spacing:.12em;opacity:.65;font-weight:700;margin-bottom:.1em}
#ref{padding:1vmin 6vmin 4vmin;text-align:right;font-size:max(3.6vmin,18px);font-weight:700;opacity:.85}
body.vbg #txt,body.vbg #ref,body.mlay #txt,body.mlay #ref{text-shadow:0 .25vmin 1.6vmin rgba(0,0,0,.8),0 0 .6vmin rgba(0,0,0,.6)}
#bgv{position:fixed;inset:0;width:100%;height:100%;object-fit:cover;z-index:0;display:none;background:#000;pointer-events:none}
#dim{position:fixed;inset:0;z-index:0;pointer-events:none}#box,#ref{position:relative;z-index:1}
#med{position:fixed;inset:0;z-index:5;background:#000;display:none}#med.bgl{z-index:0}
#cam{position:fixed;z-index:6;background:#000;display:none;border-radius:1vmin;box-shadow:0 .5vmin 3vmin rgba(0,0,0,.6)}body.black #cam{visibility:hidden}
__LTCSS__
body.lower{justify-content:flex-end;--lwb:rgba(8,10,18,calc(var(--lwo,86)/100))}
body.lower #box{box-sizing:border-box;flex:0 0 calc(var(--lwh,20vh)*.76);min-height:0;margin:0 5vmin;padding:1.2vmin 3vmin!important;background:var(--lwb);border-left:1.1vmin solid var(--lta,#6d5dfc)}
body.lower #ref{margin:0 5vmin var(--lwe,4vmin);padding:.2vmin 3vmin 1.2vmin!important;background:var(--lwb);border-left:1.1vmin solid var(--lta,#6d5dfc)}
body.lower #ref:empty{padding:0!important;margin-top:0;background:none;border:0}body.lower #box:has(+ #ref:empty){margin-bottom:var(--lwe,4vmin)}
body.lower #txt,body.lower #ref{color:#fff!important;text-shadow:0 .2vmin 1.2vmin rgba(0,0,0,.65)}
body.lower.refup #ref{order:-1;margin:0 5vmin 0}body.lower.refup #box{margin-bottom:var(--lwe,4vmin)}
body.lower.lwtop.refup #ref{margin:var(--lwe,4vmin) 5vmin 0}body.lower.lwtop.refup #box{margin-top:0;margin-bottom:0}
body.lower.refup #ref:empty{margin:0}body.lower.refup #box:has(+ #ref:empty){margin-bottom:var(--lwe,4vmin)}body.lower.lwtop.refup #box:has(+ #ref:empty){margin-top:var(--lwe,4vmin);margin-bottom:0}
body.lower.lwtop{justify-content:flex-start}body.lower.lwtop #box{margin-top:var(--lwe,4vmin)}body.lower.lwtop #ref{margin-bottom:0}body.lower.lwtop #box:has(+ #ref:empty){margin-bottom:0}
body.clear{background:transparent!important}body.clear #bgv,body.clear #dim{display:none!important}body.clear #txt,body.clear #ref{text-shadow:0 .25vmin 1.6vmin rgba(0,0,0,.85),0 0 .6vmin rgba(0,0,0,.7)}
#cap{position:fixed;left:50%;transform:translateX(-50%);bottom:4vmin;max-width:86vw;z-index:8;display:none;text-align:center;font-weight:600;font-size:4.6vmin;line-height:1.25;color:#fff;background:rgba(0,0,0,.72);padding:1.2vmin 2.6vmin;border-radius:1.6vmin;text-shadow:0 .2vmin .6vmin rgba(0,0,0,.6)}#cap.on{display:block;animation:capin .25s ease-out}@keyframes capin{from{opacity:0;transform:translateX(-50%) translateY(1vmin)}to{opacity:1;transform:translateX(-50%)}}
#tk{position:fixed;left:0;right:0;height:var(--tkh,7vmin);overflow:hidden;z-index:7;display:none;align-items:center;background:var(--tkb,#0b0e18);color:var(--tkc,#fff);font-weight:600;white-space:nowrap}
#tk.on{display:flex}#tk.b{bottom:0}#tk.t{top:0}#tk span{display:inline-block;will-change:transform;font-size:calc(var(--tkh,7vmin)*.5);line-height:1}
body.tkb,body.tkt{box-sizing:border-box}body.tkb{padding-bottom:var(--tkh)}body.tkt{padding-top:var(--tkh)}
body:not(.lower){padding:var(--ay,0px) var(--ar,0px) var(--ab,0px) var(--ax,0px);box-sizing:border-box}body.tkb:not(.lower){padding-bottom:calc(var(--ab,0px) + var(--tkh))}body.tkt:not(.lower){padding-top:calc(var(--ay,0px) + var(--tkh))}
.thlay{position:fixed;inset:0;pointer-events:none;container-type:size}#thB{z-index:1}#thF{z-index:2}
body.lower #thB,body.lower #thF,body.black #thB,body.black #thF,body.clear #thB,body.clear #thF,body.ppmode #thB,body.ppmode #thF,body.ltonly #thB,body.ltonly #thF{display:none!important}
#box>.thlw{position:absolute;inset:0;pointer-events:none;container-type:size;z-index:0}#box>.thlw.f{z-index:2}#box>#txt{position:relative;z-index:1}
body.tkb #lt.ltroot:not(.top){bottom:calc(var(--lte,7vmin) + var(--tkh))}body.tkt #lt.ltroot.top{top:calc(var(--lte,7vmin) + var(--tkh))}
body.lower:not(.lwtop) #lt.ltroot:not(.top){bottom:calc(var(--lwe,4vmin) + var(--lwh,20vh) + 2vmin + var(--tkh))}body.lower.lwtop #lt.ltroot.top{top:calc(var(--lwe,4vmin) + var(--lwh,20vh) + 2vmin + var(--tkh))}   /* a name caption waits above (or below) a scripture bar instead of covering it */
body.ltonly{background:transparent!important}body.ltonly #box,body.ltonly #ref,body.ltonly #bgv,body.ltonly #dim,body.ltonly #med,body.ltonly #cam,body.ltonly #hint{display:none!important}
#hint{position:fixed;z-index:9;left:50%;bottom:4vh;transform:translateX(-50%);background:rgba(0,0,0,.7);color:#fff;padding:8px 16px;border-radius:8px;font:16px system-ui;transition:opacity .6s}
</style></head><body>
<video id="bgv" muted loop autoplay playsinline></video><div id="dim"></div><div id="thB" class="thlay"></div><div id="box"><div id="txt"></div></div><div id="ref"></div><div id="thF" class="thlay"></div><div id="med"></div><video id="cam" playsinline autoplay muted></video><div id="lt" class="ltroot"></div><div id="tk"><span></span></div><div id="cap"></div><div id="hint">Double-click for full screen</div>
<script>
__COMMON__
const box=$('#box'),txt=$('#txt'),ref=$('#ref');let key='',TH=null,MEDKEY='',MEDEL=null;
const preview=location.search.includes('preview=1'),LTONLY=location.search.includes('lt=only'),OBS=location.search.includes('obs=1'),CLEAR=location.search.includes('clear=1');
if(LTONLY)document.body.classList.add('ltonly');
(function(){const m=/[?&]fs=(output|stage)/.exec(location.search);if(!m)return;const which=m[1];
  const go=()=>{const st=document.createElement('style');st.textContent='#fsx{position:fixed;top:2vmin;right:2vmin;z-index:2147483000;width:6vmin;height:6vmin;min-width:40px;min-height:40px;border-radius:50%;border:0;background:rgba(20,22,30,.78);color:#fff;font:600 3vmin/1 system-ui,sans-serif;cursor:pointer;opacity:0;transition:opacity .25s;display:flex;align-items:center;justify-content:center;pointer-events:none}#fsx.show{opacity:1;pointer-events:auto}#fsx:hover{background:#e5233b}html.fsidle,html.fsidle *{cursor:none!important}';document.head.appendChild(st);
    const b=document.createElement('button');b.id='fsx';b.title='Close this screen';b.setAttribute('aria-label','Close this screen');b.textContent='\u2715';document.body.appendChild(b);
    let tm=0;const wake=()=>{b.classList.add('show');document.documentElement.classList.remove('fsidle');clearTimeout(tm);tm=setTimeout(()=>{b.classList.remove('show');document.documentElement.classList.add('fsidle');},2500);};
    addEventListener('mousemove',wake);
    b.onclick=()=>fetch('/api/screens/close?t='+T,{method:'POST',headers:{'X-Token':T,'Content-Type':'application/json'},body:JSON.stringify({which:which})}).catch(()=>{});};
  if(document.body)go();else addEventListener('DOMContentLoaded',go);})();
var LTK='',LTN=-1,TKK='',TKA=null;
function tkOf(S){const t=S.tk||{},c=Object.assign({pos:'bottom',speed:5,size:100,color:'#ffffff',bg:'#0b0e18',op:90},(S.settings||{}).tk||{});return {on:!!(t.on&&t.text),c:c,t:t,h:6.8*c.size/100};}
function tkSync(S){
  const el=$('#tk');if(!el)return;const o=tkOf(S);
  if(!o.on){el.classList.remove('on');if(TKA){try{TKA.cancel();}catch(e){}TKA=null;}TKK='';return;}
  const u=Math.min(innerWidth,innerHeight)/100,c=o.c,k=JSON.stringify([o.t.n,o.t.text,c,Math.round(u),innerWidth]);
  el.className='on '+(c.pos==='top'?'t':'b');
  const bg=c.bg||'#0b0e18',r=parseInt(bg.slice(1,3),16),g=parseInt(bg.slice(3,5),16),b=parseInt(bg.slice(5,7),16);
  el.style.setProperty('--tkh',(o.h*u)+'px');el.style.setProperty('--tkb','rgba('+r+','+g+','+b+','+(c.op/100)+')');el.style.setProperty('--tkc',c.color||'#fff');
  if(k===TKK)return;TKK=k;
  const sp=el.firstElementChild;sp.textContent=o.t.text;void sp.offsetWidth;
  const W=innerWidth,tw=sp.offsetWidth,gap=W*0.25,pps=(c.speed*3+2)*u,dur=(W+tw+gap)/pps*1000;
  if(TKA){try{TKA.cancel();}catch(e){}}
  TKA=sp.animate([{transform:'translateX('+W+'px)'},{transform:'translateX('+(-tw-gap)+'px)'}],{duration:dur,iterations:Infinity,easing:'linear'});
}
function ltSwap(el,l1,l2,c,u,fx,dur){   /* a new caption replaces the one on screen: the old one moves out while the new one moves in */
  const tmp=document.createElement('div');ltBuild(tmp,l1,l2,c,u);const nw=tmp.firstChild;if(!nw)return false;
  if(el._swT){clearTimeout(el._swT);el.querySelectorAll('.ltb.fxout').forEach(x=>x.remove());}
  const old=el.querySelector('.ltb');['--lta','--lte','--lts','--u'].forEach(p=>el.style.setProperty(p,tmp.style.getPropertyValue(p)));
  el.style.setProperty('--fxd',dur+'ms');el.className=tmp.className+' on swap';
  nw.classList.add('fxin','fx-'+fx);if(old)old.classList.add('fx-'+fx);el.appendChild(nw);void nw.offsetWidth;
  requestAnimationFrame(()=>requestAnimationFrame(()=>{nw.classList.remove('fxin');if(old)old.classList.add('fxout');}));
  el._swT=setTimeout(()=>{el.querySelectorAll('.ltb.fxout').forEach(x=>x.remove());el.classList.remove('swap');nw.classList.remove('fx-'+fx);el._swT=0;},dur+120);
  return true;
}
function ltSync(S){
  const el=$('#lt');if(!el)return;const lt=S.lt||{},c=Object.assign({style:'bar',accent:'#6d5dfc',pos:'left',vpos:'bottom',size:100,edge:7,fx:'roll',fxt:600},(S.settings||{}).lt||{});
  if(!lt.on){el.classList.remove('on');return;}
  const u=Math.min(innerWidth,innerHeight)/100,k=JSON.stringify([lt.n,lt.l1,lt.l2,c.style,c.accent,c.pos,c.vpos,c.edge,c.size,Math.round(u)]);
  if(k!==LTK){const was=el.classList.contains('on'),changed=lt.n!==LTN,fresh=changed||!was;LTK=k;LTN=lt.n;
    if(was&&changed&&c.fx!=='none'&&ltSwap(el,lt.l1,lt.l2,c,u,c.fx||'roll',c.fxt||600))return;
    if(fresh)el.classList.remove('on');ltBuild(el,lt.l1,lt.l2,c,u);void el.offsetWidth;requestAnimationFrame(()=>el.classList.add('on'));}
  else el.classList.add('on');
}
if(preview||LTONLY||OBS){const h=$('#hint');if(h)h.remove();}
if(preview)0;else if(!LTONLY&&!OBS){setTimeout(()=>{const h=$('#hint');if(h)h.style.opacity=0;},5000);
  const OID=Math.random().toString(36).slice(2);const ping=()=>fetch('/ping?k=out&id='+OID+'&t='+T).catch(()=>{});ping();setInterval(ping,4000);}
var LOWERNOW=false;
function fit(){
  const L=ST.live;if(L.mode!=='scripture'&&!(L.mode==='slide'&&L.slide))return;
  const avail=box.clientHeight-(parseFloat(getComputedStyle(box).paddingTop)+parseFloat(getComputedStyle(box).paddingBottom));
  let lo=12,hi=Math.min(innerWidth,innerHeight)*(LOWERNOW?5.6:((TH&&TH.maxSize)||16))/100,best=lo;
  for(let k=0;k<14;k++){const mid=(lo+hi)/2;txt.style.fontSize=mid+'px';if(txt.offsetHeight<=avail){best=mid;lo=mid;}else hi=mid;}
  txt.style.fontSize=(best*(L.mode==='slide'?(L.slide.size||100)/100:(L.scale||1)))+'px';
  if(LOWERNOW)ref.style.fontSize=Math.max(11,parseFloat(txt.style.fontSize)*((ST.settings.lw_ref_size==null?60:ST.settings.lw_ref_size)/100))+'px';
}
function showMedia(m){const med=$('#med');med.style.display='block';const k=m.id+'|'+m.stamp;
  if(k!==MEDKEY){MEDKEY=k;med.innerHTML='';const el=document.createElement(m.kind==='video'?'video':'img');el.src='/media/'+m.id+'?t='+T;el.style.cssText='width:100%;height:100%';if(m.kind==='video'){el.playsInline=true;el.preload='auto';el.onerror=()=>{const h=$('#hint');if(h){h.textContent='This video cannot be played here. Convert it in the Media tab.';h.style.opacity=1;setTimeout(()=>h.style.opacity=0,8000);}};}med.appendChild(el);MEDEL=el;}
  const el=MEDEL;el.style.objectFit=m.fit==='cover'?'cover':'contain';
  if(m.kind==='video'){el.loop=!!m.loop;el.muted=preview||!!m.muted;if(m.paused)el.pause();else el.play().catch(()=>{el.muted=true;el.play().catch(()=>{});const h=$('#hint');if(h){h.textContent='Click this screen once to turn the sound on';h.style.opacity=1;setTimeout(()=>h.style.opacity=0,6000);}});}}
function hideMedia(){const med=$('#med');if(MEDKEY){med.innerHTML='';MEDKEY='';MEDEL=null;}med.style.display='none';}
var CAMKEY='',CAMS=null;
function camReport(ok,msg){fetch('/api/cam/report?t='+T,{method:'POST',headers:{'X-Token':T,'Content-Type':'application/json'},body:JSON.stringify({ok:ok,msg:msg})}).catch(()=>{});}
async function camSync(c){
  const v=$('#cam');if(preview||!v)return;c=c||{};
  const stop=()=>{if(CAMS){CAMS.getTracks().forEach(t=>t.stop());CAMS=null;}v.srcObject=null;CAMKEY='';};
  if(!c.on){if(CAMS){stop();camReport(true,'');}v.style.display='none';return;}
  const st=v.style,full=c.layout==='full',cor=c.layout==='corner';
  st.display=c.layout==='audio'?'none':'block';st.transform=c.mirror?'scaleX(-1)':'none';
  st.zIndex=full?'0':'';st.inset='auto';st.width=full?'100vw':(c.size||30)+'vw';st.height=full?'100vh':'auto';st.aspectRatio=full?'auto':'16/9';st.objectFit=full?'contain':'cover';st.borderRadius=full?'0':'1vmin';
  if(cor){const m='2vmin';if(c.corner[0]==='t')st.top=m;else st.bottom=m;if(c.corner[1]==='l')st.left=m;else st.right=m;}else{st.top=0;st.left=0;}
  const wantV=c.layout!=='audio',wantA=!!c.audio,k=[wantV?c.video:'-',wantA?c.mic:'-',wantV,wantA].join('|');
  v.muted=!wantA;
  if(k===CAMKEY)return;stop();CAMKEY=k;
  if(!wantV&&!wantA){camReport(true,'Nothing to show: turn on the microphone sound or pick a picture layout.');return;}
  if(!navigator.mediaDevices){camReport(false,'This browser blocks camera access here.');return;}
  try{
    const cons={video:wantV?(c.video?{deviceId:{ideal:c.video}}:true):false,audio:wantA?(c.mic?{deviceId:{ideal:c.mic}}:true):false};
    CAMS=await navigator.mediaDevices.getUserMedia(cons);v.srcObject=CAMS;v.muted=!wantA;
    await v.play().catch(()=>{const h=$('#hint');if(h){h.textContent='Click this screen once to turn the sound on';h.style.opacity=1;setTimeout(()=>h.style.opacity=0,6000);}});
    const t=CAMS.getVideoTracks()[0]||CAMS.getAudioTracks()[0];camReport(true,'Running: '+(t?t.label:'device'));
  }catch(e){CAMKEY='';camReport(false,(e.name||'Error')+(e.message?': '+e.message:''));}
}
var BGKEY='';
function bgSet(m,dim){const v=$('#bgv');if(!v)return;
  if(!m){document.body.classList.remove('vbg');if(BGKEY){v.style.display='none';try{v.pause();}catch(e){}}BGKEY='';return;}
  const k=m.id+'|'+m.ext+'|'+m.size;
  if(k!==BGKEY){BGKEY=k;v.onerror=()=>{const h=$('#hint');if(h){h.textContent='The background video cannot play here. Convert it in the Media tab.';h.style.opacity=1;setTimeout(()=>h.style.opacity=0,8000);}};v.src='/media/'+m.id+'?t='+T;}
  document.body.classList.add('vbg');v.style.display='block';v.muted=true;v.play().catch(()=>{});$('#dim').style.background='rgba(0,0,0,'+dim+')';}
function hlNorm(w){return w.toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu,'');}
function hlKey(L){return L.label+'|'+L.ver+'|'+(L.page||0);}
function hlTxt(c){const n=parseInt(c.slice(1),16),r=n>>16&255,g=n>>8&255,b=n&255;return (0.299*r+0.587*g+0.114*b)>150?'#111':'#fff';}
function hlHtml(t,S,vi){const H=S.hl;if(!H||!H.w||!H.w.length||H.key!==hlKey(S.live))return esc(t);const m=new Map(H.w);let wi=0,out='',run=null,pend='';
  const fl=()=>{if(run){out+='<span class="hl" style="background:'+run.c+';color:'+hlTxt(run.c)+'">'+run.h+'</span>';run=null;}out+=pend;pend='';};
  t.split(/([\p{L}\p{N}'\u2019-]+)/u).forEach((x,i)=>{
    if(!(i%2)){if(run)pend+=esc(x);else out+=esc(x);return;}
    const c=m.get(vi+'.'+(wi++));
    if(c&&run&&run.c===c){run.h+=pend+esc(x);pend='';}                         /* next to a word of the same colour: one solid band, like a text selection */
    else if(c){fl();run={c:c,h:esc(x)};}
    else{fl();out+=esc(x);}});
  fl();return out;}
var CAPID=-1,CAPT=0;
function capSync(S){const el=$('#cap'),c=S.cap;if(!el)return;
  if(!c||!c.text||(S.now-c.t)>9){el.classList.remove('on');if(!c||!c.text)CAPID=-1;return;}
  const TKO=tkOf(S),top=((S.tr||{}).pos==='top');el.style.top=top?(TKO.on&&TKO.c.pos==='top'?'calc(var(--tkh,7vmin) + 3vmin)':'4vmin'):'auto';
  el.style.bottom=top?'auto':(TKO.on&&TKO.c.pos!=='top')?'calc(var(--tkh,7vmin) + 3vmin)':(S.live&&S.live.mode==='scripture'?'12vmin':'');
  if(c.id!==CAPID){CAPID=c.id;el.textContent=c.text;el.classList.remove('on');void el.offsetWidth;el.classList.add('on');clearTimeout(CAPT);CAPT=setTimeout(()=>el.classList.remove('on'),9000);}}
function render(S){
  const L=S.live,s=S.settings;ltSync(S);tkSync(S);capSync(S);if(LTONLY)return;
  const sk=Object.assign({},s,{media:(s.media||[]).map(m=>[m.id,m.kind,m.ext,m.size])});
  const TKO=tkOf(S),tkcls=TKO.on?(TKO.c.pos==='top'?' tkt':' tkb'):'';const k=JSON.stringify([L,sk,innerWidth,innerHeight,tkcls,TKO.h,S.hl]);if(k===key)return;key=k;camSync(L.cam);{const h=$('#pph');if(h)h.style.display='none';}
  LOWERNOW=(L.mode==='scripture'&&s.lay_scr==='lower')||(L.mode==='slide'&&!!L.slide&&!L.slide.media&&String(L.slide.deck||'').startsWith('song:')&&s.lay_sly==='lower');
  const CLRNOW=CLEAR||(OBS&&(L.mode==='blank'||L.mode==='black'||LOWERNOW));   /* one OBS address: see-through when nothing is on, or for a lower third; the theme background only for full-screen content */
  document.body.className=(L.mode==='black'?'black':'')+(CLRNOW?' clear':'')+(L.mode==='slide'&&L.slide&&L.slide.pp?' ppmode':'')+((L.mlay&&L.media&&L.mode!=='black')||(L.cam&&L.cam.on&&L.cam.layout==='full')?' mlay':'')+(LOWERNOW?' lower':'')+(LOWERNOW&&s.lw_pos==='top'?' lwtop':'')+(LOWERNOW&&s.lw_ref_pos==='above'?' refup':'')+tkcls;document.body.style.setProperty('--tkh',(TKO.h)+'vmin');document.body.style.setProperty('--lta',(s.lt&&s.lt.accent)||'#6d5dfc');document.body.style.setProperty('--lwe',(s.lw_edge==null?4:s.lw_edge)+'vmin');document.body.style.setProperty('--lwh',(s.lw_h||20)+'vh');document.body.style.setProperty('--lwo',s.lw_op==null?86:s.lw_op);
  TH=themeOf(s);applyTheme(TH,{root:document.body,dim:$('#dim'),box,txt,ref,layB:$('#thB'),layF:$('#thF')},'vmin',id=>'/media/'+id+'?t='+T);
  {const mk=f=>{let e=box.querySelector(':scope>.thlw'+(f?'.f':':not(.f)'));if(!e){e=document.createElement('div');e.className='thlw'+(f?' f':'');if(f)box.appendChild(e);else box.insertBefore(e,box.firstChild);}return e;},lb=mk(false),lf=mk(true),mu=id=>'/media/'+id+'?t='+T;
   if(LOWERNOW){thLayers(lb,(TH.lwlayers||[]).filter(i=>i.z!=='front'),mu);thLayers(lf,(TH.lwlayers||[]).filter(i=>i.z==='front'),mu);lb.style.display=lf.style.display='block';}else lb.style.display=lf.style.display='none';}
  if(LOWERNOW){document.body.style.background=CLRNOW?'transparent':'#000';$('#dim').style.background='transparent';ref.style.textAlign=s.lw_ref_align||'right';ref.style.order=s.lw_ref_pos==='above'?-1:0;ref.style.padding='';}   /* the lower third has its own reference settings; the theme's are for the full screen */
  {const BV=s.bgvideo||{},byId=id=>(s.media||[]).find(m=>m.id===id&&m.kind==='video');let vm=null,dm=TH.dim!=null?TH.dim:0.35;
   if(L.mode==='slide'&&L.slide&&!L.slide.media){const sl0=L.slide;
     if(sl0.bg&&sl0.bg.startsWith('media:'))vm=byId(sl0.bg.slice(6))||null;
     else if(!sl0.bg&&BV.id&&(String(sl0.deck||'').startsWith('song:')?BV.lyrics!==false:BV.slides!==false)){vm=byId(BV.id)||null;if(vm)dm=(BV.dim!=null?BV.dim:35)/100;}}
   else if(L.mode==='scripture'&&BV.id&&BV.scripture!==false){vm=byId(BV.id)||null;if(vm)dm=(BV.dim!=null?BV.dim:35)/100;}
   else if(L.mode==='blank'&&BV.id&&BV.idle){vm=byId(BV.id)||null;if(vm)dm=(BV.dim!=null?BV.dim:35)/100;}
   bgSet(vm,dm);}
  txt.style.whiteSpace='';
  if(L.mode==='slide'&&L.slide&&L.slide.pp){hideMedia();txt.innerHTML='';ref.textContent='';let h=$('#pph');if(!h){h=document.createElement('div');h.id='pph';h.style.cssText='position:fixed;inset:0;z-index:3';document.body.appendChild(h);}h.style.display='block';document.body.style.background='#000';$('#dim').style.background='transparent';ppRender(h,L.slide.pp,id=>'/media/'+id+'?t='+T);return;}
  {const h=$('#pph');if(h)h.style.display='none';}
  const pic=L.mode==='slide'&&L.slide&&L.slide.media;
  const mlay=!!(L.mlay&&L.media&&L.mode!=='black');
  if(pic||mlay){$('#med').classList.toggle('bgl',!pic);showMedia(pic?{id:L.slide.media,kind:L.slide.media_kind||'image',fit:'contain',loop:false,muted:true,paused:false,stamp:L.slide.id}:L.media);if(pic){txt.innerHTML='';ref.textContent='';return;}}else hideMedia();   /* a video or picture from the Media tab is a background layer: words, names and the ticker sit on top */
  if(L.mode==='slide'&&L.slide){const sl=L.slide,B=document.body;
    if(sl.bg&&sl.bg[0]==='#'){B.style.background=sl.bg;$('#dim').style.background='transparent';}
    else if(sl.bg&&sl.bg.startsWith('media:')){B.style.background='url("/media/'+sl.bg.slice(6)+'?t='+T+'") center/cover no-repeat, #000';$('#dim').style.background='rgba(0,0,0,'+(TH.dim||0.35)+')';}
    if(sl.caps)txt.style.textTransform='uppercase';if(sl.color)B.style.color=sl.color;if(sl.align)txt.style.textAlign=sl.align;if(sl.valign)box.style.alignItems={top:'flex-start',middle:'center',bottom:'flex-end'}[sl.valign];
    txt.style.whiteSpace='pre-wrap';if(sl.font)txt.style.fontFamily="'"+sl.font+"',system-ui";txt.textContent='';
    if(sl.head){const h=document.createElement('div');h.textContent=sl.head;h.style.fontSize=((sl.hsize||130)/100)+'em';h.style.marginBottom='.25em';if(sl.hfont)h.style.fontFamily="'"+sl.hfont+"',system-ui";if(sl.hcolor)h.style.color=sl.hcolor;h.style.fontWeight='700';txt.appendChild(h);}
    if(sl.text||!sl.head){const b=document.createElement('div');b.textContent=sl.text;txt.appendChild(b);}
    ref.textContent='';fit();return;}
  if(L.mode!=='scripture'){txt.innerHTML='';ref.textContent='';return;}
  const fmt=a=>a.map((v,vi)=>(s.vnums&&a.length>1?'<sup>'+v.n+'</sup>':'')+hlHtml(v.t,S,vi)).join(' ');const cmp=L.text2&&L.text2.length;
  txt.innerHTML=cmp?('<div class="vb"><div class="vt">'+esc(L.ver)+'</div>'+fmt(L.text)+'</div><div class="vb"><div class="vt">'+esc(L.ver2)+'</div>'+fmt(L.text2)+'</div>'):fmt(L.text);
  ref.textContent=L.label+(cmp?'  \u00b7 '+L.ver+' / '+L.ver2:((S.bible.versions||[]).length>1&&s.show_version!==false&&L.ver?'  \u00b7 '+L.ver:''));
  fit();
}
startPoll(render);
addEventListener('resize',()=>{key='';if(ST)render(ST);});
if(!preview)addEventListener('click',()=>{const cv=$('#cam');if(cv&&cv.srcObject&&ST&&ST.live.cam&&ST.live.cam.audio){cv.muted=false;cv.play().catch(()=>{});}if(MEDEL&&MEDEL.tagName==='VIDEO'&&ST&&ST.live.media&&!ST.live.media.muted){MEDEL.muted=false;}});
function fs(){if(window.pywebview&&pywebview.api&&pywebview.api.toggle_fullscreen){pywebview.api.toggle_fullscreen();return;}if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>{});}
if(!preview){addEventListener('dblclick',fs);addEventListener('keydown',e=>{if(e.key==='f'||e.key==='F')fs();});}
</script></body></html>"""

PAGE_STAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Stage screen</title>
<style>
html,body{margin:0;height:100%;background:#0b0d12;color:#fff;font-family:"Segoe UI",system-ui,Arial,sans-serif;overflow:hidden;cursor:none}
#w{height:100%;display:grid;grid-template-rows:auto 1fr auto;gap:2vmin;padding:3vmin;box-sizing:border-box}
#top{display:flex;align-items:flex-end;justify-content:space-between;gap:3vmin}
#tl{min-width:0}#clock{font-size:7vmin;opacity:.85;font-variant-numeric:tabular-nums;line-height:1}
#title{font-size:4.6vmin;font-weight:700;line-height:1.15;margin-top:1vmin;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:60vw}
#tr{text-align:right}#count{font-size:17vmin;font-weight:800;line-height:.9;font-variant-numeric:tabular-nums}
#count.ok{color:#5fd09a}#count.low{color:#f0c35a}#count.over{color:#ff6b61}#status{font-size:2.6vmin;opacity:.8;margin-top:1vmin}
#mid{min-height:0;display:flex;flex-direction:column;justify-content:center;border-top:.3vmin solid #232a3b;border-bottom:.3vmin solid #232a3b;padding:2vmin 0;overflow:hidden}
#ref{font-size:3.6vmin;font-weight:700;color:#f0c35a;margin-bottom:1.2vmin}
#txt{font-size:7vmin;line-height:1.22;font-weight:500;overflow:hidden}
#txt.none{opacity:.35;font-size:4vmin}
#nx{font-size:3.4vmin;opacity:.8;min-height:4vmin}#nx b{color:#9fb0ff;font-weight:600}
#msg{position:fixed;left:0;right:0;top:0;bottom:0;display:none;align-items:center;justify-content:center;text-align:center;background:#f0c35a;color:#1a1204;font-weight:800;font-size:12vmin;line-height:1.1;padding:4vmin;z-index:9}
#msg.on{display:flex}
</style></head><body><div id="w"><div id="top"><div id="tl"><div id="clock"></div><div id="title"></div></div><div id="tr"><div id="count"></div><div id="status"></div></div></div>
<div id="mid"><div id="ref"></div><div id="txt" class="none">Nothing on the screen</div></div><div id="nx"></div></div><div id="msg"></div>
<script>
__COMMON__
function fit(){const m=$('#mid'),t=$('#txt');if(t.className==='none')return;const ref=$('#ref');
  const avail=m.clientHeight-ref.offsetHeight-parseFloat(getComputedStyle(ref).marginBottom)-2*parseFloat(getComputedStyle(m).paddingTop);
  let lo=14,hi=Math.min(innerWidth,innerHeight)*0.12,best=lo;
  for(let k=0;k<12;k++){const mid=(lo+hi)/2;t.style.fontSize=mid+'px';if(t.scrollHeight<=avail){best=mid;lo=mid;}else hi=mid;}
  t.style.fontSize=best+'px';}
var LASTK='';
function draw(){
  if(!ST)return;const now=nowMs();$('#clock').textContent=fmtClock(now);const I=timerInfo(ST,now);
  const c=$('#count'),title=$('#title'),nx=$('#nx'),status=$('#status');
  let next='';
  if(!I.items.length){title.textContent='';c.textContent='';status.textContent='';}
  else if(!I.started){title.textContent='Service not started';c.textContent='';status.textContent=I.items.length+' items ready';next='First: '+I.items[0].title;}
  else if(I.finished){title.textContent='End of service';c.textContent='';status.textContent='';}
  else{title.textContent=I.cur.title;c.textContent=fmtDur(I.remaining);c.className=I.remaining<0?'over':(I.remaining<60?'low':'ok');
    status.textContent=behindText(I.behind)+'  \u00b7  ends about '+fmtHM(I.endEst);next=I.next?('Next item: '+I.next.title):'Last item';}
  const L=ST.live||{},q=ST.queue||[];let ref='',body='',k='';
  if(L.mode==='scripture'&&L.text&&L.text.length){ref=L.label||'';body=L.text.map(v=>(L.text.length>1?v.n+' ':'')+v.t).join(' ');}
  else if(L.mode==='slide'&&L.slide){ref=(L.slide.deckname||'')+(L.slide.label?' \u00b7 '+L.slide.label:'');body=L.slide.text||'';}
  else if(L.mlay&&L.media){ref='Background';body=L.media.name||'';}
  else if(L.mode==='black'){body='';}
  const t=$('#txt');k=ref+'|'+body;
  if(body){t.className='';if(k!==LASTK){t.textContent=body;$('#ref').textContent=ref;LASTK=k;requestAnimationFrame(fit);}}
  else{if(LASTK!=='none'){t.className='none';t.style.fontSize='';t.textContent=L.mode==='black'?'Screen is black':'Nothing on the screen';$('#ref').textContent='';LASTK='none';}}
  const qi=q.findIndex(x=>x.id===L.qid),nq=qi>=0?q[qi+1]:(L.mode==='scripture'?null:q[0]);
  if(nq)nx.innerHTML='<b>Next verse:</b> '+esc(nq.label)+(next?'   &nbsp;\u00b7&nbsp;   '+esc(next):'');else nx.textContent=next;
  const sm=(ST.smsg&&ST.smsg.text)||'',mb=$('#msg');if(sm){if(mb.textContent!==sm)mb.textContent=sm;mb.className='on';}else mb.className='';
}
addEventListener('resize',()=>{LASTK='';});
startPoll(()=>draw());setInterval(draw,250);
</script></body></html>"""

PAGE_REMOTE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Remote</title><meta name="color-scheme" content="light dark"><style>
:root{--bg:#f2f3f7;--card:#fff;--card2:#f1f2f6;--line:#e1e4ec;--ink:#151822;--mut:#667086;--acc:#5a44e3;--acc2:#6e5af0;--live:#e5233b;--err:#c93b3b;--ok:#13845a;--warn:#9a6700}
@media(prefers-color-scheme:dark){:root{--bg:#0b0c10;--card:#14161c;--card2:#1b1e26;--line:#262a35;--ink:#eef0f5;--mut:#98a0b3;--acc:#8a79ff;--acc2:#a99cff;--live:#ff4258;--err:#ff8f86;--ok:#5fd09a;--warn:#f0c35a}}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.4 "Segoe UI",system-ui,-apple-system,Arial,sans-serif;padding:12px max(12px,env(safe-area-inset-right)) 28px max(12px,env(safe-area-inset-left));max-width:560px;margin-inline:auto}
input,select{width:100%;padding:14px 16px;border-radius:14px;border:1px solid var(--line);background:var(--card);color:var(--ink);font:inherit;font-size:17px}
input:focus,select:focus{outline:2px solid var(--acc);outline-offset:1px}
button{font:inherit;font-weight:600;min-height:52px;padding:12px 10px;border-radius:14px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer;transition:transform .08s,background .12s}
button:active{transform:scale(.97);background:var(--card2)}
button.p{background:var(--acc);border-color:var(--acc);color:#fff;box-shadow:0 6px 16px color-mix(in srgb,var(--acc) 30%,transparent)}
button.big{font-size:19px;min-height:64px}
button.live{background:var(--live);border-color:var(--live);color:#fff}
.g{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0}.g3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin:10px 0}.g>:only-child{grid-column:1/-1}.g>span:empty{display:none}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px;margin:12px 0;box-shadow:0 1px 2px rgba(0,0,0,.05)}
#now{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px 16px;margin:0 0 12px;min-height:72px;box-shadow:0 1px 2px rgba(0,0,0,.05)}
#now b{display:block;font-size:21px;font-weight:650;margin:2px 0}small{color:var(--mut)}
.q{display:flex;gap:8px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:8px 8px 8px 14px;margin:6px 0}
.q span{flex:1;min-width:0}.q button{min-height:42px;padding:8px 14px}
#msg{color:var(--err);min-height:22px;font-size:14px}
#tm{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px;margin:12px 0;text-align:center}
#tm .c{font-size:46px;font-weight:750;font-variant-numeric:tabular-nums;letter-spacing:-1px}
details.card>summary{cursor:pointer;font-weight:650;list-style:none;display:flex;align-items:center;justify-content:space-between;min-height:30px}
details.card>summary::-webkit-details-marker{display:none}details.card>summary::after{content:"";width:8px;height:8px;border-right:2px solid var(--mut);border-bottom:2px solid var(--mut);transform:rotate(45deg);transition:transform .15s}details[open].card>summary::after{transform:rotate(-135deg)}
details.card[open]>summary{margin-bottom:6px}
button.big{white-space:nowrap;font-size:17px}h3{margin:18px 4px 6px;font-size:12.5px;font-weight:650;color:var(--mut);letter-spacing:.3px}
</style></head><body>
<div id="now"><small>On screen</small><b id="nl">Nothing</b><small id="np"></small></div>
<input id="q" placeholder="Type a scripture, e.g. heb 11:6" autocapitalize="none" autocomplete="off" enterkeyhint="go">
<select id="rver" style="display:none;margin:8px 0"></select>
<div id="sres"></div>
<div class="g"><button class="p big" id="show">Show</button><button id="add">Add to queue</button></div><div id="msg"></div>
<div class="g nv"><button class="big" id="prev">&laquo; Previous verse</button><button class="p big" id="next">Next verse &raquo;</button></div>
<div class="g"><button id="iprev">&uarr; Previous item</button><button id="inext">Next item &darr;</button></div>
<h3>Screen</h3>
<div class="g3"><button id="clear" title="Clear the words. The background stays.">Clear</button><button id="black">Black</button><button id="resume">Show again</button></div><div class="g"><button id="clearMore">Clear more &#9662;</button><button id="prevScr">&#8630; Previous scripture</button></div>
<details class="card"><summary>ProPresenter and stage</summary>
<div class="g3"><button id="ppprev">PP &laquo; Slide</button><button class="p" id="ppnext">PP Slide &raquo;</button><button id="ppclr">PP Clear</button></div>
<div class="g3"><button id="sg1">5 min left</button><button id="sg2">1 min left</button><button id="sg3">Wrap up</button></div>
<div class="g"><button id="sgh">Hide stage message</button></div></details>
<div id="tm"><small id="tt">Timer</small><div class="c" id="tc"></div><small id="ts"></small>
<div class="g" style="margin-bottom:0"><button id="tnext">Next item</button><button id="tex">+1 min</button></div></div>
<div id="queue"></div>
<script>
__COMMON__
const say=m=>$('#msg').textContent=m||'';
async function go(url,body){const r=await api(url,body);say(r.ok?'':r.error);return r;}
$('#show').onclick=async()=>{const q=$('#q').value.trim();$('#sres').innerHTML='';
  const wordy=!/\d/.test(q)&&q.split(/\s+/).length>=2;let r={ok:false,error:''};if(!wordy)r=await go('/api/show',{q});
  if(r.ok){$('#q').value='';return;}
  if(wordy||/not a Bible book|could not understand/i.test(r.error||'')){say('');const s=await api('/api/search',{q,limit:8});
    if(!s.ok){say(s.error);return;}$('#sres').innerHTML=s.results.length?s.results.map((x,i)=>`<div class="q"><span><b>${esc(x.label)}</b><br><small>${esc(x.text.slice(0,90))}\u2026</small></span><button data-i="${i}">Show</button></div>`).join(''):'<div class="q">No verse contains those words.</div>';
    $$('#sres button').forEach(b=>b.onclick=async()=>{const x=s.results[+b.dataset.i];const e=await go('/api/show',{q:x.label+(x.vid!==s.active?' '+x.ver:'')});if(e.ok){$('#q').value='';$('#sres').innerHTML='';}});}};
$('#add').onclick=async()=>{const r=await go('/api/queue/add',{q:$('#q').value});if(r.ok)$('#q').value='';};
$('#q').onkeydown=e=>{if(e.key==='Enter')$('#show').click();};
$('#next').onclick=()=>go('/api/step',{what:'next'});$('#prev').onclick=()=>go('/api/step',{what:'prev'});
$('#inext').onclick=()=>go('/api/step',{what:'item+'});$('#iprev').onclick=()=>go('/api/step',{what:'item-'});
$('#rver').onchange=e=>go('/api/bible/set',{active:e.target.value});
$('#prevScr').onclick=()=>go('/api/prevscr',{});$('#clear').onclick=()=>go('/api/display',{mode:'blank'});$('#clearMore').onclick=e=>clrMenu(e.currentTarget,l=>go('/api/clear',{layer:l}));$('#black').onclick=()=>go('/api/display',{mode:'black'});$('#resume').onclick=()=>go('/api/display',{mode:'resume'});
$('#ppprev').onclick=()=>go('/api/pp',{a:'prev'});$('#ppnext').onclick=()=>go('/api/pp',{a:'next'});$('#ppclr').onclick=()=>go('/api/pp',{a:'clear_all'});
$('#sg1').onclick=()=>go('/api/pp',{a:'stage_msg',text:'5 minutes left'});$('#sg2').onclick=()=>go('/api/pp',{a:'stage_msg',text:'1 minute left'});$('#sg3').onclick=()=>go('/api/pp',{a:'stage_msg',text:'Please wrap up'});$('#sgh').onclick=()=>go('/api/pp',{a:'stage_hide'});
$('#tnext').onclick=()=>go('/api/timer',{cmd:'next'});$('#tex').onclick=()=>go('/api/timer',{cmd:'extend',sec:60});
function draw(){if(!ST)return;const I=timerInfo(ST,nowMs());
  if(!I.items.length||!I.started||I.finished){$('#tt').textContent=I.finished?'End of service':'Timer';$('#tc').textContent='';$('#ts').textContent=I.items.length&&!I.started?'Not started':'';return;}
  $('#tt').textContent=I.cur.title;$('#tc').textContent=fmtDur(I.remaining);$('#tc').style.color=I.remaining<0?'#ff6b61':(I.remaining<60?'#f0c35a':'#5fd09a');
  $('#ts').textContent=behindText(I.behind)+(I.next?' \u00b7 next: '+I.next.title:'');}
function render(S){
  const L=S.live;$('#nl').textContent=L.mode==='scripture'?L.label:(L.mlay&&L.media&&L.mode==='blank'?'Background: '+L.media.name:(L.mode==='slide'&&L.slide?'Slide '+(L.slide.idx+1)+'/'+L.slide.n+' \u00b7 '+L.slide.deckname:(L.mode==='black'?'Black screen':'Cleared')));
  $('#np').textContent=L.mode==='scripture'&&L.pagecount>1?('part '+(L.page+1)+' of '+L.pagecount):'';
  $('#queue').innerHTML=S.queue.map(q=>`<div class="q"><span>${esc(q.label)}${q.id===L.qid?' \u25b6':''}</span><button data-s="${q.id}">Show</button><button data-r="${q.id}">\u2715</button></div>`).join('');
  $$('#queue [data-s]').forEach(b=>b.onclick=()=>go('/api/show',{qid:+b.dataset.s}));
  $$('#queue [data-r]').forEach(b=>b.onclick=()=>go('/api/queue/edit',{cmd:'remove',id:+b.dataset.r}));
  if(!S.bible.loaded)say('The Bible has not been loaded on the main computer yet.');
  const rv=$('#rver'),vs=S.bible.versions||[];rv.style.display=vs.length>1?'block':'none';if(vs.length>1)rv.innerHTML=vs.map(x=>`<option value="${esc(x.id)}" ${x.id===S.bible.active?'selected':''}>${esc(x.abbr)}</option>`).join('');
  draw();
}
startPoll(render);setInterval(draw,500);
</script></body></html>"""

ICON_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAYAAABccqhmAAA0BElEQVR42u2deZwc1XXvf+fe6p5dM9qFkARCEmhhlcAGDG8EBoOJ"
    "TQj2YMd2MGSxcXCc2AnBOM8Wcuz45cW7P7GdxCafvBDb8XgFmwBeYnkBzGKMA4MAISSQEQI00uwz3XXveX9UzUzPTHVPVXd1d3X3"
    "qc9nENPb3K6qc+79/e73nktI9LFDdXdD7doFC+y0uc9s27aj1YxljqcJdz3IbmKotQRebdkeS6AlDE4T8dKZn8c5/539MOdpA4f+"
    "bc7jHPQMF/i+hT+PA18WY7sLnIfi2u2/k6O/Z952c7jP4wjnaPZJ5umHDoNoAsz9BPotgQ+AaR8UHrcGe9R4eu8Th28ZmnPv4idq"
    "F7bPuXeTdFDymsTU3X2z3rXrZgPQ1OU4a+P7FxvLp1nLrwLxWYDdDMZKRboFpPy3Wv/CWYB51k3bSMEfMogSHvx5v0UFg38yTAgA"
    "iCb/DwCBYcHWToDwAsC7wXiQWd+jtX1497P/cTD3E7rR7SQxGVCSevueni3U23uVyQn6E43BdoZ9PZjPJtJLlNJgtrDsgtkCsMwg"
    "CzAI7H8fmr5KhW4DLvFGDHoPx3AjBr2TSw2gQjd9TAE06zxwEYkujp6fI56j2eeB817YyRtmsmNiAkgREYg0CAqWLSxnBwF6gEDf"
    "U0w/3H3g1kenP6pHe//2GkkAAHrQo3uxmScz4zkn7FiWccYvZ+AqWNOtVFMasDCcBbOxzLAgIi/YiXKDHFFu43IEf8BL6jP45/lO"
    "VQz+okYsPN83LtjuySet/80VoJQiDYBgbdYC6l5F6NWu+nbfwX9/djr2elS1EwFVN/C/biez6eknvv8sTXwtM79BUWoZs4W1GTCz"
    "YQIIrHJ69uhD51BD/rh7/hKGziUM+UO1u6Z7/hiTVmnBn6d5zH5CAAFakQMiBWuzAyD6nmX9L3sO/PuumaOC6iQCqsZQ3/vX6/G3"
    "bbzpYlj75xb2Mq3SZE0G1hpDRGCwyt/GYnr9uPV+3MFfut4vPfiToPfjDv4oer/k4A+6QZgBSyBHKceXrtjFFp996rdf+dZ0LO6g"
    "SnsElUwA1IOvq154Gn/bxpsuZss3EOFib6iUATO7BG/sVMqNGN+QX5z+8gz5k+f0x5K0eN42+ImAFVGKQACzuRdWfXw6EfRooNfO"
    "04jaSgDecN8b4py58aaTreWbCXgDiGDshPXcFNLTMZWE4K+S3i9X8IvejzX4OcQosLBJCQNYUpRSIAJb+wNrsePp5796byVlAZW9"
    "1+/5uurtvcpsO2ZHK7dN3MSK36fJaTV2zDKICdAzYyqG3rMqTn8MSUuc/oTq/fiCf+694ukBpdKK2RiAvkgubn7y4FdfrsRogMqr"
    "9T09c+aG91/ECp9Q5JzqmnEwW0NEeu51jzH4OdqNLWZfvej9ipp9kdowT7sNwFqrNKw1zxhrP7D3+a9/rdyjASrPkP/ruhdXmW3b"
    "3pHiwUUfIcJfA4CxGdcPfAof/Ekw+wTuqT+4p1zBX1K7mS0bpbRDpMHW3GJG7fv2HukdALodYJcbd6zquD+wu3uHc8f+d5vTT7hh"
    "g8q2f0vp1O8bO2EZhoOCPzbdXGGzL9F6v27NviTo/bIFP8AgIlKAtcyuVSq1jR1c3tW55YGjg3cc8EYCfYkdAUy5/GeedMPl1jq3"
    "kKLFxoy7ROQEx1QDm30C9yQU7olb74cO/jnPWbCryHGYeYKIr99zoPfLOTHLSRoBEMDow8l22/ob3w/SXwKZVmszJt7gF7hH4J4q"
    "6f2inP7onUvuvULwRgMApZRyLl/Usamjf6jvB967dihgFydgBLBDATczcDNtPXHi00ql/syYUet9s8lVOrWk9wXuEbinnHq/UPDn"
    "eyczAKNV2jHsfnPUjF198OD3RuMwB6nUlXs+yktbN/z1V7VuflPWHXGJoGd8do3rfYF7BO6pxJCf5z+nrqPSjjXmx0MmffmhQ7eO"
    "5M62VVgC7FDAdmzejPbVXed8Q6nUla4ZzRIhFRz8AvcI3FO/cE+5g9/vrZVl11XaWZem7PbFnVvu6h/8/KBvDhYlB6j4nh8AbqZt"
    "J058R6n067PusFsRvS9wj+j9xMM98Qf/LHsw66imlLXZh4bclu5SRgK6OLe/T/XhMWzdMPYVpVNXuu5olohS0fS+wD0C99Q93FOE"
    "3p//8wikLRuXKLUqTe7Zq1u3fvPQyOeyxXToCtHn+XUves0Z68c+q3XTm1x31PWH/RHNvvIFP4cKfi6D2cclwz2lm32cALiH81zm"
    "YpMW53mo0DeO2+yLN/iLa/eM5xxjsy4pfeGwHrvVW0nYo6ImgUgjgG7scHbt3+mesf6GGx2n+QPZPD2/wD1i9gncE3XIH/FeYc8T"
    "YM5mtUpv6Wo/uOjI0Dfv8IjB/Tb2BNDT06Pv6Pu82br+htcp5dxi7LiZ4faL2Sdwj8A9sev9wHbP+B/SzMZVKn1OV/uGQ0eG7ro/"
    "ShKgKAt7ztzw/hMs2QcB7mI2DJCqjt4XuEfMvtqEe0oKfi6YYS1BWcB0P/38d+4NywiocKbfFtq8eUfawtxKpBdaNjZ88JdD70fU"
    "zWWBezgBcE/xep+LuE6VgXsqqPe5Mnq/zME/SeISCCkG3XrKmrcsBDZzmPhWIYp5qF5cZdLZ4b/VuukcYyfcmcU74ib7uAwr+TgB"
    "cE/cZl8xQ/7Sa/SX1+wrRu8nYSVf+cy+EME/+biybFylUieMZEe/AOy03ehWJXkAk5V8Tlt3wwWO0l80NmP84CeBewTuEbin0nq/"
    "8Hs8U9C4pFOndrZu3PvI8J2/ng8S0oWH/j0Y3ra9hScy31WkljHbqWGFwD0C9wjcU8bg5+j3V85ZYxCf19l8wq0Do6ePANsp38Ih"
    "ld/1/7raiZ3WDIzclHKaNxmbdQFoLofZF2H+tZpmXzzBzxUN/uTq/XKYfRxR7+cPIg47suSK6/35gl8xG1bKWaac9P/16MA+ijgL"
    "sEMBO3nbiTedxGx+xWya/Eq9FO+QXyr3SOWe+lnJF9f8fgnBn/uIIXKUInvBngPf2ZVvVkAFa/8+AsDWZj+myGlhZo4/+Lkiwc9x"
    "zVAUafahLsy+YvR+5c0+rrLZV/7gjzZDQSAylj/uBf/mcBLAq+fXa7addON2Rc7vunbCgAp5BZU0+6pA9vHsCxOj2cdc2hA0Nr3P"
    "CYB74jb7krCMN0LS4mgJY/52k7Y2YxQ5Zx6/IvMWTwr06HkTwGY8xgBgjfshEFGp8+QcWu+XaPZxjPPkidb71Xb6Y0xa5dD7KFbv"
    "h+hcymX2cbTOJdS94sUZMVsm2L9Zv/7SJqCXZ8t+Nbv334mdduuJN15IKnWBa8ctBc4UCNwjcI/APdU0+wreK1OdLClm1yqdPskO"
    "Nf0+AAt067wJoHey97fuX3v7oBML3CNwj8A91YB7isSR554HYrbMiv+y2ystbgITQA96NLDTnrXhr04nUq82diKg90+23q+s2Sd6"
    "vzxmXxFJqy71fizBD4CU5SwT6ZOfXbngUu8Dpr2AOR5Alvk6pVIO+1sWFa33URt6vyJmn+j9Mpp9xcA9XD24p1x6v3ASZG8jUrre"
    "d/p4NgdAAHjbie9b4lrarUCLeWp7c6ncI5V7pHJPleGeiL1+YHQwQFmGPW3/we/t9jt/qwCgGzs0ABiDKxzVtNiyMZO1/qVyj1Tu"
    "kco9NaP3C0WHUcpJK9BbvV+9hUIKALYD1iv1SW9m2KmlPgL3CNwjcE+y4J4w54ED286K2QWzfaM3JeiZgTRZ7GPb+r9aZ8B9AKf9"
    "Tyep3CMr+aRyT2VW8kWc3w/b689xookcYsvd+1647adAj1bd3d4owCVcpFU6zbAmOPgF7hG4R+CeBMA9EYM/tw1kyNus61Lv9xdJ"
    "7drlDf/B9nJPCZDAPQL3CNyTWLinlHJjrJgtGOZ3vKnAXYYA4OzN7100nqGniGiRv+afZFsu2ZZLtuWq1kq+KHo/UrvZ387PBamT"
    "9z1/2xMKADKuOl0pZxGzseULfoF7BO4RuKeKwe/v6MVGkePAmrMBfxbAWnqVIgfszwYI3CNwj8A9yYZ7ih6xME12W+cBgOPTwq9g"
    "D/wjgXsE7hG4p2bgnmjtZoDBCmwBxlagR9O2Y97RalrbHlVKr7WctQApqdwjlXukck/S9H4cwT9FBBKDBx2iUxzT1nE8wCssGzCI"
    "INtyybZcsi1XDHAPqqz3A4PfH+VbVqQ6rIuNDthsIOW0WM4yZicAgXsE7hG4B8mGe+aPMw50r5UCmU0OEW0kKDBoevmvbMslZbpl"
    "W65Yhvzlg3si9fpzshd5/9noMNNaqJznYtf7SEDxjnLAPagzs68+9X7jmn0F30PsJYATHCZeQ2AQ8zwbhQrcI3CPwD0JhHuiBr+P"
    "+liA7SqHwcd4tT8KrP+RbblkWy7R+wk1++bT+3mAILYAaKmjGEvZWwNAsi2X6H3Zlitpej9c8HO093jVvglLHAZSJHCPwD0C99SJ"
    "3o90v5ID8DL2a4gL3CNwj8A9dWX2zdtuR+AegXsE7ql5uKfopOUI3CNwj8A9qAO4p7gRiyNwj5h9sbabBe5JqN4PbLcjcI/APQL3"
    "NIbeD3rOEbhH4B6Be+oB7onYbp6VAATuEbhH9H4twz3Rg38qAQjcI3pf4J6ah3siBr9vAorZJ3CPwD11BfeEDv4cCSBwj8A9AvfU"
    "s9mX7zw4AvcI3CNwT/2bffne4wjcI3CPmH31BfdEkZWO6H0x+wTuqS+4J8oI20my3he4R+AegXvi0/tB7XYE7hG4R+CeOtH7EYN/"
    "pgkocI/APaL36wLuKdQGnuMBCNwjcI/APXUC90QL/kATUOAegXsE7qltuCdK0nJiGToL3CNwj8A9iTb78v0dR+AegXsE7qkvuGf+"
    "luegwPWp9wXuEbOvceGeKO12BO4RuEfgnvqCe6IkLUfgHoF7BO6pd70fFQUWvS9wj8A9NQv3IEKcOQL3CNwjcE9j6P2gWHME7hG4"
    "R+Ce+oJ7EOE8OAL3CNwjer++4J4wwc9hTECBewTuEbin9uCesMFf0AQUs0/gHoF7ahPuKRRnXHgWQOAegXsE7qlHsy9fux2BewTu"
    "EbinvuCeQkN+5NsaTOAegXvE7KsPuCds8M9cDMQx954C9yQW7iHK8xwL3FMPcE/Y4J+1MYjAPfUA9xABBAYRAJp+qfV/AIZr5sYL"
    "EUMr77WKAFLe+8lPDJaD4kzgnlrS+whEgQXuqWm4RxGmgp0t4BpG1gWyhmGs/xoFaAU0pb3XLmglpPTMTzeWMDzm3XijE977rfUk"
    "llJAygFSDsHR3u9g7znLAvckDe6JssmvI3BPbZl9BIbyA95YYCwDZLJeD92UAhZ2EJYvJKxZTjhumcKxixWWdBGWdRA6OwhaA12t"
    "hGZnOniJANcAh0cY1gIDQ4yXhyxeGmA8f9ji2Rct9h2yeKHf4vCgxXjGG2GkHaA5Td7IAd7nMQvcwwnV+3lMQIF7km72EXk9PcDI"
    "ZIGxCa93b28hrD+WcPLxDk47QWHTGoW1yxWWdBKcFgK0/yHW/yDDM3+foQGAxYt8zaD9sb8f2DCAnWD0DzL2HTLoe87gkb0Gv3nG"
    "YN9BgyPDDAKjpYnQlPLfYsXsqxbcE+X+opPXXsdi9iVT7yvlBX82yxgZ95LgMYsJWzdobD9VY9sGhQ0rFVKt5AWrAeAy4ALW5twf"
    "NN3T5/xa0JfKvZRE/rBfA3DI6zYYMGOMpw9aPPy0i5/8JosHn3Dx7IsW1gJtTYR0yjsL1grcUzm4J1q78yQAMfuqCfco5d3nI+NA"
    "JmuxfBHh3M0ar9mm8aotGsuXKi8YswxkpntbyvEDCPEfzNM/IM9XQIqAlPf3j/Rb3LPbxd0PZPHT/8niuRcNUhpoayEo8pOSwD1V"
    "MfvytTsgAQjcUy29rxXgWmBojJHShNPXEa54lYNLtmkcu0J5UT3BsNlpaUBlCvZQCSEnKRAA5QBo9hr00ksWP3o4i2/8bAL3P57F"
    "WAZob/F8A2PnxrPAPeXS+4WTVk4CiKBpBO6JVe9PBv7gCKOjjfDqrRpvvdDB+ZuUF1ATDJvxZQFND+WTduTOCuiUnwyywENPZnHr"
    "jydw5/0TeOkoo6OVvERgPDtC9H75zb5897ifAETvVwPu0cobFh8dZSxoJbz+HI0/fq2DTWuV99Yxz+yb9AJq6WD2vpsigHxD8tkD"
    "BrfcNY7/3DWBF49639nR09OVAvfEA/eESlo85QG8k0XvV9Ls46lefGCU0ZwiXHFeTuBnGXZi2guoh2PSkNRNAJoIzx0w+NLd4/jK"
    "j8ZxZJjR1ebJhhlmocA9sev9oOw3IwEI3FN+s8/RjLEJYCLLuOB0jb98o4MzNmkgyzDjuVN+9XdMjgp0EwHNwBN7DT75zVF8954J"
    "KPKmNV3DBRc1CdxTYtLiObMA72SBe8of/Mrn748MM9atVLjhKgdXnOtN1Jux+g78vImgxZtS/PFDGXz0K6N4eE8WXW0eWDRXFgjc"
    "U3K7g9DxLTMkgMA95TD7HM0YnfBu+qsv1njfGxws7CLwME/N9zfiYdlfe9BGGBtj/ONtY/jcd8aQyXpGoWtQ+rRqA8I9hYb8s1+R"
    "kwAE7olb7xMBmhj9w8C6lYSPXuOge5sCxgCTBbSGHD41qBWAdoWH+zK48UsjePCpLBZ3UM4iJoF74g5+ANDLFm67Od4hv8A90zAP"
    "48gw48rzNP7lL9LYdDzBDAHEjdvrB8sj7yzaMcbK5Ro95zdheIzxi74stPYXLrGYfaXq/aAHVfx6v9rBz3lPTKWCXyvGeMZbdvuR"
    "a1L4/HtSWNQKmBGv1yeSoMfcpQjQ2ksCzQR87J0d+Kc/X4DmFDA8znB0iPsrp9MLvyKOE2D2cZ7WlDf4g4uCCtxTst4fGAFWLiJ8"
    "7noHrzxFwQ6xd4OrSf5SAj7fKVXKW9ZsBw3ecEETthyn8M7PDOHR/S4WdUz6AgL3xBH8M0cAXC69X1rwc77fuFrBn78XchSjfwg4"
    "bS3hWx9y8MrNBDMwPe8/9TaWn8Af/9xMJkt3wGLjagffvbkTrzkjjcODftGSsur9uM0+zs9Qx2T2cf6hz7yjJjWz149p6FzSkD9u"
    "s68yZJ+jGYeHgYvPUPjPD6SwajHBDIvRV8rh+JKgq1nhP27sxFsvbMbhIesnAZ5x05dF73OYIX+cZB+jHE5//pZPVQQSuKdUuOfl"
    "AeCq/6Xw6escaAPY8ZwhvxwlGYQ26xUg+dy7O7C0nfDJ20axtIPgWoF7og75Z7fcEbintJV8jgZeHvSC/7Pv8og+a8Xlj32WgAEz"
    "wvjQNW0gYnzi26NYskDBZYF7otyvPP/24AL3hA5+5Qf/+QqfvU4DWQBGgr8cBxGg/CTwwbe3gwF84jujWNKhYKzAPcW22xG4pzjE"
    "1FHA4WHgqvNygt/OMvvkiH2qUDFghhkfurodYOBTt41iUTvlWVHYmHBPlJar+jH7ihnyFxn8GugfBi4+XeEzs4NfjvKPBODLgbe3"
    "45oLm3F4aJITKCfcU+3g55LMvnwx6IjZF714x8AocMY6whevVyDDYOMv5JGev7IjgRHGJ97RgZcGLO54KONzAvVZuScOvR9Yfi7y"
    "VNksvc9RacCKwT35pnUKfePC7VbkleE+ZiHwT+/WaGsCONs4q/iS6Akow/ji9Qtw2loHQ6N2DifAocw+ToDZV/ngz48CC9wzd9XU"
    "ZFVtAj5/ncbq5YAZF8Ov2knAZoH2VsKX37MAXR0KGXdaijUq3BMq+CdXYgrcE75S79ER4EM9CmdtIbhDOfP88lO1H0WAGWWcsFrj"
    "U9d2YDTjYdeNDPfMm7Q47wigXhfzFB/87Ov+/mGg51zCtZcSzDDD0RJ9SfnRmuEOWlz2qib82WUtODxs/etT2cU81Tb7Qv0dDkKB"
    "a1rvl8Ps4xkQymgGWHcM8NG3KXCmoG6So0qHVoAZsfibN7Xh3I0pDI7mrBuokN6PbQViZL1fXPDnjAAqCffErffjN/tm/2Ys4x/e"
    "ptDV6WlOkgU9ifshAGSAlCZ86toOtDZ5KwepHHoftan3g2xRVVmzLwl6n0O325vvZ/zRhQrnnkHeen7p/hN7KOVtV7ZxvYMbf68N"
    "AyPsL8YqVjcjotlXOb0fKfgLgHeObMsVfGIUeZtwrl8BvPdygh1lmeuvlSQwxHjHJS24/YFxPPh0Fu3NFLA/YW1V7olD7wc9rBq5"
    "ck+hGQoCYzwD/M2VCp1dALtSxwM1AgnBAk4K+PCb2qEpaIuB2qvcE4feD4pNNSf0GgzuCfpNE2NgFHj1qYTfeSXBDsvQv/YMQcZZ"
    "J6fwlvObcXTEW7vREHBPAb0fdMc7jbotV/5kybAMNKeBG3+X5s9/ciQWEuIJxl9d3obv/yqDkQnrjQYStC1XpfV+IN/SyHDPnG/B"
    "PMX6v/FswiknehVplBKbvdZ+FDFshrHyWI13XNQ8c1qwzuGeKElLcQPCPYHt5uka9QtagXdeROCM1PCrdUqQRy2u3d6CNUsVxuf4"
    "OPUJ90RJWgpoPLhn9pB/8gGtgMFR4IqzCOvWADwhC31q3RC0GWDRUoVrt7dgeIxn1hOsU7gnikmpGhXuCarRNt37e66/2P6oi2lB"
    "HuecUQDnr9tQJ3BPlE5RNRrcky/4tQKGxoCLToXX+48zlO8LyE/t/hA8L2DREsIbz/Z2HNJU33BPlKSl6rlyT369z4HJP6UZV5/v"
    "bUwhpn+dzQhkgKvPa8bCdkLW1l7lnnIEP+ZFgesM7sl3YRQBIxOMM9YSXrGBgHHM7SXkqO2qwhOME1Y7uODk9LQXUKdwT5QRi2oU"
    "uAecPysTMTIucOUrANWEaWxUnPS6+Zkc9L35nGZ/MVf9wj1hY4M5cC1AfcI9+d5DALIGWNEFXHoqgAkW579OzUCMM7o3pXDiSoV9"
    "Lxo0pShg6/H61ftzB9cBKHA9wj0F6/wpYGQcOPdEYPlSWe5bt8uFGTAu0NJBuOTUJoxOzK7iXD9wT9jgz2sC1hvcE2a0cMmpBKYC"
    "+UKO+gADXODS09JoSude6/qCe8IGf6AJWG9wT6HPIwAZ16vye95JAGUE/GkEM3Dr2hROWulgLOMhw/UG9wS2m+cSjkCOB5A8vR8P"
    "3FPQAVXA6DiwfQtjyULAjvlaUUYBdTsAMBZoaiecd5KDR/Zn0dYUzgeoDb1fIPjzvEclV++XDveESVqGGds3UcEJUTnq7GDg1ZvT"
    "cHRwrYDaNfs4D99UYGfrWq/cE1Xvzwh+y+hoBs483tOGBOn9G0EGYAI4fY2D5Z0Kg6NerQCOfX4/br2PkvV+oAler3BPYU7b034T"
    "WeD4pcD65QAysrdfwywQchlLF2lsOdbBeJY92VdHcE/Y4Pc9gOj102tR789uNxEw4QInrwJSLQw7Ctnlp1EUAHt3/ta1Du7+zUTg"
    "mq+KwD0V1vtB73HqEe4J024CYBk4bbX3i2Vvrzk5GsMDgAXOWONAz/IB6gHuiZIwnPLrfVRtfr9Q0rIMNKeATSsBGFn522iLg+AC"
    "J63Q6GwhuP6+AqXCPUnX+8GzAHUK9xSaoSAArgEWtjFOWOrdDDL/32gJgLFqkcYxXQqZyQxQJ3BPlDhzkgf3RB3yhzBwAm6ArGEs"
    "7wQWtzHghjhXctSVEcgWaGomrF6isfugQUuavd2fy7QNdz64p5J6P6jlqhYr90SitQITACNrgOMWA06zJwdkANBYh/WNwPXLNVzL"
    "3hZiiazcE3fwz5yhcJKt90s3+4KeJQDGAMct8lKgtTIDgEacCQCwdoluCLMvX7udeoN7Qp1M/3+PXSSB0Og7CB3bpaBVeM6+Vs2+"
    "fC13Eqn3i4B7QrV78h/yevwlHQxYGf43rg4AlnUQ0g5y1gOUR+/HUm6syOAvlLSceoJ7wgT/5J9wFGNZm3cTyM4/DToCMMCCFkKT"
    "Q2CuzcU8JY1YeMZioMov5ilv8HNekssyoykFdPoJQBDgRpUAjMWtCh0t3irB4Psg2Yt5isaReWoxUP3APWEXNbE/FSgbfqLhaUBH"
    "+XUCGkDvB8WaU5tmX8ikFTStQ/4GIM1AVxN7G4CwKIBGjH9YbxPYjmbCi4MWaU1T90H8cE/19X7QU069wD0ouHhj+p00uQeA8lBg"
    "kg2AGpcGBJB2gHSKZpQHq3W4J2zwBySA+jL7CrWbAWQtYFhAoEYdAfhEMKydXAtQq2Zf+CH/HCbmpDV/wPUA90QNfk2MVYuCSoDF"
    "eEHDkCiRLmiEqc642z3PNBkV20mw9y6KfgYD7hAqagnvgX6DiUJ7BtYY3IMIi5qceoN7wgQRwev5nzoU4oJyKQEUfUhWcrLlOAKf"
    "IwX/TNeZ8nwqz0kXQTvz0IxUMPM9pAgqcNUWzVq/z2DLsDa3T8/f9rSTfwagXsy+fO126gXuiRpEBKAlVeCCcsxBFKLn5yJvgnlP"
    "byzBH+Y2LCSkKM95oEKrNrzRmvIWrY6OjmF0fGLOnD3P+kwiQjqdQltbC4gUjDV+YgluueX6N/vytdupN70fJWkF0V+lBz9XZdgf"
    "z5C/2J4/6rA/fO+ptcLI6DistTj1tBPxirNPwYoVi2FMrnEzfQKUUjjSP4AH7n8Uv3qoD67ror29DcaYhoF7ECGqnKRX7il9yB8x"
    "aVU8+Itpd9zBz5E1f1H3CkcLIq01hoaGsW79anzkY+/BRa85GyrCqq377n0E//v9n8ED9z+Grq6OnCRQP4t5Sgl+gEEnrXkb17Pe"
    "j9Rujn5BKx/8cZt90WtCFmv2RRk6a60wNDSCM7ZuxNe+8XEsWbrQG64bM+/uTUTeSICIMDY2gWv/4AP4r+//HF1d7XDnjAQaR+8H"
    "zwKsfhvXOtxTcruL7PXnDX6OeehcUO/HkLTKFvwc2ima1PDGGLS0NOGHu76E49ceC9d14TgOohyua+A4GkePDuHC86/BgecOoak5"
    "BTtH9DeG3g96TlVrW67I5cY4uFx5tYKf59sQpWi9X+3g57IFf9jtrbQmDA4M4Q//5MpwwZ8PcnE0XNdFV1cH/uJ9V2NkdCxAQlRv"
    "W67KB//cNqgkV+6ZD+4pOWnVhdnHEZNW3GYfx2L25T5ujEVrWwsuee2rwMwgUoU/nrwSXwjcFlyDmXHhxWdj+fJFyGSyOXN+tVO5"
    "pxi9HyZpqWpuy1XMSr7KmX1cBrOv2k4/z3PTF7Oddb5TV1zRSyJCNutiyZIurD3hWBDlm/v34ti4QHYCyJMjQEQgIqxYsRjHHLMM"
    "2YzrF4BN+kq+YvR+9KTl1KTZR97ccGAmny/4p4iT8O+hWaeX8tGNARwM5VzOuU+HD/yZ7402I8NBs+1c3jLwxfaeRN7a/FQqldfx"
    "Z/Yu/ZOPALfdArhZ4JLfB844f/q5IKbASTnQjoLjKFhLJU8jT50l9qEj5sSaffne49Qa3KOUgjUWg0MjvqNro2mhIpz+Usi+UuAe"
    "5rB/P2IQ89z0EHylGAhMd/E4/YGAFhEyWdfvQfNXdXazwG3/Chw6AGgH+O4twIZTgfbOfEmAceTIUbx8pB+to82whsPf4/O0WWuN"
    "trYWOCkHxrVF+TLlNvsQemuwBMM9WisMD4+hpaUZF11yFjZvXodUKu3rxHk+OTQim2/hCM+/siRiHxp2mo9KpvsCHqT5bsZ8bB9H"
    "m0GLeL6JANdYtLY2o7m5aSopzO79M+PAxBjQ1AIo7UmB4QEvAQSt+lNK4frrr8aLh44gldJ5kemw59tbv0Aw1sUTT+zBz376IPr7"
    "j2LBgvYA6KiycA8izKg5tQL3aK0wODiCM8/ago/+/XXYsmUttJOfNJUDdVK2J3+iIOUrL/8moQKMkFIK7/zTN6AcywrZAnufPoCb"
    "bvok7vj+j9DVtQDG2KrBPVGm051agHuU8nr+M8/ajFu/thPtbc0YGrDTOj7B1Tyk0Ehxh1LAgkW6cLm2iCd38IiBcePvLAiE1atX"
    "4T+++gm8/Q9uwO23/QidnZPkYRL0/txY4/wFQZIF93g1/C1aWpvwd3//HrS3NWNwwMBJaYmSBijYEeehtfZivwyfPTpi0Nyq8Q8f"
    "/yAeevB/0N8/ECA1qqv3EeApKSQc7lFKYWRkFOeccwq2bFmFoSErwS9H4g7taIyNGBy7uhOvfe0FGBkZyT+LUWa4J2zw560HkKTK"
    "PVCAcV1sOXk9lMOYFwSXQ45qjVqUN3Nx8iknJVLvB32Kk+TKPbNNHDnkQA3UGtNaBc6eVFvvB73HSfxKPmYorfHkE/vAhqSIvxzJ"
    "jX0LkCLs3v007Iyp6crCPYWG/IEocKlwD4dcxFLMSj5rGW1tLbjnF4/gmWcOo7VVBUyxyCFHdQ9rLdJNCv0vjeOuO3+CtrYWGGML"
    "Y9Rc3eD3NwZJduUeDwvVOHJkEDd/8B/x5X/7IJqbFcbGjAwG6n4WIF6z1xjrEYAx3zfMQDqt0dYJ3PSuT2HPnn3o6lpQuPZARfR+"
    "FBQ4wZV7jDFYsKAVd915L97xRx/DRz92HVauWtTYk+wk3zHqsaBTxf+57I2j+18axk3v+ixuueVr6OzsSEDwh3uPUyuVe4yx6Oxq"
    "x399/+d4+Fe78ZpLXoFNm9chnU7Ns7FjWG6Ey4P5cGl/iyuOGnHJraT8g775HySCtRbNzWlc2XMhmppSBRddkm8LMedfEjwpJb/7"
    "7f9G/5FBOFrP2AgkMPPMe095TLLrunjqyb24686fYc+eZzwAyNrEmX35Ps9BDVXuMa7FggVtONo/gH/90u1TF6E01jpfsQYKQTTM"
    "0/ZyFO/gmJaUorR6faHbHTEBEgGZTBZLli7EpZedjaamTn+tB80AhFJpbw2Am/EWAykHaGkLurTee601uHnHp/Fo3x60NTfDGjtX"
    "bs5Y9hnivqTpW6e1rRmdXQvyrAOoLNwTpbNwyr+SL6ZyYzwtB5yUg4WLFhRYk0151sFTpPX7JZVFL3H9friVfHG1e771+yW0myNe"
    "c78eQNfCzhmLgGa77akm4JI3e6sAjQtc3AN0Li60HBjo7OzAos4utLY2wQb00lzEdnWTt5sxJsbgL4/eL7oeQOxwT4nFO5g5sMyz"
    "lOkust0cY9HLInv+6V2bvXqAxjV5Xz256OeM84H1p3gJoGvJfAgxwRgLY1wYo+fUBeQEVeotl94PardT+2W6k1Cpt8xlukMuZY5c"
    "eyCG9ftxBv/0rI+D/v4BHHjuBXR1dcyQALMvYUfXzGXCwZeacfjwUbx46OU5fH41t+WqtN4PekZV3uyLUG6sHMHPXIYy3Tzjn+qU"
    "6a528HNRwR/Ucm/p9xB+/MP7fP2evzDI5OXMF/zGWBARfv7TB/H88y8inU5HrNzDCajcwwg+xaXXGlTVgHtC6X2OXvSyPGW6w1fq"
    "ZRRXP646ZbpjqngbopJT1KRljEFHRxv+5Z978fLLR/zqviZ/XYACwa+1wsREBp/+5P9DU1M6lrJdyYZ7uKA3w/MVBS3N7KvHMt1J"
    "qNTLVdmWK1LS4viGzsyMpqY0ntt3EO/645uRyWThOBrGWLiumTLc8v1MvkZrb3OQv/zz/4OHH3oM7e2tMNZWrUx3ntKhFTH78hnK"
    "Ks5KvbVXpjuBlXrLVaab4zX7OP/QJ5akZVyDzq4O3H3XPbj8sj/FI7/eDa0VHEdD68I/k6/Zs+dZvLnnvfi3f/02Fi7qRNY1Jer9"
    "6pTtKnivlBD8AIM2rHoTV31nHtmWK1HbcpXL7AvtU+TcC1prDA2OoLWtGed3n4nzu8/EwoULwNYGjv2JCMNDI7jnnofxk//+JfoP"
    "D6Czsx2usTVQqTdus48LzML6VZjXr3oTA7Itl2zLVU69X0zwT/+itLcAbHhoFK7rghQV/ltsoZVGW3sLUqlUjn9QG5V6EUM16DDB"
    "D4StClxmuKd2d+Ypx7ZcSIDeR8X0fphtuTwnH+jsap9y/guXFvdeY6z1g7/y23BXE+6JApA5SYF7anNbLoF7YklaIXbmYUaBctvl"
    "2JarFuGewnof85OAAvcI3JO84I9/G+56hXuiBX9hFLiWzL4y6v3GNvsqr/fLH/zJ2Zar0no/3NZgHPPQOZFmXxL0PhIwv4+Kzu9H"
    "D/4i2s31aPbFo/fn3xpMzL4E6/06MftK7vXj1vtIwPw+Yp/fn3ffyTkSoG7MvgTq/XKZfTGu4Re9X99mX76/6AjcI3q/snBPo+n9"
    "ysM9UZKWI3CPwD3JMPtE75fT7MvXbkf0frmDX+Ce2IbOVdb7tQL3RElajsA9AvckU+8L3BO33s87CyBwj8A9YvbVD9wTJWkpBh32"
    "i2XOuoJSuUcq94QsglH14K//yj15Aq7kEYsD0DjN+FMC9wjcI3BPLcM9Ue4VBbZHvHXVzJUy+6RyT31U7gn+szGWG5PKPUF18uII"
    "fj8E+YgC6Pk8e7lI5R6p3FMhvc95ToFU7oky5A+dtJgZIDDokAPY5wgqz6kRuEfgHoF7ag3uCRNnRABbft5h0L7g3RIF7hG4R/R+"
    "LcI9ITpZ9jc0esZRZB9n2FkVggXuEbhH4J76Mfs48BJaot0OgfcYayeIVBNgZ2ygJ3CPwD0C99Qe3BMi+BUxA9Y+rtT4wr1EfGh2"
    "gdXw8/t1bvZxuODnYlbyFdyQsx5X8sVt9hWj90sPfk5U8M8zo8aBZ4YszIgh3q2eOHzLEMC7iRQAtgL3CNwjcE9twz35PKXJrXWJ"
    "CAR6ZnCw+VnlmQH0AEHBgli25WrsbbmKN/sq4/TX07ZcUUbYpQZ/zudZgMBMDwMPZR0AsMAvwAxiVoWZANH7UrlHKvdUcsgfh9kX"
    "+B7CzwHf+ed06lfWukMEpQpHq8A9AvcI3JNIuCd08JPDbC0T3+cngB3qmWe+dohhH5z0ASpj9iVQ73O4GzG+sl2VM/saT+9X2+yr"
    "sN7nfN9+xvssgcDgp44ebXocAFQ3fqL8IcHt3poA4mSafbWt96tt9oner7TZlwS9P+fFFkQMtncCD2WBbkftwnaPAnLV3WyzBoCu"
    "zmKeapN95V3ME1vSqqDZV6uLeVCRxTxxm33F6P0owQ9/xM9EoDu8X5exAnZaAPT0oZMft0T3EzkEsEm+2Rf3Sr4Yk1at6X2Ocegc"
    "C9wT90q+JOh9jtjumMy+3N4fpNja/akW/QvvsV7r47/dGthpCfhPIhK4R+AegXtqC+4Jc50skQIr+tahQ78ZAbodAOwngF0GADTp"
    "b1ibHQKUnhsiAvcI3CNwT0LhnhDXiTSzNZbpVj/mZywAYqBHP3Wg97cAblfKmUkFCtwjcI/APQmGe+a7v9gQKQL43oGB//mVH/ez"
    "VwBO/aEvMFtmb8WwVO6Ryj1Suad6lXuKNfsCniMw8+d9ya+mH51x7FDATl57zBU/J6XPZc4agLRsyyXbcsm2XJWr1Fui2Tf7AUsg"
    "YthnOgZGtuzH/oncF84aAfQRACbYjxMJ3CNwj8A9NQD3zPN5zCBFAH1uP/aPe4b/9AsDwnyHAvpo7crMfUT6TGbXGwVI5R6p3COV"
    "eypduafUdlsQyFo+oFNmy+HDTwzPfvFcDwB9BPQaxfQRmhwGCNwjcI/APUmFewq1mwFFSvHHDx9+Ymh2759nBAAAPRrotWuPueLH"
    "itR2m88LkMo9UrlH9H45K/eUYlJaApFlfvLo4MjpwP5MUJZTBb+FxY0MdoN2DhK4R+AegXuqDfcUajczQMTW3gTsHwd6Agk/HfwR"
    "fQz06KMj3zqwsP3EFUqlX8lsjM8SS5numtb79VimOwl6H1WY388b/IbgaMv2joGhxz/oj+hN0OupwF9RwA5sXtXXNWayvybCKssu"
    "A6RkWy7Zlku25UqU2Zfbcn+QS6MGOH1w8LG9fpzbPEGe97BAH/Ud6O0Hu+8FETHICtwjcI/APYkz+3KayYZIKzDvGBx87GmgR+UL"
    "/gISYJYUGP7OY53tG47TKr2N2bjTiUPgHoF7xOyrAtwT1O/7yK/jWGt+dHSo712Fhv5hJEDOa3bQ+kW/bM82pe5XpE9idm3+0YPo"
    "fdmWS7blqpzen3qJ9Tf8epkVn3X06OPPFhr6h5EAOS3ooz39dw4y+C1gHi9c/E4q90jlHqncU369P6eHtUREzPYPjx59fP98Q/+Q"
    "EiBXCnQ7A8M/+O3CBScdVMq5gtm6gdWDKgL3yLZcsi1XbW/LVYreD2ivS+Q4xpqdA0O7/9lb63+HCRPZIRMAAOy3QLdzdOjuhzrb"
    "NyxQKn0es5ud8RkC9wjcI3BP+fX+nODXDlvzjaNDj1/v6f5wwR8xAQDAft8U/PZdne0bTlEqdTJb1wWRql7xDiSgeIeYfbWh9yto"
    "9jFHOgMR9f6M4LdsftEy1PqGYRw03mg9/BExAQBAHwBQS8eG2zXjHKWcddaTA0rgHjH74tX7AvcUDn7lgPkxx6XXHcr+5gjm39Wn"
    "KBMwoKU7cPDg90bH7Njlhs0vlUo5ALLzG09SuUcq90jlnhLNvqngZ9i9cLKXvDTa90JulZ8yjwAAYBcDPXpk5PaJBU1r7oDW5yul"
    "13iMQDhSULblkm25GnZbrqLNvtzg56fJ0OX9A0/s9ePYFhPJCkUfvQbYoZ47/MPnR93BV1s2P9aqyR8JyLZcsi2XbMtVyoglz8Y+"
    "U8N+0tnu/uG+Ps/0gyk2ijVKOryRwOjoHRPNbcd90wFt1iq9xRsJMAWBRgL3iN4XuCeq3p8MfscB888oa363f+jJ58OQfpif8ovl"
    "mNQfdNyK139aKXqPtVlfGE5LAqncI4t5pHJPiHbz7A09ACKtYG1v69Dg2w/gwJjfeZtSA1fHlAB4MpkMDD/5X51t618E0SW+Vsm/"
    "dkD0vsA9AvcU0vsGIE2kCMw39w/1vXsQg26xhl/MHkC+b9ej97/w/S9Y0IXM9JQ3Q2ANYFm25ZJtuRp0W66owc++3tcAvUDGXtE/"
    "2LfTj1eKK/jjHAFgNjY8OPyDfW0LNn+FrLtKKX2at1DBGjApgXsE7hG4J+/8vgFIESkFy3dZ5V55ZOiJ+zy8d7+JO1oJZTumDYrj"
    "ll92DQh/R6SPsTZjC48+BO4RuKchzT4LMBNpzWwHQfjwkYG+T8yOpRpKAJOf36OAXrN68UUrdarpowy+xjufrvGenzkikMo9YvY1"
    "SOWenGW8zN5wH2DGbcrSjYeHH92d00naMgZoJY7pDLZm2eteDTJ/q5Q6h9nCrzVIAJTAPQL3NBDcY72rpzQRAWwfBeHD/QN9vd4L"
    "uh1gl4vy99AVO6ZGAwDouOWXvR2E9xHRKcwW1isyMjltSFK5Ryr31GnlHgMwCEqDFJjNPmL6TMfQ8Be9nXvK3+tXKwHMGQ2sX39p"
    "U3YIb7Wg6xXRVgCw7AKA629drgTuEbintvU+g71hvgWTQ77iZeaniPkL7IzfcuTI3gFMm/IGle2Vq3XkGhs71Opl970eiv4EzJco"
    "pR1mA2bDABkvGRCBmQTuEbinBvS+T1+zXzqPFEGBPaZnF6D+uW2w7dsHcN9Y7kY8UVfy1XgCmCMLAACrl1+yBaA3M9nfU1BbiBTY"
    "GjCbySkS5smEMJ9UELhH4B5UpHgHzyz1S9rzt8lPA3YviL5L4K/1D/bdP3sHrmoEflISwKxEsJmBnXbSBDl+Rdu51prXMuxrAT5F"
    "qZTyUqv1s6nlnDW+5H8dPzFI5R7R+7EHP89a/0yTHRHlWFfMBgx+HMDdYOfOdAt+dujQb0ZmdXpVDfykJQDM3J34J2qWA0rHrbho"
    "ozX0Cig6j5m3AryOCJ0zbQIGMwf6JzLkr/f5/UoN+QlEuW9nMHiYgL0M+jVgf86kfnn06KbHZs7d92iglytl7tVwApg9KniRAqZD"
    "aMWKy9Y4JrORCRuJeSMTnUCwqwFaAvCS3O9Wnp4/CWZfPZJ9XKBp1Sb7+AgDLxLjAIP2gXg3LPU5ZJ98aXDpvrn3abcDLOOk9PZB"
    "x/8HZng2nxeJ/QQAAAAASUVORK5CYII="
)
SPLASH_DONE = [False]                                                      # the opening logo is shown once each time the app starts
SPLASH_HTML = r"""<div id="splash" aria-label="Sunday Control"><style>
#splash{position:fixed;inset:0;z-index:99999;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:0;background:radial-gradient(ellipse at 50% 42%,#231a5c 0%,#120f2e 55%,#0a091a 100%);color:#f2eeff;font-family:"Segoe UI",system-ui,sans-serif;cursor:pointer;transition:opacity .6s ease}
#splash.out{opacity:0;pointer-events:none}
#splash .spmark{width:min(34vh,260px);height:min(34vh,260px);filter:drop-shadow(0 18px 40px rgba(0,0,0,.45));animation:spIn .7s ease-out both}
#splash h1{margin:30px 0 0;font-size:clamp(26px,4.4vh,40px);font-weight:650;letter-spacing:.01em;animation:spUp .8s ease-out 1.5s both}
#splash p{margin:8px 0 0;font-size:clamp(13px,1.9vh,16px);color:#b9b2e0;animation:spUp .8s ease-out 1.8s both}
#splash .spbar{position:absolute;left:50%;bottom:9vh;width:min(300px,56vw);height:6px;margin-left:calc(min(300px,56vw)/-2);background:rgba(255,255,255,.14);border-radius:6px}
#splash .spbar i{display:block;height:100%;width:100%;border-radius:6px;background:linear-gradient(90deg,#ffdc7a,#ff7a3a);transform-origin:left;animation:spFill 5s linear both}
#splash .spbar b{position:absolute;top:50%;left:0;width:20px;height:34px;margin-top:-17px;border-radius:8px;background:#fff;box-shadow:0 3px 10px rgba(0,0,0,.4);animation:spKnob 5s linear both}
#splash .spbar b::after{content:"";position:absolute;left:8px;top:7px;width:4px;height:20px;border-radius:2px;background:#7c5cff}
#splash small{position:absolute;bottom:5vh;font-size:12px;color:#8a83b8}
@keyframes spIn{from{opacity:0;transform:scale(.94)}to{opacity:1;transform:none}}
@keyframes spUp{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes spFill{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes spKnob{from{left:0}to{left:calc(100% - 20px)}}
@media (prefers-reduced-motion:reduce){#splash *{animation-duration:.01s!important;animation-delay:0s!important}#splash .spbar i,#splash .spbar b{animation-duration:5s!important}}
</style>
<svg class="spmark" viewBox="0 0 1024 1024" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><defs><linearGradient id="spt" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#34277a"/><stop offset="1" stop-color="#0f0d24"/></linearGradient><linearGradient id="sps" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffdc7a"/><stop offset="1" stop-color="#ff7a3a"/></linearGradient><clipPath id="spc"><rect x="0" y="0" width="1024" height="666"/></clipPath></defs>
<rect width="1024" height="1024" rx="230" fill="url(#spt)"/><g><path class="spsun" d="M252 620a260 260 0 0 1 520 0z" fill="url(#sps)"/></g>
<rect x="170" y="670" width="684" height="44" rx="22" fill="#f2eeff"/><g class="spknob"><rect x="668" y="634" width="80" height="116" rx="26" fill="#fff"/><rect x="700" y="660" width="16" height="64" rx="8" fill="#7c5cff"/></g></svg>
<h1>Sunday Control</h1><p>Scripture, lyrics and screens for your service</p>
<div class="spbar"><i></i><b></b></div><small>Click anywhere to skip</small>
<script>(function(){const e=document.getElementById('splash');let done=false;function close(){if(done)return;done=true;e.classList.add('out');setTimeout(()=>e.remove(),700);}
e.addEventListener('click',close);addEventListener('keydown',close,{once:true});setTimeout(close,5000);})();</script></div>
"""

PAGE_CONTROL = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sunday Control</title><link rel="icon" href="data:image/svg+xml,%3Csvg viewBox=%220 0 1024 1024%22 xmlns=%22http://www.w3.org/2000/svg%22 aria-hidden=%22true%22%3E%3Cdefs%3E%3ClinearGradient id=%22fvt%22 x1=%220%22 y1=%220%22 x2=%221%22 y2=%221%22%3E%3Cstop offset=%220%22 stop-color=%22%2334277a%22/%3E%3Cstop offset=%221%22 stop-color=%22%230f0d24%22/%3E%3C/linearGradient%3E%3ClinearGradient id=%22fvs%22 x1=%220%22 y1=%220%22 x2=%220%22 y2=%221%22%3E%3Cstop offset=%220%22 stop-color=%22%23ffdc7a%22/%3E%3Cstop offset=%221%22 stop-color=%22%23ff7a3a%22/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width=%221024%22 height=%221024%22 rx=%22230%22 fill=%22url%28%23fvt%29%22/%3E%3Cpath d=%22M252 620a260 260 0 0 1 520 0z%22 fill=%22url%28%23fvs%29%22/%3E%3Crect x=%22170%22 y=%22670%22 width=%22684%22 height=%2244%22 rx=%2222%22 fill=%22%23f2eeff%22/%3E%3Crect x=%22668%22 y=%22634%22 width=%2280%22 height=%22116%22 rx=%2226%22 fill=%22%23fff%22/%3E%3Crect x=%22700%22 y=%22660%22 width=%2216%22 height=%2264%22 rx=%228%22 fill=%22%237c5cff%22/%3E%3C/svg%3E"><style>
:root{--bg:#0d1017;--panel:#151a24;--panel2:#1b2130;--line:#262d3d;--ink:#e9ecf3;--mut:#8c96aa;--acc:#7c5cff;--acc2:#a28dff;--ok:#3ddc97;--warn:#f5c04a;--err:#ff6b6b;--live:#ff3b4e;--shadow:0 6px 22px rgba(0,0,0,.35)}
html.light{--bg:#eef0f5;--panel:#fff;--panel2:#f4f5f9;--line:#dcdfe8;--ink:#1d2230;--mut:#6a7388;--acc:#5b3fd4;--acc2:#6d52e0;--ok:#16895a;--warn:#a06a00;--err:#c93b3b;--shadow:0 6px 18px rgba(30,40,70,.12)}
*{box-sizing:border-box}html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 "Segoe UI",system-ui,-apple-system,Arial,sans-serif}
button{font:inherit;color:inherit;cursor:pointer}
.app{display:grid;grid-template-rows:auto auto 1fr;height:100vh;overflow:hidden}
.shell{display:grid;grid-template-columns:minmax(0,1fr) 12px var(--sb,400px);min-height:0;padding:0}.views{min-height:0;overflow:hidden;position:relative}
#liveSide{min-height:0;padding:12px 12px 12px 0;display:flex;flex-direction:column;overflow:auto}#liveSide>.panel{flex:none}
.top{display:flex;align-items:center;gap:14px;padding:9px 16px;background:var(--panel);border-bottom:1px solid var(--line);flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:9px;font-weight:700;font-size:16px;letter-spacing:.2px}
.logo{width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,var(--acc),#b07cff);display:grid;place-items:center;color:#fff;font-size:15px}
.chips{display:flex;gap:8px;flex:1;flex-wrap:wrap}
.chip{display:inline-flex;align-items:center;gap:7px;padding:4px 11px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);font-size:12.5px;color:var(--mut);white-space:nowrap}
.chip i{width:8px;height:8px;border-radius:50%;background:var(--mut)}.chip.ok i{background:var(--ok)}.chip.warn i{background:var(--warn)}.chip.ok{color:var(--ink)}
.chip.t{font-variant-numeric:tabular-nums;color:var(--ink)}
.acts{display:flex;gap:8px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;padding:8px 14px;border-radius:10px;border:1px solid var(--line);background:var(--panel2);transition:.12s}
.btn:hover{border-color:var(--acc2)}.btn:active{transform:translateY(1px)}.btn:disabled{opacity:.45;cursor:default}
.btn.pri{background:linear-gradient(180deg,var(--acc2),var(--acc));border-color:transparent;color:#fff;font-weight:600}
.btn.live{background:linear-gradient(180deg,#ff5a6a,var(--live));border-color:transparent;color:#fff;font-weight:700}
.btn.sm{padding:4px 10px;font-size:12.5px;border-radius:8px}.btn.big{padding:16px 18px;font-size:17px;font-weight:650;border-radius:14px}
.btn.on{background:var(--acc);border-color:var(--acc);color:#fff}
.view{min-height:0;overflow:hidden}.view>.cols,.view>.cols2{height:100%}.view{height:100%}
.cols{display:grid;grid-template-columns:330px minmax(420px,1fr) 340px;gap:12px;padding:12px;min-height:0}
.cols2{display:grid;grid-template-columns:minmax(360px,1fr) minmax(360px,1fr);gap:12px;padding:12px;min-height:0;overflow:auto}
.maintabs{display:flex;gap:2px;align-items:flex-end;flex-wrap:wrap;padding:6px 14px 0;background:var(--panel);border-bottom:1px solid var(--line)}
.maintabs>button{border:0;background:transparent;color:var(--mut);padding:9px 7px;font-size:14px;white-space:nowrap;font-weight:600;border-radius:10px 10px 0 0;border-bottom:3px solid transparent}
@media(max-width:1500px){.maintabs>button{padding:9px 5px!important;font-size:13px!important}.maintabs .acts .btn{padding:6px 6px!important;font-size:12px!important}.maintabs{padding-left:8px!important;padding-right:8px!important}}
.maintabs .acts{margin-left:auto;gap:6px;padding-bottom:5px}.maintabs .acts .btn{padding:6px 8px;font-size:13px;border-radius:9px;color:var(--ink)}.maintabs .acts .btn:hover{color:var(--ink)}.maintabs>button:hover{color:var(--ink)}.maintabs>button.on{color:var(--ink);border-bottom-color:var(--acc);background:var(--panel2)}
.panel.grow{flex:1;min-height:0;display:flex;flex-direction:column}.panel.grow>.pb{flex:1;min-height:0;overflow:auto}
.colL .res{max-height:20vh}.colL{gap:0}
#findPanel{flex:none;height:var(--fh,auto);display:flex;flex-direction:column;min-height:90px}#findPanel>.pb{flex:1;min-height:0;overflow:auto}
#recentPanel{flex:none;height:var(--rh,auto);display:flex;flex-direction:column;min-height:60px}#recentPanel>.pb{flex:1;min-height:0;overflow:auto}
#v-scr .cols{grid-template-columns:var(--cl,330px) 12px minmax(300px,1fr);gap:0}
.gut{position:relative;cursor:col-resize;touch-action:none;user-select:none}.gut::after{content:"";position:absolute;left:4px;right:4px;top:10px;bottom:10px;border-radius:4px;background:transparent;transition:background .12s}
.gut:hover::after,.gut.drag::after{background:var(--acc)}
.gutr{height:12px;flex:none;cursor:row-resize}.gutr::after{left:10px;right:10px;top:4px;bottom:4px}
.cols2.pp{grid-template-columns:340px minmax(420px,1fr)}.cols2.med{grid-template-columns:minmax(360px,1fr)}
.cols2.sldw{grid-template-columns:minmax(360px,1fr)}
.cols2.smw{grid-template-columns:minmax(300px,360px) minmax(380px,1fr)}
.smpb{position:relative}#smFlag,#smTrans,#smNotes{max-height:calc(100vh - 235px);overflow:auto;padding-right:4px}
.prog{height:8px;border-radius:5px;background:var(--panel2);border:1px solid var(--line);margin-top:8px;overflow:hidden}.prog.hide{display:none}.prog i{display:block;height:100%;width:0;background:var(--acc);transition:width .4s}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}.chip{padding:3px 10px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);font-size:12.5px}.chip.ref{border-color:var(--acc)}
.fcard{border:1px solid var(--line);border-radius:12px;padding:12px;background:var(--panel2);display:grid;gap:8px;margin-bottom:10px}.fcard.new{border-color:var(--acc);box-shadow:0 0 0 2px rgba(124,92,255,.25)}.fcard .qt{font-size:17px;line-height:1.35;font-weight:600}.fcard .qb{color:var(--mut);font-size:12.5px}.fcard .row{gap:6px;flex-wrap:wrap}
.tseg{margin:0 0 8px;line-height:1.5;font-size:15px}.tseg .ts{color:var(--mut);font-size:12px;margin-right:8px;font-variant-numeric:tabular-nums}.tseg mark{background:rgba(124,92,255,.35);color:inherit;border-radius:3px;padding:0 2px}
.smsel{position:sticky;bottom:0;display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:10px;margin-top:8px;border:1px solid var(--acc);border-radius:12px;background:var(--panel)}.smsel.hide{display:none}
.nbox{white-space:pre-wrap;line-height:1.5;font-size:14.5px;background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:12px;margin-top:10px}
#smNotes ol{margin:6px 0 14px 20px;padding:0}#smNotes li{margin:3px 0}

.cols2.qtw{grid-template-columns:minmax(320px,400px) minmax(380px,1fr)}
.qtlist{display:grid;gap:10px;max-height:calc(100vh - 230px);overflow:auto;padding-right:4px}
.qcard{border:1px solid var(--line);border-radius:12px;padding:12px;background:var(--panel2);display:grid;gap:8px}.qcard.new{border-color:var(--acc);box-shadow:0 0 0 2px rgba(124,92,255,.25)}.qcard.on{border-color:#ef5350}
.qcard .qt{font-size:17px;line-height:1.35;font-weight:600}.qcard .qb{color:var(--mut);font-size:13px}.qcard .row{gap:6px;flex-wrap:wrap}
.qcard textarea{width:100%;box-sizing:border-box;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:9px;padding:8px;font:inherit}
#mainTabs>button[data-n]:not([data-n="0"])::after{content:attr(data-n);display:inline-block;min-width:16px;padding:0 5px;margin-left:6px;border-radius:9px;background:var(--acc);color:#fff;font-size:11px;line-height:16px;text-align:center}

.cols2.camw{grid-template-columns:minmax(340px,1fr) minmax(340px,1fr)}
.camprev{position:relative;background:#000;border-radius:12px;aspect-ratio:16/9;overflow:hidden;border:1px solid var(--line)}.camprev video{width:100%;height:100%;object-fit:contain;display:block}.camprev .kbd{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;text-align:center;padding:14px}
.meter{height:10px;border-radius:6px;background:var(--panel2);border:1px solid var(--line);margin-top:8px;overflow:hidden}.meter i{display:block;height:100%;width:0;background:linear-gradient(90deg,#3ecf8e,#f5c542 75%,#ef5350)}
.camline{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:8px;padding:6px 10px;border-radius:10px;background:rgba(239,83,80,.15);border:1px solid #ef5350;font-weight:700;font-size:13px}.camline.hide{display:none}
#mainTabs>button.rec::after{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#ef5350;margin-left:7px}

.cols2.lyrw{grid-template-columns:330px minmax(420px,1fr)}
#lyrBody{display:grid;grid-template-columns:1fr;gap:14px;align-items:start}#v-lyr.edit #lyrGrid{grid-template-columns:repeat(auto-fill,minmax(130px,1fr));max-height:190px;overflow:auto;padding:2px}#lyrForm{min-width:0}
.lyrw .search input{width:100%;box-sizing:border-box;background:var(--panel2);color:var(--ink);border:1px solid var(--line);border-radius:9px;padding:9px 11px;font:inherit}
.lpart{border:1px solid var(--line);border-radius:12px;padding:10px;display:grid;gap:6px;background:var(--panel2)}.lpart textarea{width:100%;box-sizing:border-box;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:9px;padding:8px 10px;font:inherit;resize:vertical}
.lpart input[type=text],.lyrform-in{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:9px;padding:7px 10px;font:inherit;box-sizing:border-box}
.lchip{display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);cursor:grab;font-weight:700;font-size:13px}.lchip i{font-style:normal;color:var(--mut);cursor:pointer;font-weight:400}.lchip.over{outline:2px dashed var(--acc)}
.lchip.add{cursor:pointer;color:var(--mut);font-weight:600}.lchip.add:hover{color:var(--ink);border-color:var(--acc)}
#lyList .pi .pl,#lySet .pi .pl{margin-left:6px}

.sldform textarea,#sldPasteTxt{width:100%;box-sizing:border-box;background:var(--panel2);color:var(--ink);border:1px solid var(--line);border-radius:9px;padding:8px 10px;font:inherit;resize:vertical}.sldform .sel{width:100%}
#sldBody{display:grid;grid-template-columns:1fr;gap:14px;align-items:start}#v-sld.edit #sldBody{grid-template-columns:minmax(240px,1fr) 360px}
.sldgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px;align-content:start}#v-sld.edit .sldgrid{grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}
.sld{position:relative;border:2px solid var(--line);border-radius:12px;overflow:hidden;background:var(--panel2);cursor:pointer}.sld.sel{border-color:var(--acc)}.sld.on{border-color:#ff3b4e}
.sld .sth{aspect-ratio:16/9;container-type:inline-size;overflow:hidden;position:relative;background:#000}.sld .sx{position:absolute;inset:0;display:flex;flex-direction:column;padding:5cqw;white-space:pre-wrap;line-height:1.2;overflow:hidden;word-break:break-word}
.sld .snum{position:absolute;top:5px;left:5px;background:rgba(0,0,0,.65);color:#fff;font-size:11px;padding:1px 7px;border-radius:6px}.sld .live{position:absolute;top:5px;right:5px;background:#ff3b4e;color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:6px}
.sld .slab{padding:5px 8px;font-size:12px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.sld.dragging{opacity:.4}.sld.over{outline:3px dashed var(--acc);outline-offset:2px}
.sldform{position:sticky;top:0;display:grid;gap:10px}.sldform label.l{display:block;margin-bottom:2px}.sldform .two{display:grid;grid-template-columns:1fr 1fr;gap:10px}.sldform input[type=color]{width:100%;height:32px;padding:0;border:1px solid var(--line);border-radius:8px;background:transparent}.sldform input[type=range]{width:100%}

#v-med .medgrid{max-height:none;grid-template-columns:repeat(auto-fill,minmax(180px,1fr))}
.medprev{border-radius:12px;overflow:hidden;background:#000;aspect-ratio:16/9;margin-bottom:12px}.medprev img,.medprev video{width:100%;height:100%;object-fit:contain;display:block}
#set-thm .thform{max-height:30vh}
#liveSide .livep>.pb{display:flex;flex-direction:column;overflow:visible}
.scrwrap{flex:none;width:100%;aspect-ratio:16/9;container-type:size;display:flex;align-items:center;justify-content:center}
.scrwrap .screen{padding-top:0;width:100%;aspect-ratio:16/9}
.colR .vlist{max-height:none;height:100%}.colR .panel.grow>.pb{overflow:hidden}
.navrow{margin:10px 0 8px}
.pptiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.ppt{display:flex;flex-direction:column;gap:3px;align-items:flex-start;text-align:left;padding:14px;border-radius:14px;border:1px solid var(--line);background:var(--panel2)}
.ppt span{font-size:24px}.ppt b{font-size:15px}.ppt small{color:var(--mut)}.ppt:hover{border-color:var(--acc2)}
#v-tim #big{font-size:min(13vw,110px)}#v-tim #ttitle{font-size:22px}#v-tim .bar{height:12px}

.col{display:flex;flex-direction:column;gap:12px;min-height:0;overflow:auto;padding-right:2px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}
.ph{display:flex;align-items:center;gap:8px;padding:11px 14px 0}.ph h2{margin:0;font-size:12px;letter-spacing:.9px;text-transform:uppercase;color:var(--mut);font-weight:700;flex:1}
.pb{padding:11px 14px 14px}
.search{position:relative}.search svg{position:absolute;left:13px;top:50%;transform:translateY(-50%);opacity:.55}
.search input{width:100%;padding:14px 14px 14px 42px;border-radius:12px;border:1px solid var(--line);background:var(--panel2);color:var(--ink);font-size:18px}
.search input:focus{outline:2px solid var(--acc2);outline-offset:0}
.kbd{font-size:11.5px;color:var(--mut)}kbd{background:var(--panel2);border:1px solid var(--line);border-bottom-width:2px;border-radius:5px;padding:0 5px;font:11px "Consolas",monospace;color:var(--ink)}
.res{min-height:52px;margin-top:10px}.res .r{padding:9px 11px;border-radius:10px;background:var(--panel2);border:1px solid var(--line);margin-bottom:6px}
.res .r b{font-size:15px}.res .r small{color:var(--mut)}.res .r p{margin:4px 0 0;color:var(--mut);font-size:13px}.res .e{color:var(--err)}.res .okm{color:var(--ok)}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.qi{display:flex;align-items:center;gap:9px;padding:8px 10px;border-radius:10px;border:1px solid transparent;margin:3px 0;cursor:pointer}
.qi:hover{background:var(--panel2)}.qi.on{background:rgba(124,92,255,.16);border-color:var(--acc)}
.qi .n{width:22px;height:22px;border-radius:7px;background:var(--panel2);display:grid;place-items:center;font-size:12px;color:var(--mut)}
.qi.on .n{background:var(--live);color:#fff}.qi .lab{flex:1;min-width:0}.qi .lab small{color:var(--mut);margin-left:6px}
.qi .tools{display:none;gap:4px}.qi:hover .tools{display:flex}
.empty{color:var(--mut);padding:8px 2px;font-size:13px}
.hlw{cursor:pointer;padding:1px 0;border-radius:0}.hlw:hover{outline:1px solid rgba(255,255,255,.35)}.hlsw{width:26px;height:26px;border-radius:50%;border:2px solid transparent;cursor:pointer;padding:0}.hlsw.sel{border-color:#fff;box-shadow:0 0 0 2px #7c6cf0}.chips2{display:flex;gap:6px;flex-wrap:wrap}.chip2{padding:5px 11px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);font-size:13px;cursor:pointer}.chip2:hover{border-color:var(--acc2)}
.screen{position:relative;width:100%;padding-top:56.25%;background:#000;border-radius:12px;overflow:hidden;border:1px solid var(--line)}
.screen iframe{position:absolute;inset:0;width:100%;height:100%;border:0;pointer-events:none}
.badge{position:absolute;left:10px;top:10px;z-index:2;display:flex;align-items:center;gap:7px;padding:3px 10px;border-radius:999px;background:rgba(0,0,0,.62);color:#fff;font-size:11.5px;font-weight:700;letter-spacing:.8px}
.badge i{width:8px;height:8px;border-radius:50%;background:#7a8194}.badge.on i{background:var(--live);animation:pl 1.3s infinite}@keyframes pl{50%{opacity:.35}}
.navrow{display:grid;grid-template-columns:1fr 1.4fr;gap:10px;margin:12px 0 10px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:10px;overflow:hidden}.seg button{border:0;background:var(--panel2);padding:7px 13px;font-size:13px}.seg button.on{background:var(--acc);color:#fff}
.where{display:flex;align-items:baseline;gap:10px;margin:10px 2px 0}.where b{font-size:20px}.where span{color:var(--mut)}
.vlist{max-height:44vh;overflow:auto;border:1px solid var(--line);border-radius:12px;background:var(--panel2)}
.v{display:flex;gap:10px;padding:9px 12px;border-left:4px solid transparent;cursor:pointer;border-bottom:1px solid var(--line);line-height:1.4}
.v:last-child{border-bottom:0}.v:hover{background:rgba(124,92,255,.1)}.v b{min-width:22px;color:var(--mut);font-weight:600;text-align:right}
.v.pass{border-left-color:var(--acc2)}.v.cur{background:rgba(255,59,78,.14);border-left-color:var(--live)}.v.cur b{color:var(--live)}
#tbig{text-align:center;padding:6px 0 2px}#ttitle{font-size:17px;font-weight:650}
#big{font-size:54px;font-weight:800;line-height:1.05;font-variant-numeric:tabular-nums}#big.ok{color:var(--ok)}#big.low{color:var(--warn)}#big.over{color:var(--err)}
.bar{height:8px;border-radius:6px;background:var(--panel2);overflow:hidden;margin:8px 0}.bar i{display:block;height:100%;width:0;background:var(--ok);transition:width .25s}
.tl{display:flex;gap:9px;align-items:center;padding:6px 4px;border-bottom:1px solid var(--line);font-size:13.5px}.tl:last-child{border:0}
.tl.done{color:var(--mut)}.tl.cur{font-weight:700;color:var(--acc2)}.tl small{color:var(--mut);margin-left:auto}
.ppnow{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:10px}
.ppnow small{color:var(--mut);text-transform:uppercase;letter-spacing:.7px;font-size:10.5px}.ppnow div.t{font-size:15px;margin:2px 0 8px;white-space:pre-wrap;max-height:5.2em;overflow:hidden}
.tabs2{display:inline-flex;flex-wrap:wrap;border:1px solid var(--line);border-radius:10px;overflow:hidden;margin:10px 0}.tabs2 button{border:0;background:var(--panel2);padding:7px 14px;font-size:13px}.tabs2 button.on{background:var(--acc);color:#fff}
.g2{display:grid;grid-template-columns:1fr 1.2fr;gap:12px}.plist{max-height:46vh;overflow:auto;border:1px solid var(--line);border-radius:12px;background:var(--panel2);min-height:60px}
.pi{display:flex;gap:8px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--line);cursor:pointer}.pi:last-child{border:0}.pi:hover{background:rgba(124,92,255,.12)}.pi b{min-width:24px;color:var(--mut);font-weight:600}
.bdgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px;margin-top:12px}
.bdt{position:relative;min-height:84px;padding:12px;border-radius:14px;border:1px solid var(--line);background:var(--panel2);color:var(--ink);font:600 15px/1.25 inherit;text-align:left;cursor:pointer;display:flex;flex-direction:column;justify-content:space-between;gap:6px}
.bdt small{font-weight:400;color:var(--mut);font-size:11px}.bdt:hover{filter:brightness(1.15)}.bdt:active{transform:scale(.98)}
.bdt.k-media{border-left:5px solid #4aa3ff}.bdt.k-macro{border-left:5px solid #a66bff}.bdt.k-look{border-left:5px solid #ffb02e}.bdt.k-timer{border-left:5px solid #2ed1b5}.bdt.k-clear{border-left:5px solid #ff3b4e}.bdt.k-ann{border-left:5px solid #4cd964}.bdt.k-other{border-left:5px solid var(--mut)}
.bdt.ok{outline:2px solid #4cd964}.bdt.bad{outline:2px solid #ff3b4e}.bdt .ed{display:flex;gap:4px}.bdt .ed span{padding:1px 7px;border:1px solid var(--line);border-radius:6px;font-size:12px}
.pin{margin-left:6px}
.medgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin:12px 0;max-height:38vh;overflow:auto}
.medc{position:relative;border:2px solid var(--line);border-radius:12px;overflow:hidden;background:#000;cursor:pointer;aspect-ratio:16/10}
.medc img,.medc video{width:100%;height:100%;object-fit:cover;display:block;pointer-events:none}
.medc .nm{position:absolute;left:0;right:0;bottom:0;padding:16px 8px 5px;background:linear-gradient(transparent,rgba(0,0,0,.8));font-size:12px;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.medc.dragging{opacity:.4}.medc.over{outline:3px dashed var(--acc);outline-offset:2px}.medc{cursor:grab}
.medc.sel{border-color:var(--acc,#7c5cff)}.medc.on{border-color:#ff3b4e}.medc .live{position:absolute;top:6px;left:6px;background:#ff3b4e;color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:6px}
.medc .acts2{position:absolute;top:6px;right:6px;display:none;gap:4px}.medc:hover .acts2{display:flex}.medc:hover .kd{display:none}.medc .acts2 span{background:rgba(0,0,0,.72);color:#fff;font-size:13px;padding:2px 7px;border-radius:6px}.medc .acts2 span:hover{background:var(--acc)}
.medc .cvb{position:absolute;left:6px;bottom:24px;background:#b8612a;color:#fff;font-size:11px;font-weight:600;padding:2px 7px;border-radius:6px}.medc .cvb.work{background:#3b6fd4}
.bgvbox{border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:12px 0;background:rgba(124,92,255,.06)}.bgvbox b{display:block;margin-bottom:2px}.bgvbox.bad{border-color:#b8612a;background:rgba(184,97,42,.1)}
.medc .kd{position:absolute;top:6px;right:6px;background:rgba(0,0,0,.65);color:#fff;font-size:10px;padding:2px 6px;border-radius:6px}
#set-thm:not(.hide){display:flex;flex-direction:column;overflow:hidden!important}#set-thm>.thgrid{flex:1 1 auto;min-height:0}
.thgrid{display:grid;grid-template-columns:176px minmax(300px,1.5fr) minmax(280px,1fr);gap:14px}.thgrid>div{min-height:0;overflow:auto;padding-right:4px}
.thcA .plist{max-height:none}.thcC .thform{max-height:none;overflow:visible;padding-right:0;grid-template-columns:1fr 1fr;margin-top:10px}.thcC .thprops{grid-template-columns:1fr 1fr}.thcC .thprops .w2{grid-column:1/-1}
@media(max-width:1100px){#set-thm:not(.hide){overflow:auto!important}.thgrid{grid-template-columns:1fr;display:block}.thgrid>div{overflow:visible;margin-bottom:12px}}
.thprev{position:relative;aspect-ratio:16/9;container-type:size;overflow:hidden;display:flex;flex-direction:column;border-radius:10px;border:1px solid var(--line)}
.thprev #thDim{position:absolute;inset:0}.thprev #thBox,.thprev #thRef{position:relative}.thprev #thBox{flex:1;min-height:0;display:flex;justify-content:center}
.thprev #thIn{position:absolute;inset:0;z-index:1;display:flex;flex-direction:column;box-sizing:border-box;padding:var(--ay,0px) var(--ar,0px) var(--ab,0px) var(--ax,0px)}
.thlay2{position:absolute;inset:0;pointer-events:none;container-type:size}
.thcv{position:absolute;inset:0;z-index:5;touch-action:none}
.thguide{position:absolute;pointer-events:none;background:#ff3d8b;z-index:9}.thguide.v{top:0;bottom:0;width:1px;margin-left:-.5px}.thguide.h{left:0;right:0;height:1px;margin-top:-.5px}
.thsel{position:absolute;box-sizing:border-box;border:1.5px solid rgba(124,108,240,.9);cursor:move;touch-action:none}.thsel.on{border:2px solid #fff;box-shadow:0 0 0 1.5px #7c6cf0}
.thsel.box{border:2px dashed #ffd54a;box-shadow:none}.thsel.box.on{box-shadow:0 0 0 1px #000}
.thsel i{position:absolute;width:11px;height:11px;background:#fff;border:2px solid #7c6cf0;border-radius:3px;display:none}.thsel.on i{display:block}
.thsel i[data-h=nw]{left:-7px;top:-7px;cursor:nwse-resize}.thsel i[data-h=ne]{right:-7px;top:-7px;cursor:nesw-resize}.thsel i[data-h=sw]{left:-7px;bottom:-7px;cursor:nesw-resize}.thsel i[data-h=se]{right:-7px;bottom:-7px;cursor:nwse-resize}
.thprevl{position:relative;container-type:size;overflow:hidden;border-radius:6px;border:1px solid var(--line);background:rgba(8,10,18,.86);display:flex;align-items:center;justify-content:center;margin:6px 0 0}
#thTxtL{position:relative;z-index:1;color:#fff;font-size:34cqh;text-align:center;padding:0 3cqw;line-height:1.2}
.thprops{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px 10px;margin-top:8px}.thprops .wide{grid-column:1/-1}.thprops .w2{grid-column:span 2}
.thprops label.l{display:block;margin:0 0 2px}.thprops input[type=number],.thprops input[type=text],.thprops select,.thprops textarea{width:100%;box-sizing:border-box}.thprops input[type=color]{width:100%;height:30px;padding:0;border:1px solid var(--line);border-radius:8px;background:transparent}.thprops input[type=range]{width:100%}
.pvrow{display:grid;grid-template-columns:minmax(0,1fr) 36px;gap:8px;align-items:start}.pvrow .scrwrap{min-width:0;width:100%;align-self:start;aspect-ratio:auto;height:auto;container-type:inline-size;justify-content:flex-start}.icbar{display:flex;flex-direction:column;gap:4px;align-items:center;flex:none}.icsep{display:none}.icbar.h{flex-direction:row;justify-content:flex-start;margin:6px 0 0}.pvrow .icbar:not(.h){align-self:stretch;padding-top:25px;justify-content:space-between}.pvrow .badge{height:17px;line-height:17px}.icbar.h .icbtn:hover::after{left:0;right:auto;top:calc(100% + 8px);bottom:auto;transform:none}
.btn.icbtn{position:relative;width:32px;height:34px;padding:0;display:inline-flex;align-items:center;justify-content:center}.btn.icbtn svg{flex:none}.btn.icbtn.sm9{width:32px;height:20px}.btn.icbtn.live{background:var(--acc,#7c5cff);color:#fff}
.icbtn:hover::after{content:attr(data-tip);position:absolute;right:calc(100% + 8px);top:50%;transform:translateY(-50%);white-space:normal;width:max-content;max-width:200px;text-align:left;background:#000;color:#fff;font-size:12px;font-weight:500;line-height:1.35;padding:5px 9px;border-radius:7px;z-index:60;pointer-events:none;box-shadow:0 4px 14px rgba(0,0,0,.5)}
.splitb{display:inline-flex;flex-direction:column}.splitb .btn:first-child{border-bottom-left-radius:0;border-bottom-right-radius:0}.splitb .btn:last-child{border-top-left-radius:0;border-top-right-radius:0;margin-top:-1px;padding:0}
.thitem{display:flex;align-items:center;gap:6px;padding:5px 8px;border-radius:8px;cursor:pointer}.thitem.cur{background:rgba(124,108,240,.28)}.thitem small{opacity:.65}.thitem button{padding:1px 6px}
.thform{display:grid;grid-template-columns:1fr 1fr;gap:8px 14px;margin-top:12px;max-height:34vh;overflow:auto;padding-right:6px}
.thform label.l{display:block;margin-bottom:2px}.thform input[type=color]{width:100%;height:32px;padding:0;border:1px solid var(--line);border-radius:8px;background:transparent}
.thform input[type=range]{width:100%}.thform .wide{grid-column:1/-1}
.pi .grow{flex:1}.pi small{color:var(--mut)}.pi.cur{background:rgba(255,59,78,.14)}
.logt{width:100%;border-collapse:collapse;font:12px Consolas,monospace}.logt td{padding:3px 6px;border-bottom:1px solid var(--line);vertical-align:top}
.rsitem{border-bottom:1px solid var(--line);padding:6px 0}.rsacts{display:flex;gap:8px;align-items:center;margin:2px 0 4px;flex-wrap:wrap}
.actbox{background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:8px 10px;margin:4px 0 6px}.act{display:flex;gap:8px;align-items:center;padding:3px 0}.act span{flex:1}
.actbox select,.actbox input[type=text]{padding:7px 9px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--ink);font:inherit}
.ev{display:flex;gap:8px;padding:4px 0;border-bottom:1px solid var(--line);font-size:12.5px}.ev:last-child{border:0}.ev .ok{color:var(--ok)}.ev .no{color:var(--err)}.ev small{color:var(--mut)}
.rf{display:flex;gap:9px;align-items:center;padding:7px 10px;border:1px solid var(--line);border-radius:10px;margin:5px 0;background:var(--panel2);cursor:pointer}.rf.dim{opacity:.55}.rf small{color:var(--mut);margin-left:auto}
.sel{padding:6px 9px;border-radius:8px;background:var(--panel2);color:var(--ink);border:1px solid var(--line);font:inherit}
mark{background:rgba(245,192,74,.35);color:inherit;border-radius:3px;padding:0 1px}
.res{max-height:46vh;overflow:auto}.res .sr{cursor:default}.res .sr .row{margin-top:6px}
.ck{display:flex;gap:10px;padding:7px 2px;border-bottom:1px solid var(--line)}.ck .s{width:22px;font-weight:800}.ck.ok .s{color:var(--ok)}.ck.fail .s{color:var(--err)}.ck.warn .s{color:var(--warn)}.ck.info .s{color:var(--mut)}.ck small{display:block;color:var(--mut)}.ck .h{color:var(--warn)}.ckg{font-size:11.5px;letter-spacing:.9px;text-transform:uppercase;color:var(--mut);font-weight:700;margin:12px 0 2px}
.hide{display:none!important}.msg{color:var(--err)}
dialog{border:1px solid var(--line);border-radius:16px;background:var(--panel);color:var(--ink);max-width:720px;width:92vw;padding:18px;box-shadow:var(--shadow)}
__LTCSS__
.ltrow{display:flex;align-items:center;gap:8px;padding:9px 10px;border:1px solid var(--line);border-radius:11px;background:var(--panel2);margin-bottom:7px}.ltrow .ltx{flex:1;min-width:0}.ltrow .ltx b{display:block;font-size:14px}.ltrow .ltx span{display:block;font-size:12.5px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ltrow.live{border-color:#ef5350;box-shadow:0 0 0 1px #ef5350 inset}
.ltprev{position:relative;aspect-ratio:16/9;border-radius:12px;overflow:hidden;background:linear-gradient(135deg,#27324f,#101522 60%,#2b1d3d);border:1px solid var(--line)}.ltprev .ltroot{bottom:var(--lte,9%)}
.cols2.ltw{grid-template-columns:minmax(340px,1fr) minmax(360px,1fr)}.ltstat{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:11px;background:var(--panel2);border:1px solid var(--line);margin-bottom:10px}.ltstat.on{border-color:#ef5350}
.chip.bad i{background:var(--err)}
.pfrow{display:flex;gap:11px;align-items:flex-start;padding:9px 0;border-bottom:1px solid var(--line)}.pfrow .grow{flex:1;min-width:0}.pfrow b{display:block;font-size:14px}.pfrow small{display:block;color:var(--mut);font-size:13px;margin-top:2px}
.pfi{flex:none;width:22px;height:22px;border-radius:50%;display:grid;place-items:center;font-size:12px;font-weight:800;color:#0d1017}.pfi.ok{background:var(--ok)}.pfi.warn{background:var(--warn)}.pfi.bad{background:var(--err);color:#fff}.pfi.info{background:var(--mut)}
#pfd,#fsd{width:min(680px,94vw)}#pfList,#fsList{max-height:60vh;overflow:auto}.meter{height:10px;border-radius:6px;background:var(--panel2);border:1px solid var(--line);overflow:hidden;margin-top:6px}.meter i{display:block;height:100%;width:0;background:var(--ok);transition:width .08s}
.hearbar{padding:8px 18px;background:linear-gradient(90deg,#173a2e,#1f5a46);color:#fff;font-size:13.5px;display:grid;gap:6px}.hearbar .hr{display:flex;align-items:center;gap:9px;flex-wrap:wrap}.hearbar .hr .grow{flex:1;min-width:220px}.hearbar .btn{border-color:rgba(255,255,255,.35)}.hearbar q{opacity:.8;font-style:italic}
#smSetup>div{min-width:0}#smSetup div{min-width:0}#smSetup input,#smSetup select,#smSetup textarea{box-sizing:border-box;max-width:100%;min-width:0}
.hrow{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px 10px;border:1px solid var(--line);border-radius:10px;background:var(--panel2);margin-bottom:6px}.hrow .grow{flex:1 1 100%;min-width:0;font-size:13px}.hrow q{font-style:italic}.hrow small{display:block;color:var(--mut)}
.updbar{display:flex;align-items:center;gap:9px;flex-wrap:wrap;padding:9px 18px;background:linear-gradient(90deg,#1c3d73,#2a56a3);color:#fff;font-size:13.5px}.updbar .grow{flex:1;min-width:220px}.updbar .btn{border-color:rgba(255,255,255,.35)}.updbar a.sk{color:#cfe0ff;cursor:pointer;font-size:12.5px;text-decoration:underline}
dialog::backdrop{background:rgba(0,0,0,.6)}dialog h2{margin:0 0 8px;font-size:17px}
dialog input[type=text],dialog textarea,dialog select{width:100%;padding:9px 11px;border:1px solid var(--line);border-radius:9px;background:var(--panel2);color:var(--ink);font:inherit}
.rs{display:grid;grid-template-columns:1fr 90px 90px auto;gap:6px;margin:4px 0}label.l{display:block;font-size:12.5px;color:var(--mut);margin:10px 0 3px}
@media (max-width:1180px){.shell{grid-template-columns:1fr}.views{overflow:visible}#liveSide{padding:0 12px 12px}.app{height:auto;overflow:visible}.view{overflow:visible}.gut{display:none}#v-scr .cols,.cols,.cols2,.cols2.pp,.cols2.med{grid-template-columns:1fr}.col{overflow:visible}.scrwrap{height:50vw}}

/* ===== Interface refresh: a quiet graphite console. Red is kept for "on the screen" only. ===== */
:root{--bg:#0e0f12;--panel:#15171b;--panel2:#1c1e24;--panel3:#242730;--line:#2a2d36;--line2:#3a3e4b;--ink:#eceef2;--mut:#9ca0ad;--acc:#7f6cf5;--acc2:#a193ff;--ok:#41d39a;--warn:#f0b64a;--err:#ff6b6b;--live:#ff4258;--shadow:none;--ring:0 0 0 2px var(--bg),0 0 0 4px var(--acc2)}
html.light{--bg:#eceef2;--panel:#ffffff;--panel2:#f4f5f8;--panel3:#e9ebf0;--line:#dfe2e8;--line2:#c8ccd6;--ink:#1b1e27;--mut:#626878;--acc:#5b3fd4;--acc2:#6d52e0;--shadow:none;--ring:0 0 0 2px var(--bg),0 0 0 4px var(--acc)}
body{font:14px/1.45 "Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,Arial,sans-serif;-webkit-font-smoothing:antialiased}
*{scrollbar-width:thin;scrollbar-color:var(--line2) transparent}
::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-thumb{background:var(--line2);border-radius:8px;border:2px solid transparent;background-clip:content-box}::-webkit-scrollbar-track{background:transparent}
::selection{background:rgba(127,108,245,.45)}
:focus{outline:none}:focus-visible{box-shadow:var(--ring);border-radius:8px}
.ico{width:18px;height:18px;flex:none;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
/* top bar */
.top{padding:10px 18px;background:var(--bg);border-bottom:0;gap:16px}
.brand{font-size:15.5px;font-weight:650;letter-spacing:0;gap:10px}.logo{width:30px;height:30px;border-radius:9px;background:none;box-shadow:none;display:block;flex:none}.logo svg{width:30px;height:30px;display:block}
.chip{padding:5px 12px;background:var(--panel);border:1px solid var(--line);font-size:12.5px}.chip i{width:7px;height:7px;box-shadow:0 0 0 3px rgba(255,255,255,.04)}.chip.ok i{box-shadow:0 0 0 3px rgba(65,211,154,.16)}.chip.warn i{box-shadow:0 0 0 3px rgba(240,182,74,.14)}
.chip.t{font-variant-numeric:tabular-nums;font-weight:600;letter-spacing:.2px}
/* tabs */
.maintabs{padding:0 14px 0 12px;gap:2px;background:var(--bg);border-bottom:1px solid var(--line);align-items:stretch}
.maintabs>button{display:inline-flex;align-items:center;gap:8px;padding:0 12px;height:42px;font-size:13.5px;font-weight:600;border-radius:0;border-bottom:0;color:var(--mut);position:relative;transition:color .12s,background .12s}
.maintabs>button .ico{width:17px;height:17px;opacity:.85}
.maintabs>button:hover{color:var(--ink);background:var(--panel)}
.maintabs>button.on{color:var(--ink);background:transparent;box-shadow:inset 0 -2px 0 var(--acc2)}.maintabs>button.on .ico{color:var(--acc2);opacity:1}
.maintabs>button.rec::after{margin-left:2px}
.maintabs .acts{align-items:center;padding-bottom:0;gap:4px}.maintabs .acts .btn{height:30px;padding:0 10px;background:transparent;border-color:transparent;color:var(--mut);font-size:12.5px;font-weight:600;border-radius:8px;gap:7px}
.maintabs .acts .btn:hover{background:var(--panel);color:var(--ink);border-color:var(--line)}.maintabs .acts .btn .ico{width:16px;height:16px}
.maintabs .acts #openout{color:var(--ink);background:var(--panel);border-color:var(--line)}.maintabs .acts #quit:hover{color:var(--err);border-color:rgba(255,107,107,.4)}
@media(max-width:1500px){.maintabs>button{padding:0 9px!important;font-size:13px!important;gap:6px}.maintabs .acts .btn{padding:0 8px!important}}
/* the right-hand buttons show only their icon (the name appears when you hover), so the bar stays on one row */
.maintabs .acts{margin-left:auto;flex-wrap:nowrap}.maintabs .acts .btn span{display:none}.maintabs .acts #openout span,.maintabs .acts #setbtn span{display:inline}
.maintabs{flex-wrap:nowrap;overflow:hidden}
.search input:focus{outline:none;border-color:var(--acc2)}
.livep .row>.kbd:first-child{flex:0 0 132px}
input[type=file]{color:var(--mut);font-size:13px}input[type=file]::file-selector-button{height:32px;padding:0 14px;margin-right:12px;border-radius:8px;border:1px solid var(--line2);background:var(--panel3);color:var(--ink);font:inherit;font-weight:600;cursor:pointer}input[type=file]::file-selector-button:hover{background:var(--line2)}
.ppnow small{text-transform:none;letter-spacing:0;font-size:12px}
@media(max-width:1500px){.maintabs>button:not(.on) span{display:none}.maintabs>button{padding:0 11px!important}.maintabs .acts #setbtn span{display:none}}
/* the play-order chips are only needed while editing a song */
#v-lyr:not(.edit) .row:has(#lyChips){display:none}
#setd[open]{display:flex;flex-direction:column;height:min(680px,92vh)}#setd.wide{width:min(1280px,96vw)!important;max-width:96vw!important;height:min(780px,94vh)!important}
#setd>div[id^="set-"]{flex:1 1 auto;min-height:0;overflow:auto;padding-right:6px}
#setd>.row:last-child{flex:none;padding-top:12px;border-top:1px solid var(--line);margin-top:10px!important}
/* settings: tabs down the side, one straight list */
#setd{width:min(1020px,96vw)!important;max-width:96vw!important}
#setd[open]{display:grid!important;grid-template-columns:196px minmax(0,1fr);grid-template-rows:auto minmax(0,1fr) auto;column-gap:18px}
#setd.wide{width:min(1440px,98vw)!important;max-width:98vw!important}
#setd>h2{grid-column:1/-1;grid-row:1}
#setd>#setTabs{grid-column:1;grid-row:2;display:flex;flex-direction:column;flex-wrap:nowrap;align-self:start;max-height:100%;overflow:auto;margin:0!important;padding:6px;gap:2px;width:auto}
#setd>#setTabs button{text-align:left;white-space:nowrap;padding:9px 12px;font-size:13.5px;border-radius:8px}
#setd>div[id^="set-"]{grid-column:2;grid-row:2}
#setd>.row:last-child{grid-column:1/-1;grid-row:3}
@media(max-width:760px){#setd[open]{grid-template-columns:1fr}#setd>#setTabs{grid-column:1;flex-direction:row;overflow-x:auto;max-width:100%}#setd>div[id^="set-"]{grid-column:1;grid-row:3}#setd[open]{grid-template-rows:auto auto minmax(0,1fr) auto}#setd>.row:last-child{grid-row:4}}
/* dropdown lists: readable in both themes, no blur behind dialogs (slow on integrated graphics) */
html{color-scheme:light}html:not(.light){color-scheme:dark}
select option,select optgroup{background:var(--panel);color:var(--ink)}
dialog::backdrop{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}
/* panels */
.panel{border-radius:12px;background:var(--panel);border:1px solid var(--line)}
.ph{padding:14px 16px 0}.ph h2{font-size:13.5px;letter-spacing:0;text-transform:none;color:var(--ink);font-weight:650}
.pb{padding:12px 16px 16px}
.kbd{font-size:12px}label.l{font-size:12.5px;margin:12px 0 4px}
/* buttons */
.btn{height:36px;padding:0 14px;border-radius:9px;background:var(--panel2);border:1px solid var(--line);font-weight:550;font-size:13.5px}
.btn:hover{background:var(--panel3);border-color:var(--line2)}.btn:active{transform:none;background:var(--panel2)}
.btn.sm{height:28px;padding:0 10px;font-size:12.5px;border-radius:8px}.btn.big{height:54px;padding:0 18px;font-size:16.5px;font-weight:650;border-radius:12px}
.btn.pri{background:var(--acc);border-color:transparent;color:#fff;font-weight:650}.btn.pri:hover{background:var(--acc2);border-color:transparent}
.btn.live{background:var(--live);border-color:transparent;color:#fff;font-weight:700}.btn.live:hover{background:#ff5d70;border-color:transparent}
.btn.on{background:var(--acc);border-color:var(--acc)}
/* inputs */
input[type=text],input[type=number],input[type=search],input:not([type]),textarea,select{background:var(--panel2);color:var(--ink);border:1px solid var(--line);border-radius:9px;font:inherit;transition:border-color .12s}
input[type=text],input[type=number],input[type=search],input:not([type]),select{padding:8px 11px}
input:hover,textarea:hover,select:hover{border-color:var(--line2)}
input:focus,textarea:focus,select:focus{border-color:var(--acc2);box-shadow:0 0 0 3px rgba(161,147,255,.18)}
input[type=range]{accent-color:var(--acc2)}input[type=checkbox]{accent-color:var(--acc)}
.search input{padding:13px 14px 13px 44px;font-size:17px;border-radius:11px;background:var(--panel2)}
.sel{padding:6px 9px}
/* segmented controls */
.seg,.tabs2{padding:3px;gap:2px;border-radius:10px;background:var(--panel2);border:1px solid var(--line);overflow:visible}
.seg button,.tabs2 button{background:transparent;border-radius:7px;padding:5px 12px;color:var(--mut);font-weight:600}
.seg button:hover,.tabs2 button:hover{color:var(--ink)}.seg button.on,.tabs2 button.on{background:var(--acc);color:#fff}
/* lists */
.v{padding:10px 14px;border-left-width:3px}.v:hover{background:var(--panel3)}.v.cur{background:rgba(255,66,88,.12)}
.vlist,.plist{border-radius:10px;background:var(--panel)}
.qi{border-radius:9px;padding:9px 10px}.qi.on{background:rgba(127,108,245,.14);border-color:rgba(127,108,245,.55)}
.pi:hover{background:var(--panel3)}
.res .r{border-radius:9px}
/* Live output panel: the memorable part. The picture gets a tally rim when something is on the screen. */
.livep .scrwrap{display:flex;flex-direction:column;gap:8px}
.livep .badge{position:static;order:-1;align-self:flex-start;background:transparent;padding:0;font-size:12px;letter-spacing:.6px;color:var(--mut);gap:8px}
.livep .badge.on{color:var(--ink)}.livep .badge i{width:9px;height:9px}
.livep .screen{border-radius:10px;border:1px solid var(--line);transition:box-shadow .2s,border-color .2s}
.livep.onair .screen{border-color:var(--live);box-shadow:0 0 0 1px var(--live),0 0 28px rgba(255,66,88,.28)}
.where{margin:12px 2px 0;min-height:27px}.where b{font-size:19px;font-weight:650}
.navrow{gap:10px;margin:14px 0 10px}
details.keys{margin-top:12px}details.keys summary{cursor:pointer;color:var(--mut);font-size:12px;list-style:none;display:flex;align-items:center;gap:6px;width:max-content}details.keys summary::-webkit-details-marker{display:none}details.keys summary::before{content:"";width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(-45deg);transition:transform .15s}details.keys[open] summary::before{transform:rotate(45deg)}details.keys[open] summary{margin-bottom:8px}
/* slides and lyrics cards */
.sld{border:1px solid var(--line);border-radius:10px;transition:border-color .12s,box-shadow .12s}.sld:hover{border-color:var(--line2)}
.sld.sel{border-color:var(--acc2);box-shadow:0 0 0 1px var(--acc2)}.sld.on{border-color:var(--live);box-shadow:0 0 0 1px var(--live)}
.sld .slab{padding:6px 9px;font-size:12.5px}.sld .snum{background:rgba(0,0,0,.7);font-weight:600}
.lchip{background:var(--panel2);font-size:12.5px}
.fcard,.qcard,.lpart,.nbox,.ppnow,.bgvbox{border-radius:10px;background:var(--panel2)}
/* dialogs */
dialog{border-radius:14px;border:1px solid var(--line2);background:var(--panel);box-shadow:0 24px 70px rgba(0,0,0,.55);padding:22px}dialog h2{font-size:18px;font-weight:650}
dialog::backdrop{background:rgba(6,7,9,.66);backdrop-filter:blur(2px)}
/* timer */
#big{font-size:58px;font-weight:700;letter-spacing:-.5px}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
/* ===== 1.6.0 design: calm, classy, light first, rail navigation ===== */
:root{--bg:#0b0c10;--panel:#13151b;--panel2:#191c23;--panel3:#20242d;--line:#22262f;--line2:#323744;--ink:#eef0f5;--mut:#98a0b3;--acc:#8a79ff;--acc2:#a99cff;--accsoft:rgba(138,121,255,.14);--ok:#41d39a;--warn:#f0b64a;--err:#ff6b6b;--live:#ff4258;--sh:0 1px 2px rgba(0,0,0,.3),0 8px 24px rgba(0,0,0,.22);--ring:0 0 0 2px var(--bg),0 0 0 4px var(--acc2);--rad:14px}
html.light{--bg:#f2f3f7;--panel:#ffffff;--panel2:#f6f7fa;--panel3:#eceef3;--line:#e3e6ed;--line2:#cfd3dd;--ink:#151822;--mut:#667086;--acc:#5a44e3;--acc2:#6e5af0;--accsoft:rgba(90,68,227,.09);--ok:#13845a;--warn:#9a6700;--err:#c93b3b;--live:#e5233b;--sh:0 1px 2px rgba(21,24,34,.04),0 6px 20px rgba(21,24,34,.06);--ring:0 0 0 2px var(--bg),0 0 0 4px var(--acc)}
body{background:var(--bg)}
.app{grid-template-columns:68px minmax(0,1fr);grid-template-rows:auto minmax(0,1fr)}
.topwrap{grid-column:2;grid-row:1}.shell{grid-column:2;grid-row:2}
.maintabs{grid-column:1;grid-row:1/3;display:flex;flex-direction:column;align-items:center;justify-content:flex-start;gap:6px;padding:14px 0;background:var(--panel);border:0;border-right:1px solid var(--line);overflow:visible!important;flex-wrap:nowrap;position:relative;z-index:30}
.railbrand{width:38px;height:38px;margin:0 0 12px;flex:none}.railbrand svg{width:38px;height:38px;display:block}
.maintabs>button{width:46px;height:46px;padding:0!important;border-radius:13px;justify-content:center;gap:0;color:var(--mut);box-shadow:none;position:relative;background:transparent}
.maintabs>button .ico{width:21px;height:21px;opacity:1}.maintabs>button span{display:none!important}
.maintabs>button:hover{background:var(--panel3);color:var(--ink)}
.maintabs>button.on{background:var(--accsoft);color:var(--acc);box-shadow:none}.maintabs>button.on .ico{color:var(--acc)}
.maintabs>button.on::before{content:"";position:absolute;left:-11px;top:11px;bottom:11px;width:3px;border-radius:0 3px 3px 0;background:var(--acc)}
.maintabs>button.rec::after{position:absolute;top:8px;right:8px;margin:0}
.maintabs>button[data-tip]:hover::after,.top .acts .btn[data-tip]:hover::after{content:attr(data-tip);position:absolute;background:#12141a;color:#fff;font-size:12px;font-weight:550;line-height:1;white-space:nowrap;padding:7px 10px;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.28);pointer-events:none;z-index:99}
.maintabs>button[data-tip]:hover::after{left:calc(100% + 12px);top:50%;transform:translateY(-50%)}
.top .acts .btn[data-tip]:hover::after{top:calc(100% + 8px);right:0}
@media(max-height:680px){.maintabs{gap:3px;padding-top:10px}.maintabs>button{width:42px;height:40px}.railbrand{width:32px;height:32px;margin-bottom:6px}.railbrand svg{width:32px;height:32px}}
/* header */
.top{padding:12px 22px;background:transparent;gap:14px;align-items:center;flex-wrap:nowrap}
.brand{font-size:15px;font-weight:650;letter-spacing:-.1px;white-space:nowrap}.brand .logo{position:absolute;width:0;height:0;overflow:hidden;pointer-events:none}.brand small{font-weight:500!important}
.chips{flex:1;min-width:0;flex-wrap:nowrap;overflow:hidden;gap:6px;margin:0}
.chip{background:var(--panel);border-color:var(--line);color:var(--mut);padding:5px 11px;font-size:12px;white-space:nowrap}.chip.t{color:var(--ink)}
.top .acts{display:flex;align-items:center;gap:4px;margin-left:auto;flex:none}
.top .acts .btn{position:relative;width:34px;height:34px;padding:0;border-radius:10px;background:transparent;border:1px solid transparent;color:var(--mut);display:inline-flex;align-items:center;justify-content:center;gap:0}
.top .acts .btn .ico{width:18px;height:18px}.top .acts .btn span{display:none}
.top .acts .btn:hover{background:var(--panel);border-color:var(--line);color:var(--ink)}
.top .acts #openout{width:auto;padding:0 14px 0 12px;gap:8px;background:var(--acc);color:#fff;border-color:var(--acc);font-weight:600;font-size:13px}.top .acts #openout span{display:inline}.top .acts #openout:hover{background:var(--acc2);border-color:var(--acc2);color:#fff}
.top .acts #quit:hover{color:var(--err);border-color:rgba(255,107,107,.35)}
/* surfaces */
.panel{background:var(--panel);border:1px solid var(--line);border-radius:var(--rad);box-shadow:var(--sh)}
.ph h2,.panel>.ph>h2{font-size:14px;font-weight:650;letter-spacing:0}
.btn{border-radius:10px;border-color:var(--line2);background:var(--panel);color:var(--ink)}.btn:hover{background:var(--panel3)}
.btn.pri,.btn.big.pri{background:var(--acc);border-color:var(--acc);color:#fff;box-shadow:0 4px 14px color-mix(in srgb,var(--acc) 35%,transparent)}.btn.pri:hover{background:var(--acc2);border-color:var(--acc2)}
.btn.live{background:var(--live);border-color:var(--live);color:#fff}.btn.live:hover{filter:brightness(1.07);background:var(--live)}
input[type=text],input[type=search],input[type=number],input[type=password],input:not([type]),select,textarea,.sel{border-radius:10px;border-color:var(--line2);background:var(--panel)}
html.light input[type=text],html.light input:not([type]),html.light select,html.light textarea,html.light .sel{background:#fff}
.search{border-radius:12px;background:var(--panel2);border-color:var(--line)}
.seg{background:var(--panel3);border:0;border-radius:11px;padding:3px;gap:2px}.seg button{background:transparent;border-radius:8px;color:var(--mut);padding:6px 13px;font-weight:600}.seg button:hover{color:var(--ink)}.seg button.on{background:var(--panel);color:var(--acc);box-shadow:0 1px 3px rgba(0,0,0,.18)}
html:not(.light) .seg button.on{background:var(--acc);color:#fff;box-shadow:none}
.tabs2{background:var(--panel3);border:0;border-radius:11px;padding:3px}.tabs2 button{border-radius:8px;color:var(--mut)}.tabs2 button.on{background:var(--panel);color:var(--acc);box-shadow:0 1px 3px rgba(0,0,0,.16)}html:not(.light) .tabs2 button.on{background:var(--acc);color:#fff;box-shadow:none}
.kbd{color:var(--mut)}kbd{background:var(--panel3);border-color:var(--line2);color:var(--ink)}
dialog{background:var(--panel);border-radius:18px;border:1px solid var(--line);box-shadow:0 30px 80px rgba(8,10,20,.35)}
dialog::backdrop{background:rgba(12,14,24,.45);backdrop-filter:blur(3px)}
#setTabs{background:var(--panel3);border:0;border-radius:12px;padding:4px}#setTabs button{border-radius:9px}#setTabs button.on{background:var(--panel);color:var(--acc);box-shadow:0 1px 3px rgba(0,0,0,.16)}html:not(.light) #setTabs button.on{background:var(--acc);color:#fff;box-shadow:none}
dialog .two{align-items:end}
#thList .pi.cur,#thList .cur{background:var(--accsoft)!important}
.livep .row.lay2{flex-direction:column;align-items:flex-start;gap:5px}.livep .row.lay2>.kbd:first-child{flex:none}
.btn.icbtn.off{opacity:.38}
#openout.scron,#openstage.scron{background:var(--accsoft)!important;border-color:var(--acc)!important;color:var(--acc)!important}
.top .acts #openout,.top .acts #openstage{width:auto;padding:0 12px 0 10px;gap:7px;background:transparent;color:var(--mut);border:1px solid var(--line);font-weight:600;font-size:13px}
.top .acts #openout span,.top .acts #openstage span{display:inline}.top .acts #openout:hover,.top .acts #openstage:hover{background:var(--panel);color:var(--ink);border-color:var(--line2)}
.scrrow{display:flex;align-items:center;gap:12px;margin:8px 0}.scrrow b{width:110px}.scrrow .sel{flex:1}.scrrow input[type=checkbox]{width:20px;height:20px;accent-color:var(--acc)}
#scrd{width:min(560px,94vw)}#scrdList{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}
.scrcard{display:flex;flex-direction:column;gap:3px;text-align:left;padding:14px;border-radius:13px;border:1px solid var(--line2);background:var(--panel2);color:var(--ink);cursor:pointer;font:inherit}.scrcard b{font-size:16px}.scrcard span{color:var(--mut);font-size:13px}.scrcard em{font-style:normal;color:var(--warn);font-size:12px}.scrcard:hover{border-color:var(--acc);background:var(--accsoft)}
/* live output: calmer */
.cswitch{flex:none}.cswitch button{font-size:14px;font-weight:700;padding:6px 16px}

.livep,#liveSide>.panel{border-radius:var(--rad)}
details.opts{margin-top:10px;border:1px solid var(--line);border-radius:12px;background:var(--panel2);padding:0 12px}
details.opts>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:10px 0;font-weight:600;font-size:13px}
details.opts>summary::-webkit-details-marker{display:none}
details.opts>summary::after{content:"";width:7px;height:7px;border-right:2px solid var(--mut);border-bottom:2px solid var(--mut);transform:rotate(45deg);margin:-3px 2px 0 auto;flex:none;transition:transform .15s}
details.opts[open]>summary::after{transform:rotate(-135deg);margin-top:3px}
details.opts>summary small{font-weight:500;color:var(--mut);font-size:12px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin-left:auto}
details.opts>.row{padding-bottom:10px;margin-top:0!important}details.opts[open]>summary{border-bottom:1px solid var(--line);margin-bottom:10px}
details.tipsd{margin-top:8px}details.tipsd>summary{color:var(--mut);font-size:12.5px}
.navrow{grid-template-columns:1fr 1fr!important}.navrow .btn.big{height:52px;border-radius:13px;font-size:14.5px;white-space:nowrap;padding:0 8px;min-width:0}
/* scripture list rows and queue */
.pi,.sr,.rf{border-radius:11px}
::selection{background:color-mix(in srgb,var(--acc) 35%,transparent)}
</style><script>try{if(localStorage.getItem("sc-theme")!=="dark")document.documentElement.classList.add("light")}catch(e){}</script></head><body class="app">__SPLASH__
<div class="topwrap"><header class="top">
 <div class="brand"><span class="logo"><svg viewBox="0 0 1024 1024" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><defs><linearGradient id="lgt" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#34277a"/><stop offset="1" stop-color="#0f0d24"/></linearGradient><linearGradient id="lgs" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffdc7a"/><stop offset="1" stop-color="#ff7a3a"/></linearGradient></defs><rect width="1024" height="1024" rx="230" fill="url(#lgt)"/><path d="M252 620a260 260 0 0 1 520 0z" fill="url(#lgs)"/><rect x="170" y="670" width="684" height="44" rx="22" fill="#f2eeff"/><rect x="668" y="634" width="80" height="116" rx="26" fill="#fff"/><rect x="700" y="660" width="16" height="64" rx="8" fill="#7c5cff"/></svg></span>Sunday Control <small id="verTag" style="font-weight:400;opacity:.55;font-size:11px;margin-left:4px"></small></div>
 <div class="chips"><span class="chip warn" id="chipOut"><i></i><span>Output screen not open</span></span>
  <span class="chip" id="chipBible"><i></i><span>No Bible loaded</span></span><span class="chip warn" id="chipPP" style="cursor:pointer" title="ProPresenter connection"><i></i><span>ProPresenter: not set up</span></span><span class="chip t" id="chipClock"></span><span class="chip t hide" id="chipTimer"></span><span class="chip hide" id="chipAir" style="background:rgba(255,59,78,.18);border-color:var(--live);color:var(--ink)"><i style="background:var(--live)"></i><span>ON AIR</span></span><span class="chip warn hide" id="chipReh"><i></i><span>REHEARSAL &mdash; nothing is sent</span></span><div class="acts"><button class="btn" id="openout" title="Open the Output screen for the projector">&#9635; Output</button><button class="btn" id="openstage" title="A screen for the minister: clock, timer, the verse on screen, what is next and your messages">&#9201; Stage screen</button>
  <button class="btn" id="remotebtn" title="Phone remote">&#128241; Phone</button><button class="btn" id="planbtn" title="Plan a service from your Word files">&#128203; Plan</button><button class="btn" id="layReset" title="Put the Scripture panels back to their normal sizes">&#8634;</button><button class="btn" id="setbtn" title="Settings">&#9881; Settings</button><button class="btn" id="themeBtn" title="Dark / light">&#9788;</button><button class="btn" id="quit" title="Quit Sunday Control">Quit</button></div>
</header>
<div class="updbar hide" id="updBar"></div><div class="hearbar hide" id="hearBar"></div><div class="hearbar hide" id="rsBar"></div></div>
<nav class="maintabs" id="mainTabs"><div class="railbrand" id="railBrand"></div><button data-v="scr" class="on">&#128214; Scripture</button><button data-v="tim">&#9201; Timer</button><button data-v="pp">&#127899; ProPresenter</button><button data-v="lyr">&#127925; Songs &amp; slides</button><button data-v="cam">&#127909; Camera</button><button data-v="sm">&#127908; Sermon</button><button data-v="qt">&#128172; Quotes</button><button data-v="lt">&#127991; Lower thirds</button><button data-v="med">&#128444; Media</button></nav>
<div class="shell"><div class="views">
<div class="view" id="v-scr"><div class="cols">
 <div class="col colL"><section class="panel" id="findPanel"><div class="ph"><h2>Find a scripture</h2></div><div class="pb">
   <div class="search"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
    <input id="q" type="text" placeholder="e.g. heb 11:6 or 1cor 13:4-7" autocomplete="off" autofocus></div>
   <div class="row" style="margin-top:10px"><button class="btn live" id="show">Show live</button><button class="btn" id="add">Add to queue</button></div>
   <details class="keys tipsd"><summary>Search tips</summary><div class="kbd">Or type words, like <i>faith without works</i>, to find a verse. &nbsp;<kbd>Enter</kbd> show live &nbsp; <kbd>Ctrl</kbd>+<kbd>Enter</kbd> add to queue &nbsp; use <kbd>;</kbd> for several &nbsp; add a version: <i>john 3:16 nkjv</i></div></details>
   <div class="res" id="res"></div></div></section><div class="gut gutr" data-g="fh"></div><section class="panel grow"><div class="ph"><h2>Queue</h2><button class="btn sm" id="qimport">Import&hellip;</button><button class="btn sm" id="qclear">Clear</button></div><div class="pb">
   <div id="queue"></div><div class="empty" id="qempty">Add scriptures ahead of time, then step through them.</div></div></section><div class="gut gutr" data-g="rh"></div><section class="panel" id="recentPanel"><div class="ph"><h2>Recent</h2></div><div class="pb"><div class="chips2" id="recent"></div><div class="empty" id="rempty">Scriptures you show will appear here.</div></div></section></div>
 <div class="gut" data-g="cl"></div>
 <div class="col colR"><section class="panel hide" id="bibcard" style="border-color:var(--warn)"><div class="ph"><h2>Load a Bible first</h2></div><div class="pb">
   <p style="margin-top:0">Choose a Bible file once &mdash; it is remembered. A free, public-domain option is the KJV from <b>github.com/scrollmapper/bible_databases</b> (MIT licence): download the KJV in JSON, CSV or SQLite form. JSON, CSV, SQLite and plain-text files all work.</p>
   <div class="row" style="margin:6px 0"><input type="text" id="bibAbbr" placeholder="Short name, e.g. KJV" style="width:190px;padding:8px 10px;border-radius:9px;background:var(--panel2);color:var(--ink);border:1px solid var(--line)"><input type="file" id="bibfile"></div><div id="bibmsg" class="kbd" style="margin-top:6px"></div></div></section><section class="panel grow"><div class="ph"><h2>Chapter</h2><button class="btn sm" id="chPrev">&#8249;</button><b id="chTitle" style="min-width:110px;text-align:center">&mdash;</b><button class="btn sm" id="chNext">&#8250;</button></div><div class="pb">
   <div class="vlist" id="vlist"><div class="empty" style="padding:14px">Show a scripture and its whole chapter appears here. Click any verse to put it on the screen.</div></div></div></section></div>
</div></div>
<div class="view hide" id="v-tim"><div class="cols2"><div class="col"><section class="panel"><div class="ph"><h2>Service timer</h2><span class="kbd" id="tsub"></span></div><div class="pb">
   <div id="tbig" class="hide"><div id="ttitle"></div><div id="big"></div><div class="bar"><i id="bari"></i></div><div class="kbd" id="tstatus"></div></div>
   <div class="row" style="margin:10px 0"><button class="btn pri" id="tstart">Start service</button><button class="btn" id="tnext">Next item &#8250;</button><button class="btn sm" id="tprev">&#8249;</button></div>
   <div class="row" style="margin-bottom:8px"><button class="btn sm" id="tminus">&minus;1 min</button><button class="btn sm" id="tplus">+1 min</button><button class="btn sm" id="treset">Reset</button></div>
   <div style="margin-bottom:6px"><label class="kbd"><input type="checkbox" id="tAuto" checked> Run each item&rsquo;s actions automatically</label><br><label class="kbd"><input type="checkbox" id="tRehearse"> Rehearsal &mdash; show what would happen, send nothing</label><br><label class="kbd"><input type="checkbox" id="tStage"> Send time warnings to the stage screens (5, 2 and 1 minute, time up)</label></div>
   <div class="stmsg" style="margin-top:12px;border-top:1px solid var(--line,#2a3147);padding-top:10px"><div class="kbd" style="margin-bottom:6px">Message for the minister&rsquo;s stage screen</div>
   <div class="row"><input type="text" id="smsgIn" maxlength="140" placeholder="e.g. 5 minutes left" style="flex:1;min-width:0"><button class="btn pri sm" id="smsgSend">Send</button><button class="btn sm" id="smsgClr">Clear</button></div>
   <div class="row" style="margin-top:6px;flex-wrap:wrap"><button class="btn sm smq">5 minutes left</button><button class="btn sm smq">1 minute left</button><button class="btn sm smq">Wrap up</button><button class="btn sm smq">Slow down</button><button class="btn sm smq">Come to the front</button></div><div class="kbd" id="smsgNow" style="margin-top:6px;min-height:16px"></div></div>
</div></section></div><div class="col"><section class="panel grow"><div class="ph"><h2>Order of service</h2></div><div class="pb"><div id="tlist"></div><div id="tevents" style="margin-top:8px"></div><div class="row" style="margin-top:10px"><button class="btn" id="editrs">Edit order of service</button></div></div></section></div></div></div>
<div class="view hide" id="v-pp"><div class="cols2 pp"><div class="col"><section class="panel"><div class="ph"><h2>ProPresenter</h2><span class="kbd" id="ppState"></span></div><div class="pb">
   <div class="ppnow"><small>On the ProPresenter screen</small><div class="t" id="ppCur">&mdash;</div><small>Next</small><div class="t" id="ppNext">&mdash;</div><div class="kbd" id="ppPres"></div></div>
   <div class="row"><button class="btn" id="ppPrev">&#8249; Slide</button><button class="btn pri" id="ppNextBtn">Slide &#8250;</button></div>
   <div class="row" style="margin-top:8px"><button class="btn sm" id="ppClearSlide">Clear slide</button><button class="btn sm" id="ppClearAll">Clear all</button></div>
   <div class="row hide"><button class="btn" id="ppOpen">tools</button></div></div></section></div><div class="col"><section class="panel grow" id="ppd"><div class="ph"><h2>ProPresenter tools</h2></div><div class="pb">
 <div class="tabs2" id="ppTabs"><button data-t="board">Board</button><button data-t="songs">Songs</button><button data-t="lists">Playlists</button><button data-t="timers">Timers &amp; actions</button><button data-t="media">Media</button><button data-t="stage">Stage &amp; stream</button><button data-t="check">Check everything</button><button data-t="connect">Connect</button><button data-t="log">Activity log</button></div>
 <div id="pp-board" class="pptab hide">
  <div class="row" style="justify-content:space-between"><div class="kbd">Big buttons for the things you press most. Pin more with the &#9734; star in the Playlists, Media, Macros and Looks lists.</div>
   <div class="row"><button class="btn sm" id="bdBasics">Add the basics</button><button class="btn sm" id="bdStage">+ Stage message</button><button class="btn sm" id="bdEdit">Edit buttons</button></div></div>
  <div id="bdGrid" class="bdgrid"></div><div id="bdMsg" class="kbd" style="margin-top:8px;min-height:18px"></div></div>
 <div id="pp-songs" class="pptab hide"><div class="row"><input type="text" id="songQ" placeholder="Search your songs&hellip;" style="flex:1"><button class="btn sm" id="songReload">Reload songs</button></div>
  <div class="g2" style="margin-top:10px"><div class="plist" id="songList"></div><div class="plist" id="slideList"><div class="empty" style="padding:12px">Click a song to put it on the ProPresenter screen. Its slides appear here &mdash; click one to jump to it.</div></div></div></div>
 <div id="pp-lists" class="pptab hide"><div class="g2"><div class="plist" id="plList"></div><div class="plist" id="plItems"><div class="empty" style="padding:12px">Choose a playlist.</div></div></div></div>
 <div id="pp-timers" class="pptab hide"><div class="g2"><div><h2 style="font-size:13px;color:var(--mut);margin:0 0 6px">Timers</h2><div class="plist" id="tmList"></div></div>
  <div><h2 style="font-size:13px;color:var(--mut);margin:0 0 6px">Macros</h2><div class="plist" id="mcList"></div><h2 style="font-size:13px;color:var(--mut);margin:10px 0 6px">Looks</h2><div class="plist" id="lkList"></div></div></div></div>
 <div id="pp-media" class="pptab hide"><div class="g2"><div class="plist" id="mpList"></div><div class="plist" id="mpItems"><div class="empty" style="padding:12px">Choose a media playlist.</div></div></div></div>
 <div id="pp-stage" class="pptab hide">
  <h2 style="margin:0 0 6px;font-size:14px">Stage message <span class="kbd" style="font-weight:400">&mdash; shown on your stage screens</span></h2>
  <div class="row"><input type="text" id="stText" placeholder="Message for the stage screens&hellip;" style="flex:1;padding:9px 11px;border-radius:9px;background:var(--panel2);color:var(--ink);border:1px solid var(--line)"><button class="btn pri" id="stSend">Show</button><button class="btn" id="stHide">Hide</button></div>
  <div class="chips2" id="stPresets" style="margin-top:8px"></div>
  <h2 style="margin:16px 0 6px;font-size:14px">Stage screens and layouts</h2><div class="plist" id="stScreens"></div>
  <div class="g2" style="margin-top:14px"><div><h2 style="margin:0 0 6px;font-size:14px">Live stream / recording</h2><div id="capStatus" class="kbd" style="margin-bottom:8px">&mdash;</div>
   <div class="row"><button class="btn live" id="capStart">Start</button><button class="btn" id="capStop">Stop</button></div><div class="kbd" style="margin-top:6px">Uses ProPresenter&rsquo;s own Capture settings. You will be asked to confirm.</div></div>
   <div><h2 style="margin:0 0 6px;font-size:14px">Audience screens</h2><div id="audState" class="kbd" style="margin-bottom:8px">&mdash;</div>
   <div class="row"><button class="btn sm" id="audOn">Turn on</button><button class="btn sm" id="audOff">Turn off</button></div><div class="kbd" style="margin-top:6px">Turning them off blanks the main screens. You will be asked to confirm.</div></div></div>
 </div>
 <div id="pp-check" class="pptab hide">
  <p style="margin-top:0">Run this before a service to see what works. <b>The first set of checks only reads information</b>; nothing changes on any screen.</p>
  <div class="row"><button class="btn pri" id="ckRun">Run the safe checks</button><span id="ckInfo" class="kbd"></span></div>
  <div id="ckRes" style="margin-top:8px"></div>
  <h2 style="margin:18px 0 4px;font-size:14px">Live checks <span class="kbd" style="font-weight:400">&mdash; these briefly show a test on screen. Best with the audience screens off or in a quiet moment.</span></h2>
  <div class="row"><button class="btn" data-live="scripture">Scripture on ProPresenter</button><button class="btn" data-live="stage">Stage message</button><button class="btn" data-live="slide">Slide forward and back</button></div>
  <div id="ckLive" style="margin-top:8px"></div>
  <div class="row" style="margin-top:14px"><button class="btn" id="ckCopy">Copy the report</button><span class="kbd">Paste it to me if anything shows &#10007;.</span></div>
 </div>
 <div id="pp-connect" class="pptab hide">
  <p style="margin-top:0">In ProPresenter open <b>Preferences &rarr; Network</b>, turn <b>Network</b> on, and note the <b>address</b> and <b>port</b>. If ProPresenter is on this computer the address is <b>127.0.0.1</b>.</p>
  <div class="row"><div style="flex:2"><label class="l">ProPresenter address</label><input type="text" id="ppHost"></div><div style="flex:1"><label class="l">Port</label><input type="text" id="ppPort"></div></div>
  <label class="l" style="color:var(--ink)"><input type="checkbox" id="ppOn"> Use ProPresenter</label>
  <div class="row" style="margin-top:10px"><button class="btn pri" id="ppSave">Save and test</button><span id="ppTest" class="kbd"></span></div>
  <h2 style="margin:18px 0 6px">Scripture on the ProPresenter screen</h2>
  <p class="kbd" style="margin-top:0">Verses are sent to a ProPresenter <b>message</b> with two text tokens, <b>Verse</b> and <b>Reference</b>. You can restyle that message in ProPresenter (font, position, background) and it will keep working.</p>
  <div class="row"><div style="flex:1"><label class="l">Message name</label><input type="text" id="ppMsg"></div><button class="btn" id="ppSetup" style="align-self:flex-end">Create it in ProPresenter</button></div><div id="ppSetupMsg" class="kbd" style="margin-top:6px"></div>
  <div class="row" style="margin-top:10px"><button class="btn sm" id="ppFind">Find my messages</button><select id="ppMsgSel" style="flex:1;padding:7px;border-radius:9px;background:var(--panel2);color:var(--ink);border:1px solid var(--line)"><option value="">&mdash; your ProPresenter messages &mdash;</option></select></div>
  <p class="kbd" style="margin:6px 0 0">If you already have a message you like, choose it here. Its first text token gets the verse and its second token gets the reference.</p>
  <h2 style="margin:18px 0 6px">Is it working?</h2>
  <div class="row"><button class="btn pri" id="ppTestSend">Send a test verse</button><button class="btn" id="ppTestClear">Clear it</button></div>
  <div id="ppTestMsg2" class="kbd" style="margin-top:8px"></div>
  <p class="kbd" style="margin:6px 0 0">Look at the ProPresenter output after pressing the first button. If the test appears, scripture will too. If nothing appears, check in ProPresenter that the <b>Messages</b> layer is switched on in the current <b>Look</b> and that the message has a message theme.</p></div>
 <div id="pp-log" class="pptab hide"><div class="row"><button class="btn sm" id="logReload">Refresh</button><button class="btn sm" id="logCopy">Copy</button><span class="kbd">The last requests sent to ProPresenter &mdash; useful if something does not respond.</span></div><div class="plist" style="margin-top:8px"><table class="logt" id="logT"></table></div></div>
</div></section></div></div></div>



<dialog id="setd"><h2>Settings</h2><div class="tabs2" id="setTabs" style="margin-top:0"><button data-s="gen" class="on">General</button><button data-s="scr">Screens</button><button data-s="str">Streaming</button><button data-s="bib">Bible versions</button><button data-s="thm">Screen themes</button><button data-s="lt">Lower thirds</button><button data-s="sm">Sermon</button><button data-s="tr">Translation</button><button data-s="chk">Pre-service check</button><button data-s="bk">Backup</button></div><div id="set-gen">
 <div class="row"><div style="flex:1"><label class="l">Screen theme (design your own with the Themes button)</label><select id="s-theme"><option value="dark">White on black</option><option value="navy">White on navy</option><option value="light">Dark on white</option></select></div>
 <div style="flex:1"><label class="l">Font</label><select id="s-font"><option>Segoe UI</option><option>Arial</option><option>Georgia</option><option>Times New Roman</option><option>Verdana</option><option>Calibri</option><option>Candara</option></select></div></div>
 <div class="row"><div style="flex:1"><label class="l">Text position</label><select id="s-align"><option value="center">Centred</option><option value="left">Left</option></select></div>
 <div style="flex:1"><label class="l">Most characters on one screen (when showing several verses)</label><input type="number" id="s-maxch" min="40" max="3000" step="10"></div></div>
 <div class="row"><div style="flex:1"><label class="l">Most characters on one screen in a lower third</label><input type="number" id="s-ltmax" min="40" max="3000" step="10"></div><div style="flex:1"></div></div>
 <label class="l" style="color:var(--ink)"><input type="checkbox" id="s-vnums"> Show verse numbers when several verses are on one screen</label>
 <label class="l" style="color:var(--ink)"><input type="checkbox" id="s-splash"> Show the Sunday Control logo for five seconds when the app starts</label>
 <label class="l" style="color:var(--ink)"><input type="checkbox" id="s-showver"> Show the version name with the reference when more than one version is loaded</label>
  <div style="margin-top:14px;padding-top:10px;border-top:1px solid var(--line)"><label class="l" style="color:var(--ink);margin-top:0"><b>Updates</b></label><div class="kbd" id="updTxt"></div><div class="kbd" style="margin-top:4px">Sunday Control, made by <b>Oladapo Adeniji</b>.</div>
  <div class="row" style="margin-top:6px;align-items:center"><button class="btn sm" id="updNow">Check now</button><label class="l" style="color:var(--ink);margin:0 0 0 8px"><input type="checkbox" id="updAuto"> Tell me when a new version is out</label></div></div>
 </div><div id="set-str" class="hide">
 <h2 style="margin-top:0">Streaming</h2>
 <p class="kbd" style="margin:0 0 4px">Send Sunday Control to OBS or any other streaming software that can show a web page. One address does it all.</p>
 
  <div class="kbd">In OBS: <b>Sources &rarr; + &rarr; Browser</b>, paste this address, and set Width <b>1920</b> and Height <b>1080</b>. Use <b>one</b> source only. The address never changes, and it can only look at the screen, not control anything. OBS must be on this same PC.</div>
  <label class="l">Your OBS address (everything in one)</label><div class="row"><input type="text" id="obsU1" class="lyrform-in" style="flex:1;min-width:0" readonly><button class="btn sm obscp" data-i="obsU1">Copy</button></div>
  <div class="kbd" style="margin-top:8px">It does whatever you choose in the app:<br>&bull; <b>Full screen</b> scripture, lyrics and slides show with the theme background.<br>&bull; <b>Lower third</b> shows only the bar, see-through, so your camera stays visible.<br>&bull; <b>Names and titles</b> (lower thirds) appear on top, with no extra address.<br>&bull; When nothing is on screen, or you press Black, the picture is see-through.</div><div class="kbd" id="obsMsg"></div>
 
 </div><div id="set-bib" class="hide">
 <h2 style="margin-top:0">Bible versions</h2><div class="plist" id="s-versions"></div>
 <div class="row" style="margin-top:8px"><input type="text" id="addAbbr" placeholder="Short name for a new version, e.g. NKJV" style="width:260px;padding:8px 10px;border-radius:9px;background:var(--panel2);color:var(--ink);border:1px solid var(--line)"><input type="file" id="bibfile2" style="flex:1"></div><div id="bibmsg2" class="kbd" style="margin-top:4px"></div>
 <div class="kbd" style="margin-top:4px">Only load Bible versions you have the right to use. The KJV is in the public domain; most modern versions are copyrighted.</div>
 </div><div id="set-bk" class="hide">
 <p class="kbd" style="margin:6px 0">Sunday Control saves a backup of your settings, names, scrolling messages, songs, order of service and queue every day, and keeps the last seven. You can also save a copy yourself and keep it on a USB stick or move it to a new computer.</p>
 <div class="row"><button class="btn pri" id="bkExport">Save a copy&hellip;</button><label class="l" style="margin:0;color:var(--ink)"><input type="checkbox" id="bkKeys"> Include my keys (Deepgram, Claude, Gemini). Only if the file stays private.</label></div>
 <div class="row" style="margin-top:12px"><input type="file" id="bkFile" accept=".json,application/json"><button class="btn" id="bkImport">Restore from a copy</button></div>
 <h3 style="margin:16px 0 6px;font-size:14px">Automatic backups</h3><div id="bkList" class="kbd">Loading&hellip;</div>
 <p id="bkMsg" class="kbd" style="margin-top:10px"></p><div class="row hide" id="bkDone"><button class="btn pri" id="bkQuit">Close Sunday Control now</button></div>
 <div class="row" style="margin-top:14px"><button class="btn" id="bkGuide">Open the setup guide</button></div>
 </div><div id="set-sm" class="hide">
 <p class="kbd" style="margin:6px 0">Set this up once: how speech becomes words (Whisper on this computer, or Deepgram online), how quickly words appear, and who writes the notes.</p>
 <div id="smSetup">
    <div style="display:grid;gap:8px;margin-top:10px">
     <div><label class="l">Turn speech into words with</label><select id="sfStt" class="sel"><option value="local">This computer (Whisper: free, works offline)</option><option value="deepgram">Deepgram (online: most accurate)</option></select></div>
     <div id="dgPane" class="hide"><div class="two"><div><label class="l">Deepgram key <span id="sfDKeyS" class="kbd"></span></label><input type="password" id="sfDK" class="lyrform-in" style="width:100%" autocomplete="off" placeholder="paste to set"></div>
      <div><label class="l">Deepgram model</label><input type="text" id="sfDM" class="lyrform-in" style="width:100%" placeholder="nova-3"></div></div>
      <label class="kbd" style="display:block;margin-top:8px"><input type="checkbox" id="sfDS" checked> Show the words as they are spoken (live streaming, faster)</label>
      <p class="kbd" style="margin-top:6px">The sound is sent over the internet to Deepgram while you listen or upload a recording. Nothing is sent when it is switched to This computer. Whisper and ffmpeg below are not needed.</p></div>
     <div class="row"><button class="btn sm" id="smCheck">Check</button><span id="smFinding" class="kbd"></span></div>
     <div class="row lcl"><button class="btn sm" id="smFind">Find them for me</button></div>
     <div class="lcl"><label class="l">Whisper program (whisper-cli.exe)</label><input type="text" id="sfW" class="lyrform-in" style="width:100%" list="smWL" placeholder="C:\whisper.cpp\build\bin\Release\whisper-cli.exe"><datalist id="smWL"></datalist></div>
     <div class="lcl"><label class="l">Whisper model file (ggml-*.bin)</label><input type="text" id="sfM" class="lyrform-in" style="width:100%" list="smML" placeholder="C:\whisper.cpp\models\ggml-small.en.bin"><datalist id="smML"></datalist><p class="kbd" id="smTip" style="margin-top:4px"></p></div>
     <div class="lcl"><label class="l">Model for recordings (optional, can be bigger and slower)</label><input type="text" id="sfMR" class="lyrform-in" style="width:100%" list="smML" placeholder="C:\whisper.cpp\models\ggml-large-v3-turbo.bin"></div>
     <div><label class="l">Words to help it spell right (names, places, church terms)</label><textarea id="sfV" rows="3" class="lyrform-in" style="width:100%" placeholder="Pastor Adeyemi, Lagos, Bethel, Hallelujah, Deuteronomy"></textarea></div>
     <div><label class="l">How quickly words appear</label><select id="sfSpeed" class="sel"><option value="fast">Fast: 3 to 8 seconds (best for scripture)</option><option value="balanced">Balanced: 6 to 15 seconds</option><option value="careful">Careful: 10 to 25 seconds (most accurate)</option></select>
     </div>
     <div class="lcl"><label class="l">ffmpeg (only needed for recordings)</label><input type="text" id="sfF" class="lyrform-in" style="width:100%" list="smFL" placeholder="C:\ffmpeg\bin\ffmpeg.exe"><datalist id="smFL"></datalist></div>
     <div class="two"><div><label class="l">Language</label><input type="text" id="sfL" class="lyrform-in" style="width:100%" list="smLL"><datalist id="smLL"><option value="en"><option value="auto"><option value="es"><option value="fr"><option value="pt"><option value="de"></datalist></div>
      <div class="lcl"><label class="l">Processor threads</label><input type="number" id="sfT" class="lyrform-in" style="width:100%" min="1" max="32"></div></div>
     <label class="l" style="color:var(--ink)"><input type="checkbox" id="sfAI"> Use AI to flag quotes and write the notes</label>
     <div><label class="l">Write notes with</label><select id="sfProv" class="sel"><option value="claude">Claude (paid key)</option><option value="gemini">Gemini (free key)</option><option value="ollama">Ollama (free, on this computer)</option></select></div>
     <div id="pvClaude" class="two"><div><label class="l">Claude key <span id="sfKeyS" class="kbd"></span></label><input type="password" id="sfK" class="lyrform-in" style="width:100%" autocomplete="off" placeholder="paste to set"></div>
      <div><label class="l">Claude model</label><input type="text" id="sfC" class="lyrform-in" style="width:100%"></div></div>
     <div id="pvGemini" class="two hide"><div><label class="l">Gemini key <span id="sfGKeyS" class="kbd"></span></label><input type="password" id="sfGK" class="lyrform-in" style="width:100%" autocomplete="off" placeholder="paste to set"></div>
      <div><label class="l">Gemini model</label><input type="text" id="sfGM" class="lyrform-in" style="width:100%"></div></div>
     <div id="pvOllama" class="two hide"><div><label class="l">Ollama model</label><input type="text" id="sfOM" class="lyrform-in" style="width:100%" placeholder="llama3.2:3b"></div>
      <div><label class="l">Ollama address</label><input type="text" id="sfOU" class="lyrform-in" style="width:100%" placeholder="http://127.0.0.1:11434"></div></div>
     <p class="kbd" id="pvHelp"></p>
     <div id="smCheckOut" class="kbd"></div>
    </div></div></div><div id="set-scr" class="hide">
 <p class="kbd" style="margin:6px 0 12px">Send the <b>Output</b> (the projector) and the <b>Stage screen</b> (the confidence monitor) to the display you choose. They always fill that display. Move the mouse over one and a &#10005; button appears to close it. A display can only be used by one of them: picking it for one takes it off the other.</p>
 <div id="scrNative">
  <div class="scrrow"><input type="checkbox" id="scrOnO" aria-label="Output on"><b>Output</b><select id="scrSelO" class="sel"></select></div>
  <div class="scrrow"><input type="checkbox" id="scrOnS" aria-label="Stage screen on"><b>Stage screen</b><select id="scrSelS" class="sel"></select></div>
  <div class="row" style="margin-top:14px"><button class="btn" id="scrIdent">Show each display&rsquo;s number</button></div>
 </div>
 <p class="kbd" id="scrWeb" style="margin-top:12px">Choosing a display works in the Sunday Control app window. In a web browser, the Output and Stage buttons open an ordinary window that you can move yourself.</p>
</div>
<div id="set-tr" class="hide">
 <p class="kbd" style="margin:0 0 10px">Show the verse, or the preacher&rsquo;s words, in another language on the Output screen. It uses the AI you set up in Sermon setup (a Claude or Gemini key, or Ollama on this computer), so there is no extra key to find.</p>
 <label class="l">Language</label><select id="trLang"><option value="">Off</option></select>
 <label class="kbd" style="display:block;margin-top:12px"><input type="checkbox" id="trScr"> Put the verse in this language under the verse on the screen</label>
 <label class="kbd" style="display:block;margin-top:8px"><input type="checkbox" id="trCap"> Show what the preacher says as captions on the Output (needs listening to be on)</label>
 <label class="l" style="margin-top:8px">Captions go at the</label><select id="trPos" style="max-width:200px"><option value="bottom">Bottom</option><option value="top">Top</option></select>
 <p class="kbd" id="trSt" style="margin-top:12px"></p>
 <div class="row" style="margin-top:6px;align-items:center"><input type="text" id="trTest" style="flex:1;min-width:0" placeholder="Try it: type a sentence"><button class="btn sm" id="trGo">Translate</button></div>
 <p class="kbd" id="trOut" style="margin-top:8px;font-size:15px;color:var(--ink)"></p>
 <p class="kbd" style="margin-top:10px">This is machine translation, so please check it before you rely on it. For scripture, a Bible file in that language (Settings &rarr; Bible versions) is more accurate. If you choose &ldquo;same language&rdquo; the captions are shown without translating.</p>
 <div class="row" style="margin-top:6px"><button class="btn sm" id="trAi">Sermon setup&hellip;</button></div>
</div>
<div id="set-chk" class="hide">
 <p class="kbd" style="margin:6px 0 12px">Checks that everything is ready before the service: Bible, Output screen, ProPresenter, microphone and backups.</p>
 <div class="row" style="align-items:center;gap:12px"><span class="chip" id="chipPre" style="cursor:pointer" title="Check everything before the service"><i></i><span>Pre-service check</span></span><button class="btn pri" id="chkOpen">Open the check</button></div>
</div>
<div id="set-lt" class="hide">
 <p class="kbd" style="margin:6px 0">How name bars, the scripture and lyrics bar and the scrolling text look. The preview is on the Lower thirds tab.</p>
   <div class="two"><div><label class="l">Style</label><select id="ltStyle" class="sel"><option value="bar">Dark bar with a colour edge</option><option value="box">Solid colour box</option><option value="clean">Plain text with an underline</option></select></div>
   <div><label class="l">Colour</label><input type="color" id="ltAcc" style="width:100%;height:36px;border-radius:9px;border:1px solid var(--line);background:var(--panel2)"></div></div>
   <div class="two"><div><label class="l">Side</label><select id="ltPos" class="sel"><option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option></select></div>
   <div><label class="l">Top or bottom</label><select id="ltV" class="sel"><option value="bottom">Bottom of the screen</option><option value="top">Top of the screen</option></select></div></div>
   <label class="l">Distance from the edge: <span id="ltEdgeV">7</span></label><input type="range" id="ltEdge" min="0" max="25" step="1" value="7">
   <div class="two"><div><label class="l">When the text changes (for example Up next &rarr; Sermon)</label><select id="ltFx" class="sel"><option value="roll">Roll up</option><option value="slide">Slide across</option><option value="fade">Fade</option><option value="none">Change instantly</option></select></div>
   <div><label class="l">Effect speed: <span id="ltFxtV">600</span> ms</label><input type="range" id="ltFxt" min="250" max="1500" step="50" value="600"></div></div>
   <label class="l">Hide by itself after (seconds, 0 = stay until I hide it)</label><input type="number" id="ltHold" min="0" max="120" class="lyrform-in" style="width:140px">
   <label class="l">Size: <span id="ltSizeV">100</span>%</label><input type="range" id="ltSize" min="60" max="160" step="5" value="100">
   <p class="kbd" style="margin-top:12px">It slides in over whatever is on the Output screen: scripture, lyrics, slides, a video or a blank screen.</p>
   <h2 style="margin:16px 0 6px;font-size:13px;color:var(--mut)">Scripture and lyrics as a lower third</h2>
   <p class="kbd">Used when <i>Scripture shows as</i> or <i>Lyrics show as</i> is set to Lower third. The live panel on the right shows the result.</p>
   <div class="row" style="margin-top:6px;align-items:center"><span class="kbd" style="flex:0 0 96px">Position</span><div class="seg" id="lwPos"><button data-v="bottom">Bottom</button><button data-v="top">Top</button></div></div>
   <div class="row" style="margin-top:6px;align-items:center"><span class="kbd" style="flex:0 0 96px">Reference</span><div class="seg" id="lwRfPos"><button data-v="below">Below the text</button><button data-v="above">Above the text</button></div></div>
   <div class="row" style="margin-top:6px;align-items:center"><span class="kbd" style="flex:0 0 96px">Reference side</span><div class="seg" id="lwRfAl"><button data-v="left">Left</button><button data-v="center">Centre</button><button data-v="right">Right</button></div></div>
   <label class="l">Reference size: <span id="lwRfSzV">60</span>% of the verse text</label><input type="range" id="lwRfSz" min="25" max="150" step="5" value="60">
   <label class="l">Distance from the edge: <span id="lwEV">4</span></label><input type="range" id="lwE" min="0" max="15" step="1" value="4">
   <label class="l">Height of the bar: <span id="lwHV">20</span>% of the screen</label><input type="range" id="lwH" min="10" max="45" step="1" value="20">
   <label class="l">How solid the bar is: <span id="lwOV">86</span>% (lower lets more of the picture show through)</label><input type="range" id="lwO" min="0" max="100" step="2" value="86">
   <h2 style="margin:16px 0 6px;font-size:13px;color:var(--mut)">Scrolling text look</h2>
   <div class="row" style="margin-top:6px;align-items:center"><span class="kbd" style="flex:0 0 96px">Position</span><div class="seg" id="tkPos"><button data-v="bottom">Bottom</button><button data-v="top">Top</button></div></div>
   <label class="l">Speed: <span id="tkSpV">5</span> (1 slow, 10 fast)</label><input type="range" id="tkSp" min="1" max="10" step="1" value="5">
   <label class="l">Size: <span id="tkSzV">100</span>%</label><input type="range" id="tkSz" min="60" max="160" step="5" value="100">
   <div class="two"><div><label class="l">Text colour</label><input type="color" id="tkCol" style="width:100%;height:36px;border-radius:9px;border:1px solid var(--line);background:var(--panel2)"></div>
   <div><label class="l">Bar colour</label><input type="color" id="tkBg" style="width:100%;height:36px;border-radius:9px;border:1px solid var(--line);background:var(--panel2)"></div></div>
   <label class="l">How solid the bar is: <span id="tkOpV">90</span>%</label><input type="range" id="tkOp" min="0" max="100" step="2" value="90">
   <h2 style="margin:14px 0 6px;font-size:13px;color:var(--mut)">For your livestream</h2>
   <p class="kbd">In OBS (or similar), add a <b>Browser source</b> with this address. This is the same single address as in Settings &rarr; Streaming. Names appear on it as a see-through lower third over your camera.</p>
   <div class="row"><input type="text" id="ltUrl" class="lyrform-in" style="flex:1;min-width:0" readonly><button class="btn sm" id="ltCopy">Copy</button></div>

</div><div id="set-thm" class="hide">
 <p class="kbd" style="margin:6px 0">Pick a theme on the left, design it on the preview in the middle, and fine-tune it on the right. (When scripture goes to ProPresenter, ProPresenter&rsquo;s own message design is used instead.)</p>
 <div class="thgrid"><div class="thcA"><div class="plist" id="thList"></div><div class="row" style="margin-top:8px"><button class="btn sm" id="thNew">+ New theme</button></div></div>
  <div class="thcB"><div><div class="row" style="margin-bottom:6px;align-items:center"><span class="kbd">Design for</span><div class="seg" id="thMode"><button data-m="full" class="on">Full screen</button><button data-m="lw">Lower third bar</button></div></div>
   <div class="thprev" id="thPrev"><div id="thDim"></div><div id="thLB" class="thlay2" style="z-index:0"></div><div id="thIn"><div id="thBox"><div id="thTxt" style="width:100%">For God so loved the world, that He gave His only begotten Son, that whoever believes in Him should not perish but have everlasting life.</div></div><div id="thRef">John 3:16</div></div><div id="thLF" class="thlay2" style="z-index:2"></div><div class="thcv" id="thCv"></div></div>
   <div class="thprevl hide" id="thPrevL"><div id="thLBl" class="thlay2" style="z-index:0"></div><div id="thTxtL">For God so loved the world, that He gave His only begotten Son.</div><div id="thLFl" class="thlay2" style="z-index:2"></div><div class="thcv" id="thCvL"></div></div></div>
   <details class="keys" id="thDes" open><summary>Shapes, text, pictures and videos</summary>
    <div class="kbd" style="margin:6px 0">Add items, then drag them on the preview. Drag the corners to resize. Each item can sit behind or in front of the words.</div>
    <div class="row" id="thTools"><button class="btn sm" data-add="shape">+ Shape</button><button class="btn sm" data-add="text">+ Text</button><button class="btn sm" data-add="pic">+ Picture</button><button class="btn sm" data-add="vid">+ Video</button><button class="btn sm" id="thAreaBtn" title="Move and resize the area where the verse and its reference appear">Verse area</button></div>
    <div id="thItems" class="plist" style="margin-top:8px;max-height:22vh;overflow:auto"></div></details></div>
  <div class="thcC"><div class="row"><button class="btn pri" id="thUse" title="Put this theme on the Output screen">Use this theme</button><button class="btn sm" id="thCopy">Make a copy to edit</button><button class="btn sm" id="thDel">Delete</button><button class="btn sm" id="thExp" title="Save this theme as a file you can share">Export</button><button class="btn sm" id="thImp" title="Add a theme from a file">Import</button><input type="file" id="thImpF" accept=".json,.sctheme,application/json" class="hide"><span id="thMsg" class="kbd"></span></div>
   <div id="thProps" class="thprops"></div><div class="thform" id="thForm"></div></div></div></div>
 <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn pri" id="s-save">Save</button><button class="btn" id="s-close">Close</button></div></dialog>

<dialog id="rsd"><h2>Order of service</h2>
 <div class="kbd">One row per item: a title, how many minutes it should take, and (optional) the planned start time of the first item, like 06:00.</div>
 <div id="rsrows"></div><div class="row" style="margin-top:6px"><button class="btn sm" id="rsadd">+ Add item</button></div>
 <label class="l">Or paste your programme and I will work it out (lines like <i>6:00am - 6:03am Opening prayer</i> or <i>Praise and worship - 30 min</i>)</label>
 <textarea id="rspaste" rows="4"></textarea><div class="row" style="margin-top:6px"><button class="btn sm" id="rsimport">Read the pasted lines</button></div>
 <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn pri" id="rssave">Save</button><button class="btn" id="rsclose">Close</button></div></dialog>

<dialog id="scrd"><h2 id="scrdT">Choose a screen</h2><p class="kbd">It will fill the whole display. Press &#10005; (it appears when you move the mouse) to close it.</p><div id="scrdList"></div>
 <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" id="scrdId">Show each display&rsquo;s number</button><button class="btn" id="scrdX">Cancel</button></div></dialog>
<dialog id="pfd"><h2>Pre-service check</h2><p class="kbd" id="pfSum">Checking&hellip;</p><div id="pfList"></div>
 <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" id="pfGuide">Setup guide</button><button class="btn pri" id="pfRun">Check again</button><button class="btn" id="pfClose">Close</button></div></dialog>
<dialog id="fsd"><h2>Let&rsquo;s get ready for Sunday</h2><p class="kbd">Five quick things. Each shows a tick when it is done.</p><div id="fsList"></div>
 <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" id="fsPre">Run the pre-service check</button><button class="btn pri" id="fsDone">Done</button></div></dialog>
<dialog id="remd"><h2>Control from a phone</h2>
 <p>Your phone must be on the same Wi-Fi as this computer. Turning this on lets devices on the Wi-Fi that have the link below control the scripture screen and timer (nothing else).</p>
 <div class="row"><button class="btn pri" id="lanon">Turn on</button><button class="btn" id="lanoff">Turn off</button></div>
 <div id="lanurl" style="margin-top:10px;word-break:break-all"></div>
 <p class="kbd">Type that address into the phone's browser. Windows may ask you to allow network access the first time &mdash; choose Allow on Private networks.</p>
 <div class="row" style="justify-content:flex-end"><button class="btn" id="remclose">Close</button></div></dialog>

<div class="view hide" id="v-sld"><div class="cols2 sldw"><div class="col"><section class="panel grow"><div class="ph"><div class="seg cswitch"><button data-go="lyr">Songs</button><button data-go="sld" class="on">Slides</button></div><div class="seg" id="sldMode"><button data-m="p" class="on">&#9654; Present</button><button data-m="e">&#9998; Edit</button></div></div><div class="pb">
 <div class="row"><select id="sldDeck" class="sel" style="min-width:230px"></select><button class="btn sm" id="sldNew">+ New deck</button><button class="btn sm" id="sldPpt" title="Make a deck from a PowerPoint (.pptx) file. Each slide shows the way it looks in PowerPoint.">Import PowerPoint&hellip;</button><input type="file" id="sldPptFile" accept=".pptx" class="hide"><button class="btn sm" id="sldRen">Rename</button><button class="btn sm" id="sldDup">Duplicate</button><button class="btn sm" id="sldDel">Delete deck</button><span id="sldMsg" class="kbd"></span></div>
 <div class="kbd" id="sldHelp" style="margin:8px 0">Click a slide to put it on the screen. Then use <kbd>&rarr;</kbd> and <kbd>&larr;</kbd> to move through the deck.</div>
 <div class="row hide" id="sldTools"><button class="btn sm" id="sldAdd">+ Slide</button><button class="btn sm" id="sldAddPic">+ Picture slide</button><button class="btn sm" id="sldPaste">Paste text&hellip;</button></div>
 <div class="hide" id="sldPasteBox" style="margin:8px 0"><textarea id="sldPasteTxt" rows="6" placeholder="Paste your text here. A blank line starts a new slide."></textarea><div class="row" style="margin-top:6px"><button class="btn pri sm" id="sldPasteGo">Make slides</button><button class="btn sm" id="sldPasteX">Cancel</button></div></div>
 <div id="sldBody"><div id="sldGrid" class="sldgrid"></div><div id="sldForm" class="sldform hide"></div></div>
 </div></section></div></div></div>
<div class="view hide" id="v-lyr"><div class="cols2 lyrw">
 <div class="col"><section class="panel grow"><div class="ph"><div class="seg cswitch"><button data-go="lyr" class="on">Songs</button><button data-go="sld">Slides</button></div><button class="btn sm" id="lyNew">+ New song</button></div><div class="pb">
   <div class="search" style="margin-bottom:8px"><input id="lyQ" type="text" placeholder="Search titles or words&hellip;" autocomplete="off"></div>
   <div id="lyList" class="plist" style="max-height:34vh;overflow:auto"></div>
   <h2 style="margin:14px 0 6px;font-size:13px;color:var(--mut)">Set list <span class="kbd">(Next at the end of a song goes to the next one)</span></h2>
   <div id="lySet" class="plist"></div></div></section></div>
 <div class="col"><section class="panel grow"><div class="ph"><h2 id="lyTitle">Lyrics</h2><div class="seg" id="lyMode"><button data-m="p" class="on">&#9654; Present</button><button data-m="e">&#9998; Edit</button></div></div><div class="pb">
   <div class="row"><span id="lyChips" class="row" style="gap:6px"></span><span id="lyMsg" class="kbd"></span></div>
   <div class="kbd" id="lyHelp" style="margin:8px 0"></div>
   <div id="lyrBody"><div id="lyrGrid" class="sldgrid"></div><div id="lyrForm" class="sldform hide"></div></div>
 </div></section></div></div></div>
<div class="view hide" id="v-cam"><div class="cols2 camw">
 <div class="col"><section class="panel grow"><div class="ph"><h2>Inputs</h2><span id="camStat" class="kbd"></span></div><div class="pb">
   <div class="camprev"><video id="camVid" muted playsinline autoplay></video><div id="camNo" class="kbd">Press <b>Start preview</b> and allow the camera and microphone when your browser asks.</div></div>
   <div class="meter" title="Microphone level"><i id="camMeter"></i></div>
   <div class="row" style="margin:10px 0"><button class="btn pri sm" id="camStart">Start preview</button><button class="btn sm" id="camStopB">Stop preview</button><span id="camMsg" class="kbd"></span></div>
   <label class="l">Camera or capture card</label><select id="camSelV" class="sel"><option value="">Default camera</option></select>
   <label class="l" style="margin-top:8px">Microphone or audio input</label><select id="camSelM" class="sel"><option value="">Default microphone</option></select>
   <p class="kbd" style="margin-top:10px">The list fills in after you start the preview once. A capture card or sound-desk USB input shows here like any other camera or microphone. Your choice is remembered on this computer.</p>
 </div></section></div>
 <div class="col"><section class="panel grow"><div class="ph"><h2>Show on the output screen</h2></div><div class="pb">
   <label class="l">Layout</label><div class="seg" id="camLay"><button data-l="full">Full screen</button><button data-l="corner">In a corner</button><button data-l="audio">Sound only</button></div>
   <div id="camCorW" style="margin-top:10px"><label class="l">Corner</label><div class="seg" id="camCor"><button data-c="tl">Top left</button><button data-c="tr">Top right</button><button data-c="bl">Bottom left</button><button data-c="br">Bottom right</button></div>
     <label class="l" style="margin-top:8px">Size: <span id="camSizeV">30</span>% of the screen width</label><input type="range" id="camSize" min="15" max="60" step="5" value="30"></div>
   <label class="l" style="color:var(--ink);margin-top:10px"><input type="checkbox" id="camMir"> Mirror the picture</label>
   <label class="l" style="color:var(--ink)"><input type="checkbox" id="camAud"> Play the microphone sound through the output screen</label>
   <p class="kbd" style="margin:4px 0 12px">Only use the sound option if the output screen's speakers are away from the microphone, or you will get a loud squeal (feedback).</p>
   <div class="row"><button class="btn pri" id="camOn">&#127909; Put on screen</button><button class="btn" id="camOff">Take off screen</button></div>
   <p class="kbd" id="camHelp" style="margin-top:12px">The camera sits over whatever is showing (scripture, lyrics, slides). <b>Black</b> hides it too. Closing this tab does not stop it; press <b>Take off screen</b>.</p>
 </div></section></div></div></div>
<div class="view hide" id="v-qt"><div class="cols2 qtw">
 <div class="col"><section class="panel grow"><div class="ph"><h2>Add a quote</h2></div><div class="pb">
   <label class="l">Quote</label><textarea id="qtText" rows="4" class="lyrform-in" style="width:100%" placeholder="Type or paste the line the speaker said"></textarea>
   <div class="two"><div><label class="l">Who said it (optional)</label><input type="text" id="qtBy" class="lyrform-in" style="width:100%"></div><div><label class="l">Scripture or source (optional)</label><input type="text" id="qtRef" class="lyrform-in" style="width:100%"></div></div>
   <div class="row" style="margin-top:8px"><button class="btn pri sm" id="qtAdd">Add to the list</button><button class="btn sm" id="qtPaste">Paste from clipboard</button><span id="qtMsg" class="kbd"></span></div>
   <label class="l" style="margin-top:14px">Text size on the screen: <span id="qtSizeV">100</span>%</label><input type="range" id="qtSize" min="50" max="200" step="5" value="100">
   <div class="row" style="margin-top:12px"><button class="btn sm" id="qtClearOwn">Clear our screen</button><button class="btn sm" id="qtClearPP">Clear ProPresenter</button></div>
   <h2 style="margin:18px 0 6px;font-size:13px;color:var(--mut)">For the sermon notes app</h2>
   <p class="kbd">Give the sermon app this address. It stays the same every time Sunday Control starts, so you only set it once. When it sends a quotable line here, the line appears in the list on its own. It can only add quotes and nothing else.</p>
   <div class="row"><input type="text" id="qtUrl" class="lyrform-in" style="flex:1;min-width:0" readonly><button class="btn sm" id="qtCopy">Copy</button></div>
   <p class="kbd" style="margin-top:6px">Send a POST with JSON like <code>{"text":"...","by":"...","ref":"..."}</code>.</p>
 </div></section></div>
 <div class="col"><section class="panel grow"><div class="ph"><h2>Quotes</h2><div class="seg" id="qtFilt"><button data-f="all" class="on">All</button><button data-f="star">&#9733; Starred</button></div></div><div class="pb"><div id="qtList" class="qtlist"></div></div></section></div></div></div>
<div class="view hide" id="v-lt"><div class="cols2 ltw">
 <div class="col"><section class="panel grow"><div class="ph"><h2>Lower thirds</h2></div><div class="pb">
   <div class="ltstat" id="ltStat"><span id="ltStatT" style="flex:1">Nothing on the screen.</span><button class="btn sm pri hide" id="ltHide">Hide</button></div>
   <div class="two"><div><label class="l">Name (first line)</label><input type="text" id="ltL1" class="lyrform-in" style="width:100%" placeholder="e.g. Pastor John Smith"></div><div><label class="l">Title (second line, optional)</label><input type="text" id="ltL2" class="lyrform-in" style="width:100%" placeholder="e.g. Senior Pastor"></div></div>
   <div class="row" style="margin-top:8px"><button class="btn live sm" id="ltNow">Show now</button><button class="btn sm" id="ltSave">Save to the list</button><button class="btn sm hide" id="ltCancel">Cancel edit</button><span id="ltMsg" class="kbd"></span></div>
   <h2 style="margin:16px 0 6px;font-size:13px;color:var(--mut)">Your list</h2><div id="ltList"></div>
   <h2 style="margin:22px 0 6px;font-size:15px">Scrolling text</h2>
   <p class="kbd" style="margin:0 0 8px">A line of text that scrolls across the top or bottom of the Output screen, for announcements, welcome messages or giving details.</p>
   <div class="ltstat" id="tkStat"><span id="tkStatT" style="flex:1">Nothing scrolling.</span><button class="btn sm pri hide" id="tkHide">Hide</button></div>
   <textarea id="tkText" class="lyrform-in" rows="2" style="width:100%;resize:vertical" maxlength="400" placeholder="e.g. Welcome to church! Please switch off your phones. Tea and coffee after the service."></textarea>
   <div class="row" style="margin-top:8px"><button class="btn live sm" id="tkNow">Show now</button><button class="btn sm" id="tkSave">Save to the list</button><button class="btn sm hide" id="tkCancel">Cancel edit</button><span id="tkMsg" class="kbd"></span></div>
   <div id="tkList" style="margin-top:10px"></div>
 </div></section></div>
 <div class="col"><section class="panel grow"><div class="ph"><h2>How it looks</h2></div><div class="pb">
   <div class="ltprev" id="ltPrevBox"><div id="ltPrev" class="ltroot on"></div></div>
   <p class="kbd" style="margin:8px 0 0">Style, colour, position, size and the scrolling-text look are in Settings.</p>
   <div class="row" style="margin-top:12px"><button class="btn sm" id="ltOpenSet">Change how it looks (Settings)&hellip;</button></div>
 </div></section></div></div></div>
<div class="view hide" id="v-sm"><div class="cols2 smw">
 <div class="col"><section class="panel grow"><div class="ph"><h2>Listen</h2><span id="smStat" class="kbd"></span></div><div class="pb">
   <label class="l">Microphone or sound-desk input</label><select id="smMic" class="sel"><option value="">Default microphone</option></select>
   <div class="meter" style="margin:8px 0"><i id="smMeter"></i></div>
   <div class="row"><button class="btn pri" id="smStart">&#127908; Start listening</button><button class="btn" id="smStop">Stop</button></div>
   <p class="kbd" style="margin:6px 0 12px">Words appear in about 10 to 20 seconds. Best with a feed from the sound desk rather than a room microphone.</p>
   <label class="l">Or transcribe a recording</label>
   <div class="row"><button class="btn sm" id="smFileBtn">Choose a recording&hellip;</button><input type="file" id="smFile" accept="audio/*,video/*,.mp3,.m4a,.wav,.mp4,.mov,.aac,.ogg,.flac,.webm" class="hide"><span id="smFileMsg" class="kbd"></span></div>
   <div class="prog hide" id="smProgW"><i id="smProg"></i></div>
   <details class="opts" style="margin-top:14px"><summary><span>Scripture the preacher calls</span></summary>
      <p class="kbd" style="margin:0 0 8px">While you are listening, a reference spoken out loud (like &ldquo;John 3:16&rdquo;) can open by itself. If the preacher reads or retells a verse without naming it, the app suggests it and waits for you.</p>
   <div class="two"><div><label class="l">A reference spoken out loud</label><select id="hrRef" class="sel"><option value="auto">Open it on screen straight away</option><option value="ask">Ask me first</option><option value="off">Do nothing</option></select></div>
   <div><label class="l">Verse read or retold, no reference</label><select id="hrTxt" class="sel"><option value="ask">Ask me first</option><option value="off">Do nothing</option></select></div></div>
   <div class="row" style="margin-top:8px"><input type="text" id="hrTry" class="lyrform-in" style="flex:1;min-width:0" placeholder="Try it: type what a preacher might say"><button class="btn sm" id="hrGo">Try</button></div>
   <p id="hrMsg" class="kbd" style="margin:4px 0 8px"></p>
   </details>
   <div id="hrList"></div>
   <p id="smErr" class="msg" style="margin-top:10px"></p>
   <div class="row" style="margin-top:14px"><button class="btn sm" id="smClear">Clear everything</button><button class="btn sm" id="smOpenSet">Sermon setup&hellip;</button></div>
   <p class="kbd" id="smLag" style="margin:4px 0 0"></p>
 </div></section></div>
 <div class="col"><section class="panel grow"><div class="ph"><h2>The message</h2><div class="seg" id="smTabs"><button data-p="flag" class="on">&#11088; Flagged</button><button data-p="trans">Transcript</button><button data-p="notes">Notes</button></div></div><div class="pb smpb">
   <div id="smFlag"></div><div id="smTrans" class="hide"></div><div id="smNotes" class="hide"></div>
   <div id="smSel" class="smsel hide"><span>Send the selected words:</span><button class="btn pri sm" data-to="own">Our screen</button><button class="btn sm" data-to="pp">ProPresenter</button><button class="btn sm" data-to="both">Both</button><button class="btn sm" data-to="add">+ Quotes</button></div>
 </div></section></div></div></div>
<div class="view hide" id="v-med"><div class="cols2 med"><div class="col"><section class="panel grow"><div class="ph"><h2>Pictures and videos</h2></div><div class="pb">
 <div class="row"><input type="file" id="medFile" multiple accept="image/*,video/mp4,video/webm,.m4v,.ogv"><span id="medBusy" class="kbd"></span></div>
 <div class="row" style="margin-top:6px"><button class="btn" id="medHide">Remove from screen</button>
  <label class="kbd">Size <select id="medFit" class="sel"><option value="contain">Fit inside the screen</option><option value="cover">Fill the screen</option></select></label>
  <span id="medVid" class="row" style="display:none"><button class="btn sm" id="medPause">Pause</button><button class="btn sm" id="medRestart">Restart</button><label class="kbd"><input type="checkbox" id="medLoop"> repeat</label><label class="kbd"><input type="checkbox" id="medSound" checked> sound</label></span><span id="medMsg" class="kbd"></span></div>
 <div class="bgvbox"><b>Video behind the words</b><span class="kbd">A looping video that plays behind scripture and song lyrics on our own Output screen. (It is not sent to ProPresenter.)</span>
  <div class="row" style="margin-top:6px"><select id="bgvSel" class="sel" style="min-width:200px"></select><label class="kbd">Darken <input type="range" id="bgvDim" min="0" max="85" value="35" style="width:120px;vertical-align:middle"> <span id="bgvDimN">35%</span></label></div>
  <div class="row"><label class="kbd"><input type="checkbox" id="bgvScr" checked> Scripture</label><label class="kbd"><input type="checkbox" id="bgvLy" checked> Song lyrics</label><label class="kbd"><input type="checkbox" id="bgvSl" checked> Other slides</label><label class="kbd"><input type="checkbox" id="bgvIdle"> Also when the screen is cleared</label></div>
  <div id="bgvMsg" class="kbd"></div></div>
 <div id="medConv" class="bgvbox hide"></div>
 <div id="medGrid" class="medgrid"></div>
 </div></section></div></div></div>
</div>
<div class="gut" data-g="sb" title="Drag to make the Live output wider or narrower"></div>
<aside id="liveSide"><section class="panel grow livep"><div class="ph"><h2>Live output</h2>
    <div class="seg" id="seg"><button id="vOne">One verse</button><button id="vMany">Several verses</button></div></div><div class="pb">
   <div class="pvrow"><div class="scrwrap"><div class="badge" id="badge"><i></i><span id="badgeT">CLEARED</span></div><div class="screen"><iframe id="pvf"></iframe></div></div>
   <div class="icbar"><button class="btn icbtn" id="clear" data-tip="Clear words (scripture, lyrics, slide). Background and camera stay" aria-label="Clear words"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 20H9l-5-5a2 2 0 0 1 0-2.8l8.5-8.5a2 2 0 0 1 2.8 0l5 5a2 2 0 0 1 0 2.8L12 20"/><path d="M8 10l6 6"/></svg></button><button class="btn icbtn" id="clearBg" data-tip="Clear background (picture or video)" aria-label="Clear background"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M21 16l-5-5-8 8"/><path d="M3 3l18 18"/></svg></button><button class="btn icbtn" id="clearCam" data-tip="Take the camera off the screen" aria-label="Take camera off"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 10l5-3v10l-5-3"/><rect x="2" y="6" width="13" height="12" rx="2"/><path d="M3 3l18 18"/></svg></button><button class="btn icbtn" id="black" data-tip="Black screen (B)" aria-label="Black screen"><svg viewBox="0 0 24 24" width="19" height="19" fill="currentColor"><rect x="3" y="5" width="18" height="14" rx="2.5"/></svg></button></div></div>
   <div class="icbar h"><button class="btn icbtn" id="resume" data-tip="Show again" aria-label="Show again"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg></button><button class="btn icbtn" id="prevScr" data-tip="Previous scripture" aria-label="Previous scripture"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/></svg></button><button class="btn icbtn" id="follow" data-tip="Follow reading: off. Moves to the next verse as the minister reads it (needs Listen on)" aria-label="Follow reading"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4M8 6v12M12 3v18M16 8v8M20 11v2"/></svg></button><button class="btn icbtn" id="iprev" data-tip="Previous queue item" aria-label="Previous queue item"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 15l6-6 6 6"/></svg></button><button class="btn icbtn" id="inext" data-tip="Next queue item" aria-label="Next queue item"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></button><button class="btn icbtn" id="smaller" data-tip="Smaller text" aria-label="Smaller text"><b style="font-size:12px">A&minus;</b></button><button class="btn icbtn" id="bigger" data-tip="Bigger text" aria-label="Bigger text"><b style="font-size:15px">A+</b></button></div>
   <div id="camPill" class="hide camline"><span>&#127909; Camera is on the screen</span><button class="btn sm" id="camPillOff">Take off</button></div>
   <div class="where"><b id="wLab"></b><span id="wSub"></span></div>
<div class="row lay2" style="margin-top:8px"><span class="kbd">Show on</span><div class="seg" id="routeSeg"><button id="rOwn">Our screen</button><button id="rPP">ProPresenter</button><button id="rBoth">Both</button></div></div>
   <div class="row lay2" style="margin-top:8px"><span class="kbd">Display as</span><div class="seg" id="layAll"><button data-v="full">Full screen</button><button data-v="lower">Lower third</button></div></div>
   <span class="hide"><span id="layScr"><button data-v="full"></button><button data-v="lower"></button></span><span id="laySly"><button data-v="full"></button><button data-v="lower"></button></span></span>
   <div id="ppRouteErr" class="msg hide" style="margin-top:6px;font-size:13px"></div>
   <div class="row hide" id="verRow" style="margin-top:8px"><span class="kbd">Bible version</span><select id="verSel" class="sel"></select><span class="kbd">Compare with</span><select id="cmpSel" class="sel"></select></div>
   <div class="navrow"><button class="btn big" id="prev">&#8249; Previous verse</button><button class="btn big pri" id="next">Next verse &#8250;</button></div>
   <details class="keys" id="hlD"><summary>Highlight words on the screen</summary><div class="kbd" style="margin:6px 0">Pick a colour, then tap the words you want highlighted. Only the words you tap are highlighted. Tap a highlighted word again to remove it (tap with another colour to change its colour).</div>
    <div class="row" id="hlSw" style="gap:8px;margin:4px 0 8px;align-items:center"></div>
    <div id="hlWords" style="line-height:2.1;font-size:15px"></div><div class="row" style="margin-top:6px"><button class="btn sm" id="hlClr">Clear highlights</button></div></details>
   <details class="keys"><summary>Keyboard shortcuts</summary><div class="kbd"><kbd>&rarr;</kbd> / <kbd>Space</kbd> / <kbd>PgDn</kbd> next verse &nbsp; <kbd>&larr;</kbd> / <kbd>PgUp</kbd> back &nbsp; <kbd>&darr;</kbd> <kbd>&uarr;</kbd> next / previous queue item &nbsp; <kbd>C</kbd> clear &nbsp; <kbd>B</kbd> black &nbsp; <kbd>/</kbd> search</div></details></div></section></aside></div>

<dialog id="pland" style="max-width:920px"><div class="row" style="justify-content:space-between"><h2 style="margin:0">Set up this service</h2><button class="btn sm" id="planClose">Close</button></div>
 <p class="kbd" style="margin:6px 0">Add this week&rsquo;s Word files (the schedule, the exhortation, the testimonies, sermon notes&hellip;). I will read the programme and the scriptures, and set up the service order and the queue for you. You see everything first and choose what to keep.</p>
 <div class="row"><input type="file" id="planFile" accept=".docx,.txt" multiple><button class="btn sm" id="planClear">Remove all files</button></div>
 <div id="planFiles" class="kbd" style="margin-top:6px"></div>
 <div class="row hide" id="planDayRow" style="margin-top:8px"><label class="kbd">Which day?</label><select id="planDay" class="sel"></select><label class="kbd"><input type="checkbox" id="planIntro" checked> include the introduction scriptures</label></div>
 <div id="planNotes" class="kbd" style="margin-top:8px"></div>
 <div id="planBody" style="max-height:48vh;overflow:auto;margin-top:6px"></div>
 <div class="hide" id="planApply" style="margin-top:10px"><div class="row"><label class="kbd"><input type="checkbox" id="planRQ" checked> Replace what is in the queue</label><label class="kbd"><input type="checkbox" id="planRR" checked> Replace the service order</label><span style="flex:1"></span><button class="btn pri" id="planGo">Set up this service</button></div><div id="planDone" class="kbd" style="margin-top:6px"></div></div></dialog>





<dialog id="impd"><div class="row" style="justify-content:space-between"><h2 style="margin:0">Import scriptures</h2><button class="btn sm" id="impClose">Close</button></div>
 <div class="tabs2" id="impTabs"><button data-t="paste" class="on">Paste notes</button><button data-t="file">Word file</button></div>
 <div id="imp-paste"><textarea id="impText" rows="7" placeholder="Paste the sermon notes, or any text that mentions scriptures&hellip;"></textarea><div class="row" style="margin-top:8px"><button class="btn pri" id="impFind">Find the scriptures</button></div></div>
 <div id="imp-file" class="hide"><input type="file" id="impFile" accept=".docx,.txt"><div class="row" style="margin-top:8px"><label class="kbd">Which part?</label><select id="impDay" style="flex:1"></select></div>
  <label class="kbd" style="display:block;margin-top:6px"><input type="checkbox" id="impIntro" checked> Include the introduction scriptures</label></div>
 <div id="impInfo" class="kbd" style="margin-top:12px"></div><div id="impRes" style="max-height:44vh;overflow:auto"></div>
 <div class="row" style="margin-top:10px;justify-content:flex-end"><button class="btn sm" id="impAll">Select all</button><button class="btn sm" id="impNone">Select none</button><button class="btn pri" id="impAdd">Add to queue</button></div></dialog>

<script>
__COMMON__
if(localStorage.getItem('sc-theme')!=='dark')document.documentElement.classList.add('light');
$('#themeBtn').onclick=()=>{const l=document.documentElement.classList.toggle('light');localStorage.setItem('sc-theme',l?'light':'dark');};
/* ---------- search ---------- */
const say=m=>{$('#res').innerHTML=m?'<div class="r e">'+esc(m)+'</div>':'';};
let tmr=null;
$('#q').oninput=()=>{clearTimeout(tmr);tmr=setTimeout(doLookup,220);};
let SR={words:false,results:[]};
const looksLikeWords=q=>!/\d/.test(q)&&q.trim().split(/\s+/).length>=2;
const hl=(text,words)=>{let t=esc(text);const ws=(words||[]).filter(w=>w.length>1);if(!ws.length)return t;
  return t.replace(new RegExp('\\b('+ws.map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|')+')','gi'),'<mark>$1</mark>');};
async function doSearch(q,all){
  const r=await api('/api/search',{q,scope:all?'all':'active'});SR={words:false,results:[]};
  if(!r.ok){say(r.error);return;}SR={words:true,results:r.results};
  if(!r.results.length){$('#res').innerHTML='<div class="r">No verse contains those words. Try fewer or shorter words.</div>';return;}
  $('#res').innerHTML=`<div class="kbd" style="margin-bottom:6px">${r.total} verse${r.total>1?'s':''} contain${r.total>1?'':'s'} these words${r.total>r.results.length?' (showing the best '+r.results.length+')':''}.`+
    (r.multi?` <label><input type="checkbox" id="schAll" ${all?'checked':''}> all versions</label>`:'')+` Press <kbd>Enter</kbd> to show the first.</div>`+
    r.results.map((x,i)=>`<div class="r sr"><b>${esc(x.label)}</b> <small>${esc(x.ver)}</small><p>${hl(x.text,r.words)}</p><div class="row"><button class="btn sm pri" data-sh="${i}">Show</button><button class="btn sm" data-sq="${i}">Queue</button></div></div>`).join('');
  const lab=x=>x.label+(x.vid!==r.active?' '+x.ver:'');
  $$('#res [data-sh]').forEach(b=>b.onclick=async()=>{const x=r.results[+b.dataset.sh],e=await api('/api/show',{q:lab(x)});if(!e.ok)say(e.error);});
  $$('#res [data-sq]').forEach(b=>b.onclick=async()=>{const x=r.results[+b.dataset.sq],e=await api('/api/queue/add',{q:lab(x)});if(!e.ok)say(e.error);else b.textContent='\u2713 Queued';});
  const al=$('#schAll');if(al)al.onchange=()=>doSearch(q,al.checked);
  SR.lab=lab;
}
async function doLookup(){
  const q=$('#q').value.trim();if(!q){$('#res').innerHTML='';SR={words:false,results:[]};return;}
  if(looksLikeWords(q)||q.startsWith('?')||q.startsWith('"'))return doSearch(q.replace(/^\?/,''));
  SR={words:false,results:[]};
  const r=await api('/api/lookup',{q});if(!r.ok){if(/not a Bible book|could not understand/i.test(r.error))return doSearch(q);say(r.error);return;}
  $('#res').innerHTML=r.items.map(i=>`<div class="r"><b>${esc(i.label)}</b> <small>${i.count} verse${i.count>1?'s':''}</small><p>${esc(i.preview)}${i.preview.length>=260?'\u2026':''}</p></div>`).join('');
}
async function doShow(add){
  const q=$('#q').value.trim();if(!q)return;
  if(SR.words&&SR.results.length){const x=SR.results[0],ref=SR.lab(x),r0=await api(add?'/api/queue/add':'/api/show',{q:ref});if(!r0.ok){say(r0.error);return;}
    $('#q').value='';SR={words:false,results:[]};$('#res').innerHTML=add?'<div class="r okm">\u2713 Added '+esc(ref)+' to the queue</div>':'';return;}
  const r=await api(add?'/api/queue/add':'/api/show',{q});if(!r.ok){say(r.error);return;}
  $('#q').value='';$('#res').innerHTML=add?'<div class="r okm">\u2713 Added to the queue</div>':'';
}
$('#show').onclick=()=>doShow(false);$('#add').onclick=()=>doShow(true);
$('#q').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();doShow(e.ctrlKey||e.metaKey);}};
/* ---------- screen controls ---------- */
const step=w=>api('/api/step',{what:w}).then(r=>{if(!r.ok)say(r.error);});
$('#next').onclick=()=>step('next');$('#prev').onclick=()=>step('prev');$('#inext').onclick=()=>step('item+');$('#iprev').onclick=()=>step('item-');
var HLSIG='',HLCOLS=['#ffd54a','#7be07b','#ff8fc8','#6fd3ff','#ff9a3c','#c9a7ff'],HLC=(function(){try{return localStorage.getItem('sc-hlc')||HLCOLS[0];}catch(e){return HLCOLS[0];}})();
function hlSwatches(){const bx=$('#hlSw');if(!bx)return;bx.innerHTML=HLCOLS.map(c=>'<button type="button" class="hlsw'+(c===HLC?' sel':'')+'" data-c="'+c+'" style="background:'+c+'" title="'+c+'"></button>').join('')+'<label class="kbd" style="display:flex;align-items:center;gap:6px;margin-left:6px">Other<input type="color" id="hlCustom" value="'+HLC+'" style="width:34px;height:26px;padding:0;border:0;background:none"></label>';}
function hlSet(c){HLC=c;try{localStorage.setItem('sc-hlc',c);}catch(e){}hlSwatches();}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.hlsw');if(b)hlSet(b.dataset.c);});
document.addEventListener('input',e=>{if(e.target&&e.target.id==='hlCustom'){HLC=e.target.value;try{localStorage.setItem('sc-hlc',HLC);}catch(x){}document.querySelectorAll('.hlsw').forEach(z=>z.classList.remove('sel'));}});
function hlTxt(c){const n=parseInt(c.slice(1),16),r=n>>16&255,g=n>>8&255,b=n&255;return (0.299*r+0.587*g+0.114*b)>150?'#111':'#fff';}
$('#hlWords').onclick=e=>{const sp=e.target.closest('.hlw');if(!sp||!sp.dataset.p)return;const m=new Map($('#hlWords')._act||[]);const p=sp.dataset.p;if(m.get(p)===HLC)m.delete(p);else m.set(p,HLC);api('/api/hl',{hl:[...m]});};
$('#hlClr').onclick=()=>api('/api/hl',{hl:[]});hlSwatches();
$('#prevScr').onclick=()=>api('/api/prevscr',{}).then(r=>{if(r&&!r.ok&&typeof toast==='function')toast(r.error);});$('#clear').onclick=()=>api('/api/display',{mode:'blank'});$('#clearBg').onclick=()=>api('/api/clear',{layer:'media'});$('#clearCam').onclick=()=>api('/api/clear',{layer:'cam'});$('#black').onclick=()=>api('/api/display',{mode:'black'});$('#resume').onclick=()=>api('/api/display',{mode:'resume'});
$('#bigger').onclick=()=>api('/api/scale',{delta:.1});$('#smaller').onclick=()=>api('/api/scale',{delta:-.1});
$('#vOne').onclick=()=>api('/api/settings',{view:'verse'});$('#vMany').onclick=()=>api('/api/settings',{view:'group'});
addEventListener('keydown',e=>{
  if(document.querySelector('dialog[open]')||e.ctrlKey||e.metaKey)return;
  const el=e.target,t=el.tagName,typing=t==='TEXTAREA'||t==='SELECT'||(t==='INPUT'&&!['checkbox','radio','button','range','file','color'].includes(el.type));
  if(e.key==='Escape'&&typing){el.blur();return;}
  const emptySearch=el.id==='q'&&!el.value.trim();
  const arrows=['ArrowRight','ArrowLeft','ArrowUp','ArrowDown','PageDown','PageUp'].includes(e.key)||e.key===' ';
  if(typing&&!(e.altKey||(emptySearch&&arrows)))return;
  if(e.key==='ArrowRight'||e.key===' '||e.key==='PageDown'){e.preventDefault();step('next');}
  else if(e.key==='ArrowLeft'||e.key==='PageUp'){e.preventDefault();step('prev');}
  else if(e.key==='ArrowDown'){e.preventDefault();step('item+');}
  else if(e.key==='ArrowUp'){e.preventDefault();step('item-');}
  else if(typing)return;
  else if(e.key==='c'||e.key==='C')api('/api/display',{mode:'blank'});
  else if(e.key==='b'||e.key==='B')api('/api/display',{mode:'black'});
  else if(e.key==='/'){e.preventDefault();mainTab('scr');$('#q').focus();}
});
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');if(b&&!b.closest('dialog'))b.blur();},true);
const openWin=(p,n,title,w,h)=>{if(window.pywebview&&pywebview.api&&pywebview.api.open_window)pywebview.api.open_window(p,title,w,h);else window.open(p,n,'width='+w+',height='+h);};
const SCRN={output:['#openout','Output','/output','sunday_output',1100],stage:['#openstage','Stage screen','/stage','sunday_stage',1000]};
function scrInfo(){const sc=(ST&&ST.screens)||{};return {native:!!sc.native&&(sc.list||[]).length>0,list:sc.list||[],cfg:Object.assign({output:{},stage:{}},(ST&&ST.settings&&ST.settings.scr)||{})};}
const scrNm=(l,id)=>{const d=l.find(x=>x.id===id);return d?'Display '+d.n:'';};
function scrSync(){const I=scrInfo();for(const k in SCRN){const b=$(SCRN[k][0]);if(!b)continue;const c=I.cfg[k]||{},ok=I.list.some(x=>x.id===c.screen),on=I.native&&c.on&&ok,nm=SCRN[k][1];b.classList.toggle('scron',!!on);
    b.dataset.tip=!I.native?'Open the '+nm+' in a window':on?nm+' is on '+scrNm(I.list,c.screen)+'. Click to turn it off':ok?'Turn the '+nm+' on ('+scrNm(I.list,c.screen)+')':'Choose a screen for the '+nm;}
  scrDraw();}
function scrDraw(){const I=scrInfo(),d=$('#setd');if(!$('#scrNative'))return;$('#scrNative').style.display=I.native?'':'none';$('#scrWeb').style.display=I.native?'none':'';if(!I.native)return;
  const ae=document.activeElement&&document.activeElement.id;
  [['O','output'],['S','stage']].forEach(([x,k])=>{const c=I.cfg[k]||{},sel=$('#scrSel'+x),cb=$('#scrOn'+x);
    const key=JSON.stringify(I.list.map(l=>l.id));if(sel.dataset.k!==key){sel.dataset.k=key;sel.innerHTML='<option value="">Choose a screen\u2026</option>'+I.list.map(l=>'<option value="'+esc(l.id)+'">Display '+l.n+' ('+l.w+' \u00d7 '+l.h+')'+(l.main?' \u00b7 main':'')+'</option>').join('');}
    if(ae!==sel.id)sel.value=I.list.some(l=>l.id===c.screen)?c.screen:'';if(ae!==cb.id)cb.checked=!!c.on&&I.list.some(l=>l.id===c.screen);});}
function scrPick(which){const I=scrInfo(),o=which==='output'?'stage':'output',oc=I.cfg[o]||{};
  $('#scrdT').textContent='Choose a screen for the '+SCRN[which][1];
  $('#scrdList').innerHTML=I.list.map(d=>'<button class="scrcard" data-id="'+esc(d.id)+'"><b>Display '+d.n+'</b><span>'+d.w+' \u00d7 '+d.h+(d.main?' \u00b7 main display':'')+'</span>'+(oc.screen===d.id?'<em>Used by the '+SCRN[o][1]+'. It will move off.</em>':'')+'</button>').join('')||'<p class="kbd">No displays found.</p>';
  $('#scrd').dataset.w=which;$('#scrd').showModal();}
function scrToggle(which){const I=scrInfo();
  if(!I.native){const r=SCRN[which];openWin(r[2]+'?t='+T,r[3],'Sunday Control - '+r[1],r[4],640);return;}
  const c=I.cfg[which]||{};
  if(c.on){api('/api/screens/set',{which:which,on:false});return;}
  if(c.screen&&I.list.some(x=>x.id===c.screen)){api('/api/screens/set',{which:which,on:true});return;}
  scrPick(which);}
$('#openout').onclick=()=>scrToggle('output');
$('#scrdList').onclick=async e=>{const b=e.target.closest('.scrcard');if(!b)return;const r=await api('/api/screens/set',{which:$('#scrd').dataset.w,screen:b.dataset.id,on:true});if(r&&r.ok===false)alert(r.error);$('#scrd').close();};
$('#scrdX').onclick=()=>$('#scrd').close();$('#scrdId').onclick=$('#scrIdent').onclick=()=>api('/api/screens/identify',{});
[['O','output'],['S','stage']].forEach(([x,k])=>{$('#scrSel'+x).onchange=async()=>{const r=await api('/api/screens/set',{which:k,screen:$('#scrSel'+x).value});if(r&&r.ok===false)alert(r.error);};
  $('#scrOn'+x).onchange=async()=>{const cb=$('#scrOn'+x);if(cb.checked&&!((scrInfo().cfg[k]||{}).screen)){cb.checked=false;$('#setd').close();scrPick(k);return;}const r=await api('/api/screens/set',{which:k,on:cb.checked});if(r&&r.ok===false){alert(r.error);cb.checked=false;}};});
$('#chkOpen').onclick=()=>{$('#pfd').showModal();pfRun();};
(function(){const inp=$('#smsgIn');const send=t=>{api('/api/stagemsg',{text:t});};
  $('#smsgSend').onclick=()=>{send(inp.value);inp.value='';};inp.addEventListener('keydown',e=>{if(e.key==='Enter'){send(inp.value);inp.value='';}});
  $('#smsgClr').onclick=()=>send('');document.querySelectorAll('.smq').forEach(b=>b.onclick=()=>send(b.textContent));})();
$('#openstage').onclick=()=>scrToggle('stage');
$('#pvf').src='/output?preview=1&t='+T;
$('#quit').onclick=async()=>{if(confirm('Close Sunday Control? The output screen will go blank.')){await fetch('/api/quit?t='+T,{method:'POST',headers:{'X-Token':T}}).catch(()=>{});document.body.innerHTML='<p style="padding:40px;font-size:18px">Closed. You can close this tab.</p>';}};
/* ---------- bible loading, settings, phone ---------- */
async function sendBible(file,msg,abbr){msg.textContent='Reading '+file.name+' ...';
  const r=await fetch('/api/bible/upload?name='+encodeURIComponent(file.name)+'&abbr='+encodeURIComponent(abbr||'')+'&t='+T,{method:'POST',headers:{'X-Token':T},body:file}).then(r=>r.json());
  msg.innerHTML=r.ok?('\u2713 Loaded '+esc(r.abbr)+': '+r.verses.toLocaleString()+' verses in '+r.books+' books.'+(r.missing.length?' Missing: '+esc(r.missing.join(', ')):'')+(r.skipped&&r.skipped.length?' Not placed (unknown book names): '+esc(r.skipped.join(', '))+'.':'')+(r.local?' You can type its own book names too.':'')):('<span class="msg">'+esc(r.error)+'</span>');
  if(r.ok)BR.cache={};}
$('#bibfile').onchange=e=>{const f=e.target.files[0];if(f)sendBible(f,$('#bibmsg'),$('#bibAbbr').value.trim());e.target.value='';};
$('#bibfile2').onchange=e=>{const f=e.target.files[0];if(f)sendBible(f,$('#bibmsg2'),$('#addAbbr').value.trim());e.target.value='';};
function drawVersions(S){
  const box=$('#s-versions');if(!box)return;const v=S.bible.versions||[];
  box.innerHTML=v.length?v.map(x=>`<div class="pi" style="cursor:default"><span class="grow"><b style="min-width:0;color:var(--ink)">${esc(x.abbr)}</b> <small>${esc(x.name)} \u00b7 ${x.verses.toLocaleString()} verses</small>${x.id===S.bible.active?' <small style="color:var(--ok)">\u25cf in use</small>':''}</span>${x.id!==S.bible.active?`<button class="btn sm" data-use="${esc(x.id)}">Use</button>`:''}<button class="btn sm" data-del="${esc(x.id)}">Remove</button></div>`).join(''):'<div class="empty" style="padding:10px">No Bible loaded yet.</div>';
  $$('#s-versions [data-use]').forEach(b=>b.onclick=()=>api('/api/bible/set',{active:b.dataset.use}));
  $$('#s-versions [data-del]').forEach(b=>b.onclick=()=>{if(confirm('Remove this Bible version from the app?'))api('/api/bible/remove',{id:b.dataset.del});});}
$('#setbtn').onclick=()=>{const s=ST.settings;$('#s-theme').innerHTML=allThemes().map(t=>`<option value="${t.id}">${esc(t.name)}</option>`).join('');$('#s-theme').value=s.theme;delete $('#s-theme').dataset.t;$('#s-font').value=s.font;$('#s-align').value=s.align;$('#s-maxch').value=s.maxch;$('#s-ltmax').value=s.lt_maxch||200;$('#s-vnums').checked=s.vnums;$('#s-showver').checked=s.show_version!==false;$('#s-splash').checked=s.splash!==false;drawVersions(ST);setTab('gen');$('#setd').showModal();};
$('#s-close').onclick=()=>$('#setd').close();
function openSet(t){$('#setbtn').click();setTab(t);}
$('#smOpenSet').onclick=()=>openSet('sm');$('#ltOpenSet').onclick=()=>openSet('lt');
function trDraw(){const t=(ST&&ST.tr)||{};const sel=$('#trLang');if(!sel)return;if(sel.options.length<2){Object.keys(t.langs||{}).forEach(k=>{const o=document.createElement('option');o.value=k;o.textContent=k==='same'?'Same language (captions only)':t.langs[k];sel.appendChild(o);});}
  if(document.activeElement!==sel)sel.value=t.lang||'';$('#trPos').value=t.pos||'bottom';$('#trScr').checked=!!t.scr;$('#trCap').checked=!!t.cap;$('#trScr').disabled=!t.lang||t.lang==='same';$('#trCap').disabled=!t.lang;
  $('#trSt').textContent=t.lang&&t.lang!=='same'&&!t.ready?'Translation needs an AI. Press "Sermon setup" below and add a Claude or Gemini key (Gemini has a free one), or set up Ollama.':(t.err?('Last problem: '+t.err):(t.lang?'Ready.':''));}
function setTab(t){$('#set-tr').classList.toggle('hide',t!=='tr');if(t==='tr')trDraw();$('#set-scr').classList.toggle('hide',t!=='scr');$('#set-chk').classList.toggle('hide',t!=='chk');if(t==='scr')scrDraw();$('#setd').classList.toggle('wide',t==='thm');$$('#setTabs button').forEach(b=>b.classList.toggle('on',b.dataset.s===t));$('#set-gen').classList.toggle('hide',t!=='gen');$('#set-str').classList.toggle('hide',t!=='str');$('#set-bib').classList.toggle('hide',t!=='bib');$('#set-thm').classList.toggle('hide',t!=='thm');$('#set-lt').classList.toggle('hide',t!=='lt');$('#set-sm').classList.toggle('hide',t!=='sm');$('#setd').style.maxWidth=t==='thm'?'1040px':'';$('#setd').style.height=t==='thm'?'min(860px,94vh)':'';if(t==='thm')thPick(ST.settings.theme);if(t==='sm')smLoad();$('#set-bk').classList.toggle('hide',t!=='bk');if(t==='bk')bkLoad();if(t==='lt')setTimeout(ltPrev,80);}
$$('#setTabs button').forEach(b=>b.onclick=()=>setTab(b.dataset.s));
$('#trLang').onchange=()=>{const l=$('#trLang').value;api('/api/translate',{lang:l,scr:l&&l!=='same'?$('#trScr').checked:false,cap:!!l&&$('#trCap').checked});};
$('#trPos').onchange=()=>api('/api/translate',{pos:$('#trPos').value});
$('#trScr').onchange=()=>api('/api/translate',{scr:$('#trScr').checked});
$('#trCap').onchange=()=>api('/api/translate',{cap:$('#trCap').checked});
$('#trGo').onclick=async()=>{const q=$('#trTest').value.trim();if(!q)return;$('#trOut').textContent='Translating\u2026';const r=await api('/api/translate',{test:q});$('#trOut').textContent=r.ok?r.text:(r.error||'Could not translate.');};
$('#trAi').onclick=()=>openSet('sm');
$('#s-theme').onchange=()=>{$('#s-theme').dataset.t='1';};
$('#s-save').onclick=async()=>{const th=$('#s-theme');const pl={font:$('#s-font').value,align:$('#s-align').value,maxch:+$('#s-maxch').value||520,lt_maxch:+$('#s-ltmax').value||200,vnums:$('#s-vnums').checked,show_version:$('#s-showver').checked,splash:$('#s-splash').checked};if(th.dataset.t==='1'&&th.value)pl.theme=th.value;await api('/api/settings',pl);$('#setd').close();};
$('#remotebtn').onclick=()=>{drawLan();$('#remd').showModal();};$('#remclose').onclick=()=>$('#remd').close();
$('#lanon').onclick=()=>api('/api/lan',{on:true});$('#lanoff').onclick=()=>api('/api/lan',{on:false});
function drawLan(){if(!ST)return;const l=ST.lan;$('#lanurl').innerHTML=l.on?('<b>Open this on the phone:</b><br>'+esc(l.url)):'Currently off.';$('#lanon').disabled=l.on;$('#lanoff').disabled=!l.on;}
/* ---------- run-sheet editor ---------- */
let rsItems=[],OPEN=-1,AT='scripture',AD={};
const ATYPES=[['scripture','Show a scripture'],['clear_scripture','Clear the scripture screen'],['pp_present','ProPresenter: open a song or presentation'],['pp_look','ProPresenter: switch look'],['pp_macro','ProPresenter: run a macro'],['pp_timer','ProPresenter: control a timer'],['pp_media','ProPresenter: play media'],['pp_clear','ProPresenter: clear the screen'],['pp_stage_msg','Stage screens: show a message'],['pp_stage_clear','Stage screens: hide the message'],['pp_stage_layout','Stage screens: change layout'],['pp_capture','ProPresenter: start / stop the live stream or recording']];
function actLabel(a){const n=a.name||'';return ({scripture:'Scripture '+(a.q||''),clear_scripture:'Clear scripture',pp_present:'Open '+n,pp_look:'Look '+n,pp_macro:'Macro '+n,pp_media:'Play '+n,pp_timer:(a.op||'start')+' timer '+n,pp_clear:'Clear '+(a.layer||'all'),pp_stage_msg:'Stage: '+(a.text||''),pp_stage_clear:'Hide stage message',pp_stage_layout:'Stage layout '+n,pp_capture:(a.op||'start')+' stream / recording'})[a.type]||a.type;}
async function fetchSongs(){
  if(SONGS)return SONGS;const libs=await pp('libraries');if(!libs.ok)return [];let names=walk(libs.data);if(!names.length)names=[{uuid:'Default',name:'Default'}];
  const out=[];for(const l of names){const r=await pp('library',{id:l.uuid});if(r.ok)out.push(...walk(r.data).filter(x=>x.uuid!==l.uuid));}SONGS=out;return out;}
async function adList(t){
  if(AD[t])return AD[t];let out=[];
  if(t==='pp_present')out=(await fetchSongs()).map(x=>({v:x.uuid,n:x.name}));
  else if(t==='pp_look'||t==='pp_macro'||t==='pp_timer'){const r=await pp(t==='pp_look'?'looks':(t==='pp_macro'?'macros':'timers'));out=r.ok?walk(r.data).map(x=>({v:x.uuid,n:x.name})):[];}
  else if(t==='pp_stage_layout'){const sc=await pp('stage_screens'),ly=await pp('stage_layouts');const L=ly.ok?walk(ly.data):[];
    if(sc.ok)walk(sc.data).forEach(x=>L.forEach(l=>out.push({v:x.uuid+'|'+l.uuid,n:x.name+' \u2192 '+l.name})));}
  else if(t==='pp_media'){const r=await pp('media_playlists');if(r.ok)for(const pl of walk(r.data)){const d=await pp('media_playlist',{id:pl.uuid});
    if(d.ok)walk((d.data&&(d.data.items||(d.data.playlist&&d.data.playlist.items)))||d.data).filter(x=>x.uuid!==pl.uuid).forEach(x=>out.push({v:pl.uuid+'|'+x.uuid,n:pl.name+' / '+x.name}));}}
  AD[t]=out;return out;}
function actBox(i){
  const acts=rsItems[i].actions||[];
  return `<div class="actbox">`+(acts.length?acts.map((a,k)=>`<div class="act"><span>\u26a1 ${esc(actLabel(a))}</span><button class="btn sm" data-ar="${i}:${k}">\u2715</button></div>`).join(''):'<div class="kbd">No actions yet. Actions run when this item starts.</div>')+
   `<div class="row" style="margin-top:8px"><select id="aType">${ATYPES.map(t=>`<option value="${t[0]}" ${t[0]===AT?'selected':''}>${t[1]}</option>`).join('')}</select><span id="aTarget" class="row" style="flex:1"></span><button class="btn sm pri" id="aAdd">Add</button></div></div>`;}
async function fillTarget(){
  const wrap=$('#aTarget');if(!wrap)return;AT=$('#aType').value;
  if(AT==='scripture'){wrap.innerHTML='<input type="text" id="aText" placeholder="e.g. John 3:16" style="flex:1">';return;}
  if(AT==='clear_scripture'||AT==='pp_stage_clear'){wrap.innerHTML='';return;}
  if(AT==='pp_stage_msg'){wrap.innerHTML='<input type="text" id="aText" placeholder="e.g. Please wrap up" style="flex:1">';return;}
  if(AT==='pp_capture'){wrap.innerHTML='<select id="aOp"><option value="start">Start</option><option value="stop">Stop</option></select>';return;}
  if(AT==='pp_clear'){wrap.innerHTML='<select id="aSel"><option value="all">Everything</option><option>slide</option><option>media</option><option>messages</option><option>props</option><option>announcements</option></select>';return;}
  if(!ST.pp.enabled){wrap.innerHTML='<span class="msg">Connect ProPresenter first (ProPresenter tools, then Connect).</span>';return;}
  wrap.innerHTML='<span class="kbd">Loading\u2026</span>';const list=await adList(AT);if(!$('#aTarget'))return;
  $('#aTarget').innerHTML=list.length?('<select id="aSel" style="flex:1">'+list.map(o=>`<option value="${esc(o.v)}">${esc(o.n)}</option>`).join('')+'</select>'+(AT==='pp_timer'?'<select id="aOp"><option value="start">Start</option><option value="stop">Stop</option><option value="reset">Reset</option></select>':'')):'<span class="msg">Nothing found in ProPresenter.</span>';}
async function addAction(){
  const it=rsItems[OPEN];it.actions=it.actions||[];const t=AT,a={type:t};
  if(t==='scripture'){const q=($('#aText').value||'').trim();if(!q)return;const r=await api('/api/lookup',{q});if(!r.ok){alert(r.error);return;}a.q=q;a.name=q;}
  else if(t==='pp_clear'){a.layer=$('#aSel').value;}
  else if(t==='pp_stage_msg'){const x=($('#aText').value||'').trim();if(!x)return;a.text=x;}
  else if(t==='pp_stage_clear'){}
  else if(t==='pp_capture'){a.op=$('#aOp').value;if(!confirm('This will '+a.op+' the live stream / recording automatically when the item starts. Add it?'))return;}
  else if(t==='pp_stage_layout'){const sel=$('#aSel');if(!sel)return;a.name=sel.options[sel.selectedIndex].text;const p=sel.value.split('|');a.screen=p[0];a.layout=p[1];}
  else if(t!=='clear_scripture'&&t!=='pp_stage_clear'){const sel=$('#aSel');if(!sel)return;a.name=sel.options[sel.selectedIndex].text;
    if(t==='pp_media'){const p=sel.value.split('|');a.playlist=p[0];a.item=p[1];}else a.id=sel.value;if(t==='pp_timer')a.op=$('#aOp').value;}
  it.actions.push(a);drawRs();}
function drawRs(){
  $('#rsrows').innerHTML=rsItems.map((it,i)=>`<div class="rsitem"><div class="rs"><input type="text" data-i="${i}" data-f="title" value="${esc(it.title)}" placeholder="Title">
   <input type="text" data-i="${i}" data-f="min" value="${it.min}" placeholder="minutes"><input type="text" data-i="${i}" data-f="start" value="${esc(it.start||'')}" placeholder="start 06:00">
   <span><button class="btn sm" data-up="${i}">\u2191</button> <button class="btn sm" data-rm="${i}">\u2715</button></span></div>
   <div class="rsacts"><button class="btn sm ${OPEN===i?'on':''}" data-ac="${i}">\u26a1 Actions (${(it.actions||[]).length})</button><span class="kbd">${esc((it.actions||[]).map(actLabel).join('  \u2192  '))}</span></div>${OPEN===i?actBox(i):''}</div>`).join('');
  $$('#rsrows input[data-i]').forEach(inp=>inp.oninput=()=>{rsItems[+inp.dataset.i][inp.dataset.f]=inp.value;});
  $$('#rsrows [data-rm]').forEach(b=>b.onclick=()=>{rsItems.splice(+b.dataset.rm,1);OPEN=-1;drawRs();});
  $$('#rsrows [data-up]').forEach(b=>b.onclick=()=>{const i=+b.dataset.up;if(i>0){[rsItems[i-1],rsItems[i]]=[rsItems[i],rsItems[i-1]];OPEN=-1;drawRs();}});
  $$('#rsrows [data-ac]').forEach(b=>b.onclick=()=>{OPEN=OPEN===+b.dataset.ac?-1:+b.dataset.ac;drawRs();});
  $$('#rsrows [data-ar]').forEach(b=>b.onclick=()=>{const [i,k]=b.dataset.ar.split(':').map(Number);rsItems[i].actions.splice(k,1);drawRs();});
  if($('#aType')){$('#aType').onchange=fillTarget;$('#aAdd').onclick=addAction;fillTarget();}}
$('#editrs').onclick=()=>{rsItems=JSON.parse(JSON.stringify(ST.runsheet.items));if(!rsItems.length)rsItems=[{title:'',min:5,start:'',actions:[]}];OPEN=-1;AD={};drawRs();$('#rsd').showModal();};
$('#rsadd').onclick=()=>{rsItems.push({title:'',min:5,start:'',actions:[]});drawRs();};$('#rsclose').onclick=()=>$('#rsd').close();
$('#rsimport').onclick=async()=>{const r=await api('/api/runsheet',{text:$('#rspaste').value});if(r.ok)$('#rsd').close();};
$('#rssave').onclick=async()=>{await api('/api/runsheet',{items:rsItems});$('#rsd').close();};
/* ---------- timer ---------- */
const tcmd=(cmd,extra)=>api('/api/timer',Object.assign({cmd},extra||{})).then(r=>{if(!r.ok)alert(r.error);});
$('#tstart').onclick=()=>tcmd('start');$('#tnext').onclick=()=>tcmd('next');$('#tprev').onclick=()=>tcmd('prev');
$('#tplus').onclick=()=>tcmd('extend',{sec:60});$('#tminus').onclick=()=>tcmd('extend',{sec:-60});
$('#treset').onclick=()=>{if(confirm('Reset the timer?'))tcmd('reset');};
function drawTimer(){
  if(!ST)return;const now=nowMs(),I=timerInfo(ST,now),items=I.items;
  $('#chipClock').textContent=fmtDate(now)+'  \u00b7  '+fmtClock(now);
  {const m=(ST.smsg&&ST.smsg.text)||'';const e=$('#smsgNow');if(e)e.textContent=m?('On the stage screen now: '+m):'';}
  $('#tsub').textContent=items.length?(items.length+' items'):'no order of service yet';
  const running=I.started&&!I.finished;$('#tbig').classList.toggle('hide',!running);$('#chipTimer').classList.toggle('hide',!running);
  if(running){$('#ttitle').textContent=I.cur.title;$('#big').textContent=fmtDur(I.remaining);
    const cls=I.remaining<0?'over':(I.remaining<60?'low':'ok');$('#big').className=cls;
    $('#bari').style.width=Math.max(0,Math.min(100,I.elapsed/I.dur*100))+'%';$('#bari').style.background=cls==='over'?'var(--err)':(cls==='low'?'var(--warn)':'var(--ok)');
    $('#tstatus').textContent=behindText(I.behind)+' \u00b7 ends about '+fmtHM(I.endEst)+(I.next?' \u00b7 next: '+I.next.title:'');
    $('#chipTimer').textContent=I.cur.title+'  '+fmtDur(I.remaining);}
  $('#tstart').textContent=I.started?'Restart':'Start service';
}
function drawTimerList(){
  const I=timerInfo(ST,nowMs());
  $('#tlist').innerHTML=I.items.map((it,i)=>{const cls=I.started&&i<I.idx?'done':(i===I.idx?'cur':''),n=(it.actions||[]).length;
   return `<div class="tl ${cls}"><span style="width:16px">${i<I.idx?'\u2713':(i===I.idx?'\u25b6':'')}</span><span>${esc(it.title)}</span><small>${it.min} min${it.start?' \u00b7 '+esc(it.start):''}</small>${n?`<button class="btn sm" data-run="${i}" title="Run this item's actions now">\u26a1 ${n}</button>`:''}</div>`;}).join('');
  $$('#tlist [data-run]').forEach(b=>b.onclick=()=>tcmd('run',{idx:+b.dataset.run}));
  $('#tevents').innerHTML=(ST.events&&ST.events.length)?('<div class="kbd" style="margin-bottom:2px">Recent actions</div>'+ST.events.slice(0,6).map(e=>`<div class="ev"><span class="${e.ok?'ok':'no'}">${e.ok?'\u2713':'\u2717'}</span><span style="flex:1">${esc(e.detail)} <small>${esc(e.title)}${e.note?' \u00b7 '+esc(e.note):''}</small></span><small>${e.t}</small></div>`).join('')):'';
}
const tOpts=()=>api('/api/timer',{cmd:'options',auto:$('#tAuto').checked,rehearsal:$('#tRehearse').checked,stage_warn:$('#tStage').checked});
$('#tAuto').onchange=tOpts;$('#tRehearse').onchange=tOpts;$('#tStage').onchange=tOpts;
/* ---------- chapter browser ---------- */
const BR={b:null,c:null,cache:{},chapters:[],last:null};
async function getChapter(b,c){const vid=(ST.live&&ST.live.vid)||ST.bible.active||'';const k=vid+'|'+b+'|'+c;if(BR.cache[k])return BR.cache[k];
  const r=await fetch(`/api/chapter?b=${encodeURIComponent(b)}&c=${c}&v=${encodeURIComponent(vid)}&t=${T}`).then(r=>r.json()).catch(()=>({ok:false}));if(r.ok)BR.cache[k]=r;return r.ok?r:null;}
async function drawChapter(){
  if(!BR.b)return;const d=await getChapter(BR.b,BR.c);if(!d)return;BR.chapters=d.chapters;
  $('#chTitle').textContent=BR.b+' '+BR.c;
  const L=ST.live,on=L.mode==='scripture'&&L.book===BR.b;
  const cur=new Set(on?L.text.map(v=>v.c+':'+v.n):[]);
  const inPass=(c,n)=>on&&L.pstart&&(c>L.pstart[0]||(c===L.pstart[0]&&n>=L.pstart[1]))&&(c<L.pend[0]||(c===L.pend[0]&&n<=L.pend[1]));
  const list=$('#vlist'),top=list.scrollTop;
  list.innerHTML=d.verses.map(v=>`<div class="v ${cur.has(BR.c+':'+v.n)?'cur':''} ${inPass(BR.c,v.n)?'pass':''}" data-n="${v.n}"><b>${v.n}</b><span>${esc(v.t)}</span></div>`).join('');
  list.scrollTop=top;const c=$('#vlist .v.cur');if(c)c.scrollIntoView({block:'nearest'});
  $$('#vlist .v').forEach(el=>el.onclick=()=>api('/api/goto',{book:BR.b,c:BR.c,n:+el.dataset.n}));
}
function chapStep(d){const i=BR.chapters.indexOf(BR.c);const j=i+d;if(j>=0&&j<BR.chapters.length){BR.c=BR.chapters[j];drawChapter();}}
$('#chPrev').onclick=()=>chapStep(-1);$('#chNext').onclick=()=>chapStep(1);
/* ---------- ProPresenter ---------- */
const pp=(a,extra)=>api('/api/pp',Object.assign({a},extra||{}));
const ppErr=r=>{if(!r.ok)alert(r.error);return r.ok;};
function walk(o,out=[]){
  if(Array.isArray(o)){o.forEach(x=>walk(x,out));}
  else if(o&&typeof o==='object'){
    if(o.id&&typeof o.id==='object'&&(o.id.uuid||o.id.name))out.push({uuid:o.id.uuid||o.id.name,name:o.id.name||'(unnamed)',type:o.type||o.field_type||'',raw:o});
    else if(o.uuid&&o.name&&typeof o.uuid==='string')out.push({uuid:o.uuid,name:o.name,type:o.type||'',raw:o});
    for(const k in o){if(k!=='id')walk(o[k],out);}
  }return out;}
$('#ppOpen').onclick=()=>openPP('songs');$('#chipPP').onclick=()=>openPP(ST&&ST.pp.enabled?'songs':'connect');
$('#ppPrev').onclick=()=>pp('prev').then(ppErr);$('#ppNextBtn').onclick=()=>pp('next').then(ppErr);
$('#ppClearSlide').onclick=()=>pp('clear',{layer:'slide'}).then(ppErr);$('#ppClearAll').onclick=()=>pp('clear_all').then(ppErr);
function setRoute(r){if(r!=='own'&&!ST.pp.enabled){openPP('connect');alert('Set up the ProPresenter connection first.');return;}pp('config',{route:r});}
$('#rOwn').onclick=()=>setRoute('own');$('#rPP').onclick=()=>setRoute('pp');$('#rBoth').onclick=()=>setRoute('both');
function openPP(t){mainTab('pp');ppTab(t);}
$$('#ppTabs button').forEach(b=>b.onclick=()=>ppTab(b.dataset.t));
async function ppTab(t){PPT=t;
  $$('#ppTabs button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));$$('.pptab').forEach(d=>d.classList.toggle('hide',d.id!=='pp-'+t));
  if(t==='board')loadBoard();else if(t==='stage')loadStage();else if(t==='check'){}else if(t==='songs')loadSongs();else if(t==='lists')loadLists();else if(t==='timers')loadTimers();else if(t==='media')loadMediaLists();
  else if(t==='connect'){const p=ST.pp;$('#ppHost').value=p.host;$('#ppPort').value=p.port;$('#ppOn').checked=p.enabled;$('#ppMsg').value=p.msg;}
  else if(t==='log')loadLog();
}
const row=(label,sub,attrs,pin)=>`<div class="pi" ${attrs}><span class="grow">${esc(label)}</span>${sub?'<small>'+esc(sub)+'</small>':''}${pin?`<button class="btn sm pin" title="Pin to the Board" data-pin='${esc(JSON.stringify(pin))}'>\u2606</button>`:''}</div>`;
const none=(m)=>`<div class="empty" style="padding:12px">${esc(m)}</div>`;
/* songs */
let SONGS=null;
async function loadSongs(force){
  if(SONGS&&!force){drawSongs();return;}
  $('#songList').innerHTML=none('Loading your songs\u2026');
  const libs=await pp('libraries');if(!libs.ok){$('#songList').innerHTML=none(libs.error);return;}
  let names=walk(libs.data);if(!names.length)names=[{uuid:'Default',name:'Default'}];
  SONGS=[];
  for(const l of names){const r=await pp('library',{id:l.uuid});if(r.ok)SONGS.push(...walk(r.data).filter(x=>x.uuid!==l.uuid));}
  drawSongs();
}
function drawSongs(){
  const q=$('#songQ').value.trim().toLowerCase();const list=(SONGS||[]).filter(x=>!q||x.name.toLowerCase().includes(q)).slice(0,80);
  $('#songList').innerHTML=list.length?list.map(x=>row(x.name,'',`data-u="${esc(x.uuid)}" data-n="${esc(x.name)}"`)).join(''):none(SONGS&&SONGS.length?'No match.':'No songs found.');
  $$('#songList .pi').forEach(el=>el.onclick=()=>openSong(el.dataset.u,el.dataset.n));
}
$('#songQ').oninput=drawSongs;$('#songReload').onclick=()=>loadSongs(true);
let CUR_PRES=null;
async function openSong(uuid,name){
  const t=await pp('present',{id:uuid});if(!ppErr(t))return;
  const r=await pp('presentation',{id:uuid});CUR_PRES={uuid,cues:[]};
  const p=(r.ok&&r.data&&(r.data.presentation||r.data))||{};let i=0;
  (p.groups||[]).forEach(g=>(g.slides||[]).forEach(sl=>{CUR_PRES.cues.push({i:i++,group:g.name||'',text:String(sl.text||sl.label||'').trim()});}));
  $('#slideList').innerHTML=CUR_PRES.cues.length?CUR_PRES.cues.map(c=>row(c.text||'(blank slide)',c.group,`data-i="${c.i}"`).replace('<span class="grow">','<b>'+(c.i+1)+'</b><span class="grow">')).join(''):none('Triggered. (This version did not list the slides.)');
  $$('#slideList .pi').forEach(el=>el.onclick=async()=>{const x=await pp('cue',{id:uuid,index:+el.dataset.i});if(ppErr(x)){$$('#slideList .pi').forEach(e=>e.classList.remove('cur'));el.classList.add('cur');}});
}
/* playlists */
async function loadLists(){
  $('#plList').innerHTML=none('Loading\u2026');const r=await pp('playlists');if(!r.ok){$('#plList').innerHTML=none(r.error);return;}
  const items=walk(r.data);$('#plList').innerHTML=items.length?items.map(x=>row(x.name,x.type,`data-u="${esc(x.uuid)}"`)).join(''):none('No playlists found.');
  $$('#plList .pi').forEach(el=>el.onclick=async()=>{
    const d=await pp('playlist',{id:el.dataset.u});if(!d.ok){$('#plItems').innerHTML=none(d.error);return;}
    const its=((d.data&&(d.data.items||(d.data.playlist&&d.data.playlist.items)))?walk(d.data.items||d.data.playlist.items):walk(d.data).slice(1));
    $('#plItems').innerHTML=its.length?its.map((x,i)=>row(x.name,x.type,`data-u="${esc(x.uuid)}"`,{label:x.name,action:{type:'pp_present',id:x.uuid,name:x.name}}).replace('<span class="grow">','<b>'+(i+1)+'</b><span class="grow">')).join(''):none('This playlist is empty.');
    wirePins('#plItems');$$('#plItems .pi').forEach(e=>e.onclick=()=>pp('present',{id:e.dataset.u}).then(ppErr));});
}
/* timers, macros, looks */
async function loadTimers(){
  const [t,m,l]=await Promise.all([pp('timers'),pp('macros'),pp('looks')]);
  const timers=t.ok?walk(t.data):[];
  $('#tmList').innerHTML=t.ok?(timers.length?timers.map(x=>`<div class="pi"><span class="grow">${esc(x.name)}</span><button class="btn sm" data-t="${esc(x.uuid)}" data-o="start">Start</button><button class="btn sm" data-t="${esc(x.uuid)}" data-o="stop">Stop</button><button class="btn sm" data-t="${esc(x.uuid)}" data-o="reset">Reset</button><button class="btn sm pin" title="Pin Start to the Board" data-pin='${esc(JSON.stringify({label:'Start '+x.name,action:{type:'pp_timer',id:x.uuid,op:'start',name:x.name}}))}'>☆</button></div>`).join(''):none('No timers.')):none(t.error);
  wirePins('#tmList');$$('#tmList button:not(.pin)').forEach(b=>b.onclick=()=>pp('timer',{id:b.dataset.t,op:b.dataset.o}).then(ppErr));
  const mk=(r,sel,act)=>{const its=r.ok?walk(r.data):[];const ty=act==='macro'?'pp_macro':'pp_look';$(sel).innerHTML=r.ok?(its.length?its.map(x=>row(x.name,'',`data-u="${esc(x.uuid)}"`,{label:x.name,action:{type:ty,id:x.uuid,name:x.name}})).join(''):none('None.')):none(r.error);wirePins(sel);$$(sel+' .pi').forEach(e=>e.onclick=()=>pp(act,{id:e.dataset.u}).then(ppErr));};
  mk(m,'#mcList','macro');mk(l,'#lkList','look');
}
/* resizable scripture panels */
let LAY={};try{LAY=JSON.parse(localStorage.getItem('sc-lay')||'{}')||{};}catch(e){LAY={};}
function layApply(){const r=document.documentElement;['cl','sb','fh','rh'].forEach(k=>{if(LAY[k])r.style.setProperty('--'+k,Math.round(LAY[k])+'px');else r.style.removeProperty('--'+k);});}
function laySave(){try{localStorage.setItem('sc-lay',JSON.stringify(LAY));}catch(e){}}
$$('.gut').forEach(g=>g.addEventListener('pointerdown',e=>{e.preventDefault();const k=g.dataset.g,root=$('#v-scr .cols'),W=root.clientWidth,colL=$('.colL');
  const base={cl:$('.colL').offsetWidth,sb:$('#liveSide').offsetWidth,fh:$('#findPanel').offsetHeight,rh:$('#recentPanel').offsetHeight},x0=e.clientX,y0=e.clientY;
  g.classList.add('drag');g.setPointerCapture(e.pointerId);document.body.style.userSelect='none';
  const mv=ev=>{const dx=ev.clientX-x0,dy=ev.clientY-y0;
    if(k==='cl')LAY.cl=Math.max(200,Math.min(base.cl+dx,W-12-300));
    else if(k==='sb')LAY.sb=Math.max(300,Math.min(base.sb-dx,$('.shell').clientWidth-12-460));
    else if(k==='fh')LAY.fh=Math.max(90,Math.min(base.fh+dy,colL.clientHeight-12-80-(LAY.rh||base.rh)-60));
    else LAY.rh=Math.max(60,Math.min(base.rh-dy,colL.clientHeight-12-80-(LAY.fh||base.fh)-60));
    layApply();};
  const up=()=>{g.classList.remove('drag');document.body.style.userSelect='';g.removeEventListener('pointermove',mv);g.removeEventListener('pointerup',up);g.removeEventListener('pointercancel',up);laySave();};
  g.addEventListener('pointermove',mv);g.addEventListener('pointerup',up);g.addEventListener('pointercancel',up);}));
$('#layReset').onclick=()=>{LAY={};layApply();laySave();};layApply();
/* main tabs */
var PPT=null;
function mainTab(v){const rv=v==='sld'?'lyr':v;$$('#mainTabs>button').forEach(b=>b.classList.toggle('on',b.dataset.v===rv));$$('.cswitch button').forEach(b=>b.classList.toggle('on',b.dataset.go===v));['scr','tim','pp','sld','lyr','cam','sm','qt','lt','med'].forEach(x=>$('#v-'+x).classList.toggle('hide',x!==v));if(v==='pp'&&!PPT)ppTab('board');if(v==='med')medRender(true);if(v==='sld')sldOpen();if(v==='lyr')lyrOpen();if(v!=='cam')camStop();if(v==='cam')camOpen();if(v==='qt')qtOpen();if(v==='sm')smOpen();try{localStorage.setItem('sc-main',v);}catch(e){}if(v==='scr'){const q=$('#q');if(q&&!$('dialog[open]'))q.focus();}}
$$('#mainTabs>button').forEach(b=>b.onclick=()=>mainTab(b.dataset.v==='lyr'&&!$('#v-sld').classList.contains('hide')?'sld':b.dataset.v));$$('.cswitch button').forEach(b=>b.onclick=()=>mainTab(b.dataset.go));
$('#chipTimer').onclick=()=>mainTab('tim');
try{const m=localStorage.getItem('sc-main');if(m&&['scr','tim','pp','sld','lyr','cam','sm','qt','med'].includes(m))mainTab(m);}catch(e){}
/* sermon */
var SMD=null,SMV=-1,SMP='flag',SMKEY='',SMSEEN={},SM={stream:null,ctx:null,node:null,src:null,gain:null,buf:[],n:0,quiet:0,start:0,sent:0,on:false,min:6,max:15,lvl:0};
const smFmt=t=>String(Math.floor(t/60)).padStart(2,'0')+':'+String(t%60).padStart(2,'0');
const smDown=(txt,name)=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/plain'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);};
async function smLoad(){const r=await api('/api/sermon/get',{});if(!r.ok)return;SMD=r;SMV=r.sv;smRender();}
function smOpen(){if(!ST){setTimeout(smOpen,300);return;}smLoad();smDevices();}
async function smDevices(){if(!navigator.mediaDevices||!navigator.mediaDevices.enumerateDevices)return;const ds=(await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==='audioinput');
  if(!ds.length)return;const cur=CDEV.mic;$('#smMic').innerHTML='<option value="">Default microphone</option>'+ds.map((d,i)=>`<option value="${esc(d.deviceId)}" ${d.deviceId===cur?'selected':''}>${esc(d.label||'Microphone '+(i+1))}</option>`).join('');}
function smFill(id,val){const e=$(id);if(document.activeElement!==e&&e.value!==String(val==null?'':val))e.value=val==null?'':val;}
function smRender(){const d=SMD;if(!d)return;
  const key=JSON.stringify([d,SMP,SM.on]);if(key===SMKEY)return;SMKEY=key;
  const c=d.cfg;$('#sfDS').checked=c.dgstream!==false;smFill('#sfW',c.whisper);smFill('#sfM',c.model);smFill('#sfF',c.ffmpeg);smFill('#sfL',c.lang);smFill('#sfT',c.threads);smFill('#sfC',c.claude);smFill('#sfV',c.vocab);smFill('#sfMR',c.model_rec);$('#sfSpeed').value=c.speed||'fast';{const m=(c.model||'').toLowerCase();$('#smTip').textContent=!m?'':m.includes('tiny')?'This is the smallest model: fast, but many mistakes. Use small.en or medium.en.':m.includes('base')?'A small model: expect mistakes on names and fast speech. small.en or medium.en are much more accurate.':m.includes('turbo')?'The best choice: close to the most accurate model and much faster than the other large ones.':m.includes('small')?'A good balance for live use.':(m.includes('medium')||m.includes('large'))?'Very accurate, but needs a fast computer to keep up live.':'';}$('#sfAI').checked=!!c.use_ai;if(document.activeElement.id!=='sfStt')$('#sfStt').value=c.stt||'local';$('#sfDKeyS').textContent=c.has_dgkey?'(a key is saved)':'(none yet)';smFill('#sfDM',c.dgmodel);sttShow();$('#sfKeyS').textContent=c.has_key?'(a key is saved)':'(none yet)';$('#sfGKeyS').textContent=c.has_gkey?'(a key is saved)':'(none yet)';smFill('#sfGM',c.gmodel);smFill('#sfOM',c.omodel);smFill('#sfOU',c.ourl);if(document.activeElement.id!=='sfProv')$('#sfProv').value=c.ai||'claude';pvShow();
  const lst=(id,a)=>{$(id).innerHTML=(a||[]).map(p=>`<option value="${esc(p)}">`).join('');};lst('#smWL',d.found&&d.found.whisper);lst('#smML',d.found&&d.found.model);lst('#smFL',d.found&&d.found.ffmpeg);
  $('#smFinding').textContent=d.finding?'Searching this computer\u2026 (up to 30 seconds)':(d.found?'Found '+d.found.whisper.length+' whisper, '+d.found.model.length+' model, '+d.found.ffmpeg.length+' ffmpeg.':'');
  $('#smCheckOut').innerHTML=(d.check||[]).map(x=>`<div>${x.ok?'<span style="color:#3ecf8e">\u2713</span>':'<span style="color:#ef5350">\u2717</span>'} <b>${esc(x.label)}</b> \u00b7 ${esc(x.msg)}</div>`).join('');
  const listening=SM.on||d.mic;$('#smStart').classList.toggle('pri',!listening);$('#smStop').classList.toggle('pri',!!listening);$('#smStart').disabled=!!SM.on;
  $('#mainTabs>[data-v="sm"]').classList.toggle('rec',!!listening);
  const bits=[];if(listening)bits.push('<b style="color:#ef5350">\u25cf LISTENING</b>');if(d.queue>0)bits.push(d.queue+' waiting');{const lg=d.lag,sl=$('#smLag');if(sl){const slow=lg&&lg[0]>lg[1]*0.8;sl.innerHTML=lg?('Last piece: '+lg[1]+' s of speech took '+lg[0]+' s to read.'+(slow?' <b style="color:var(--warn,#e0a030)">This computer is struggling to keep up. Use a smaller model (such as base.en or tiny.en) or raise the number of threads.</b>':'')):'';}}if(d.status)bits.push(esc(d.status));if(d.ai_busy)bits.push('Claude is reading\u2026');$('#smStat').innerHTML=bits.join(' \u00b7 ');
  $('#smErr').textContent=d.err||'';
  const pw=$('#smProgW');if(d.progress){pw.classList.remove('hide');$('#smProg').style.width=Math.round(d.progress.done/Math.max(1,d.progress.total)*100)+'%';}else pw.classList.add('hide');
  $$('#smTabs button').forEach(b=>b.classList.toggle('on',b.dataset.p===SMP));['flag','trans','notes'].forEach(p=>$('#sm'+p[0].toUpperCase()+p.slice(1)).classList.toggle('hide',p!==SMP));
  smFlag(d);smTrans(d);smNotes(d);}
function smFlag(d){const a=d.a,box=$('#smFlag'),top=box.scrollTop;const first=!Object.keys(SMSEEN).length;
  let h='';if((a.scripture||[]).length||(a.keywords||[]).length)h+='<div class="chips">'+(a.scripture||[]).map(x=>`<span class="chip ref">\ud83d\udcd6 ${esc(x)}</span>`).join('')+(a.keywords||[]).map(x=>`<span class="chip">${esc(x)}</span>`).join('')+'</div>';
  if(d.aerr)h+=`<p class="msg">${esc(d.aerr)}</p>`;
  h+=a.quotes.length?a.quotes.map(q=>{const nw=!first&&!SMSEEN[q.id];return `<div class="fcard ${nw?'new':''}" data-id="${q.id}"><div class="qt">\u201c${esc(q.text)}\u201d</div><div class="qb">${q.why?esc(q.why)+' \u00b7 ':''}${a.src==='claude'?'flagged by Claude':'flagged by simple checks'}</div>
    <div class="row"><button class="btn pri sm" data-to="own">Our screen</button><button class="btn sm" data-to="pp">ProPresenter</button><button class="btn sm" data-to="both">Both</button><span style="flex:1"></span><button class="btn sm" data-to="add">+ Quotes</button><button class="btn sm" data-to="hide" title="Not useful">\u2715</button></div></div>`;}).join(''):`<div class="empty" style="padding:14px">${d.segs.length?'No quotable lines flagged yet.':'Start listening, or choose a recording. Quotable lines show up here as the message goes on.'}</div>`;
  box.innerHTML=h;a.quotes.forEach(q=>SMSEEN[q.id]=1);box.scrollTop=top;
  box.querySelectorAll('.fcard').forEach(c=>{const q=a.quotes.find(x=>x.id===c.dataset.id);c.querySelectorAll('[data-to]').forEach(b=>b.onclick=async()=>{const to=b.dataset.to;
    if(to==='hide'){await api('/api/sermon/dismiss',{id:q.id});return;}
    const r=await api('/api/sermon/send',{text:q.text,to:to==='add'?'':to});$('#smErr').textContent=r.ok?'':r.error;if(r.ok&&to==='add'){b.textContent='Added \u2713';}});});}
function smTrans(d){const box=$('#smTrans'),near=box.scrollHeight-box.scrollTop-box.clientHeight<80,qs=d.a.quotes.map(q=>q.text);
  box.innerHTML=(d.segs.length?'<div class="row" style="margin-bottom:8px"><button class="btn sm" id="smDl">Download transcript</button><span class="kbd">Select any words to send them to the screen.</span></div>':'')+(d.segs.length?d.segs.map(sg=>{let t=esc(sg.text);qs.forEach(q=>{const e=esc(q),i=t.toLowerCase().indexOf(e.toLowerCase());if(i>=0)t=t.slice(0,i)+'<mark>'+t.slice(i,i+e.length)+'</mark>'+t.slice(i+e.length);});return `<p class="tseg"><span class="ts">${smFmt(sg.t)}</span>${t}</p>`;}).join(''):(d.interim?'':'<div class="empty" style="padding:14px">Nothing transcribed yet.</div>'))+(d.interim?`<p class="tseg" style="opacity:.55"><span class="ts">&hellip;</span>${esc(d.interim)}</p>`:'');
  if(near)box.scrollTop=box.scrollHeight;const dl=$('#smDl');if(dl)dl.onclick=()=>smDown(d.segs.map(x=>'['+smFmt(x.t)+'] '+x.text).join('\n\n'),'sermon-transcript.txt');}
function smNotes(d){const a=d.a,box=$('#smNotes');
  box.innerHTML=(d.ai_on?'':'<p class="kbd">Choose Claude, Gemini or Ollama in Settings, Sermon tab, to get a written summary and the points as they are made. Until then the Flagged tab uses simple checks and <b>Make the final note</b> gives a plain outline.</p>')+
   (a.summary?`<h3 style="margin:6px 0">Summary so far</h3><p style="line-height:1.5">${esc(a.summary)}</p>`:'')+(a.points.length?`<h3 style="margin:10px 0 0">Points</h3><ol>${a.points.map(p=>`<li>${esc(p)}</li>`).join('')}</ol>`:'')+
   (d.aerr?`<p class="msg">${esc(d.aerr)}</p>`:'')+`<div class="row"><button class="btn pri sm" id="smNote" ${d.noting||!d.segs.length?'disabled':''}>${d.noting?'Writing the note\u2026':'Make the final note'}</button>${d.note?'<button class="btn sm" id="smNoteCopy">Copy</button><button class="btn sm" id="smNoteDl">Download</button>':''}</div>`+(d.note?`<div class="nbox">${esc(d.note)}</div>`:'');
  const n=$('#smNote');if(n)n.onclick=async()=>{const r=await api('/api/sermon/note',{});if(!r.ok)$('#smErr').textContent=r.error;};
  const cp=$('#smNoteCopy');if(cp)cp.onclick=async()=>{try{await navigator.clipboard.writeText(d.note);cp.textContent='Copied';}catch(e){}};const dl=$('#smNoteDl');if(dl)dl.onclick=()=>smDown(d.note,'sermon-notes.md');}
/* listening: the page cuts the microphone into pieces at pauses and the app writes each one out */
async function smStart(){if(SM.on)return;const msg=$('#smErr');msg.textContent='';
  if(!navigator.mediaDevices){msg.textContent='Open this page on the computer itself (127.0.0.1) to use the microphone.';return;}
  const r=await api('/api/sermon/mic',{on:true});if(!r.ok){msg.textContent=r.error;return;}SM.live=!!r.stream;
  try{const mic=$('#smMic').value;SM.stream=await navigator.mediaDevices.getUserMedia({audio:Object.assign({echoCancellation:false,noiseSuppression:false,autoGainControl:true},mic?{deviceId:{ideal:mic}}:{})});}
  catch(e){await api('/api/sermon/mic',{on:false});msg.textContent=e.name==='NotAllowedError'?'The microphone was blocked. Allow it for this address in the browser.'+(window.pywebview?' If it keeps happening in the app window, start Sunday_Control.exe with --browser at the end of its shortcut.':''):(e.name||'Error')+': '+(e.message||'');return;}
  smDevices();const AC=window.AudioContext||window.webkitAudioContext;try{SM.ctx=new AC({sampleRate:16000});}catch(e){SM.ctx=new AC();}SM.src=SM.ctx.createMediaStreamSource(SM.stream);SM.node=SM.ctx.createScriptProcessor(4096,1,1);SM.gain=SM.ctx.createGain();SM.gain.gain.value=0;
  SM.buf=[];SM.n=0;SM.quiet=0;SM.start=Date.now();SM.sent=0;SM.on=true;{const sp=(SMD&&SMD.cfg.speed)||'fast',P={fast:[3,8,5600],balanced:[6,15,8000],careful:[10,25,8000]}[sp];SM.min=window.SM_TEST_MIN||P[0];SM.max=window.SM_TEST_MAX||P[1];SM.pause=P[2];if(SM.live){SM.min=0.2;SM.max=0.25;SM.pause=1;}}
  SM.node.onaudioprocess=e=>{if(!SM.on||!SM.ctx)return;const d=e.inputBuffer.getChannelData(0),ratio=SM.ctx.sampleRate/16000,m=Math.floor(d.length/ratio),o=new Float32Array(m);let sq=0;
    for(let i=0;i<m;i++){const a=Math.floor(i*ratio),b=Math.max(a+1,Math.floor((i+1)*ratio));let t=0;for(let j=a;j<b;j++)t+=d[j];o[i]=t/(b-a);sq+=o[i]*o[i];}
    const rms=Math.sqrt(sq/Math.max(1,m));SM.lvl=rms;SM.buf.push(o);SM.n+=m;SM.quiet=rms<0.012?SM.quiet+m:0;
    if((SM.n>=SM.min*16000&&SM.quiet>=(SM.pause||8000))||SM.n>=SM.max*16000)smFlush();};
  SM.src.connect(SM.node);SM.node.connect(SM.gain);SM.gain.connect(SM.ctx.destination);smRender();smMeter();}
function smFlush(){if(!SM.n)return;const all=new Int16Array(SM.n);let k=0;SM.buf.forEach(b=>{for(let i=0;i<b.length;i++){const v=Math.max(-1,Math.min(1,b[i]));all[k++]=v<0?v*32768:v*32767;}});
  const t0=Math.max(0,(Date.now()-SM.start)/1000-SM.n/16000);SM.buf=[];SM.n=0;SM.quiet=0;
  fetch((SM.live?'/api/sermon/stream?':'/api/sermon/audio?t0='+t0.toFixed(1)+'&')+'t='+T,{method:'POST',headers:{'X-Token':T},body:all.buffer}).catch(()=>{});}
function smMeter(){const bar=$('#smMeter');if(!SM.on){bar.style.width='0';return;}bar.style.width=Math.min(100,Math.round(SM.lvl*600))+'%';requestAnimationFrame(smMeter);}
async function smStop(){if(SM.on){SM.on=false;try{if(SM.n>=(SM.live?1:16000))smFlush();SM.node.onaudioprocess=null;SM.node.disconnect();SM.src.disconnect();}catch(e){}if(SM.stream)SM.stream.getTracks().forEach(t=>t.stop());try{SM.ctx.close();}catch(e){}SM.stream=null;SM.ctx=null;}
  await api('/api/sermon/mic',{on:false});SMKEY='';smLoad();}
$('#smStart').onclick=smStart;$('#smStop').onclick=smStop;
$('#smMic').onchange=e=>{CDEV.mic=e.target.value;try{localStorage.setItem('sc-cam',JSON.stringify(CDEV));}catch(x){}};
$('#smClear').onclick=async()=>{if(!confirm('Clear the transcript, flagged lines and notes and start from a clean slate?'))return;await smStop();SMSEEN={};await api('/api/sermon/clear',{});SMKEY='';smLoad();};
$('#smFileBtn').onclick=()=>$('#smFile').click();
$('#smFile').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f)return;const m=$('#smFileMsg');m.textContent='Sending '+f.name+'\u2026';
  const r=await fetch('/api/sermon/upload?name='+encodeURIComponent(f.name)+'&t='+T,{method:'POST',headers:{'X-Token':T},body:f}).then(r=>r.json()).catch(()=>({ok:false,error:'The upload failed.'}));
  m.textContent=r.ok?'Working through it\u2026 the words will appear as they are ready.':r.error;if(r.ok){SMP='trans';SMKEY='';}smLoad();};
$$('#smTabs button').forEach(b=>b.onclick=()=>{SMP=b.dataset.p;SMKEY='';try{getSelection().removeAllRanges();}catch(e){}$('#smSel').classList.add('hide');smRender();});
const smCfg=(o)=>api('/api/sermon/settings',o);let smT=null;
[['#sfMR','model_rec'],['#sfV','vocab'],['#sfW','whisper'],['#sfM','model'],['#sfF','ffmpeg'],['#sfL','lang'],['#sfT','threads'],['#sfC','claude']].forEach(([id,k])=>$(id).oninput=()=>{clearTimeout(smT);smT=setTimeout(()=>smCfg({[k]:$(id).value}),500);});
const PVH={claude:'The key is kept in a file on this computer and is only sent to Claude.',gemini:'Get a free key at aistudio.google.com (sign in, press Get API key). Free keys have daily limits, which is plenty for one sermon. Google may use content sent on the free tier to improve its products.',ollama:'Install Ollama from ollama.com, then in a Command Prompt run:  ollama pull llama3.2:3b . Nothing leaves this computer. It starts after you press Stop, reads the sermon in small sections and can take several minutes. Close other programs first.'};
function sttShow(){const dg=$('#sfStt').value==='deepgram';$('#dgPane').classList.toggle('hide',!dg);$$('#smSetup .lcl').forEach(e=>e.classList.toggle('hide',dg));}
$('#sfStt').onchange=e=>{sttShow();smCfg({stt:e.target.value});};$('#sfDK').onchange=e=>{smCfg({dgkey:e.target.value}).then(()=>{e.target.value='';});};$('#sfDM').onchange=e=>smCfg({dgmodel:e.target.value});$('#sfDS').onchange=e=>smCfg({dgstream:e.target.checked});
function pvShow(){const v=$('#sfProv').value;$('#pvClaude').classList.toggle('hide',v!=='claude');$('#pvGemini').classList.toggle('hide',v!=='gemini');$('#pvOllama').classList.toggle('hide',v!=='ollama');$('#pvHelp').textContent=PVH[v]+' Without any AI, quotes are flagged with simple checks on this computer only.';}
$('#sfProv').onchange=e=>{pvShow();smCfg({ai:e.target.value});};$('#sfGK').onchange=e=>{smCfg({gkey:e.target.value}).then(()=>{e.target.value='';});};$('#sfGM').onchange=e=>smCfg({gmodel:e.target.value});$('#sfOM').onchange=e=>smCfg({omodel:e.target.value});$('#sfOU').onchange=e=>smCfg({ourl:e.target.value});
$('#sfSpeed').onchange=e=>smCfg({speed:e.target.value});$('#sfAI').onchange=e=>smCfg({use_ai:e.target.checked});$('#sfK').onchange=e=>{smCfg({apikey:e.target.value}).then(()=>{e.target.value='';});};
$('#smFind').onclick=()=>api('/api/sermon/find',{});$('#smCheck').onclick=async()=>{await smCfg({whisper:$('#sfW').value,model:$('#sfM').value,ffmpeg:$('#sfF').value});api('/api/sermon/check',{});};
document.addEventListener('selectionchange',()=>{const sel=window.getSelection(),t=sel?sel.toString().trim():'',n=sel&&sel.anchorNode&&(sel.anchorNode.nodeType===1?sel.anchorNode:sel.anchorNode.parentElement);$('#smSel').classList.toggle('hide',!(t.length>3&&n&&n.closest&&n.closest('#smTrans')&&SMP==='trans'));});
$$('#smSel [data-to]').forEach(b=>{b.onmousedown=e=>e.preventDefault();b.onclick=async()=>{const t=window.getSelection().toString().trim().replace(/\s+/g,' ');if(!t)return;const to=b.dataset.to;const r=await api('/api/sermon/send',{text:t,to:to==='add'?'':to});$('#smErr').textContent=r.ok?'':r.error;};});
setInterval(()=>{if(!ST||ST.sv===undefined)return;if(ST.sv!==SMV&&(!$('#v-sm').classList.contains('hide')||SM.on||SMD===null&&false))smLoad();else if(ST.sv!==SMV){SMV=ST.sv;if(SMD&&SMD.mic)smLoad();}},900);
/* quotes */
var QT=[],QKEY='',QFILT='all',QV=-1,QEDIT=null,QNEW={};
function qtSeen(n){try{localStorage.setItem('sc-qseen',String(n));}catch(e){}}
function qtSeenN(){try{return +(localStorage.getItem('sc-qseen')||0);}catch(e){return 0;}}
async function qtLoad(){const r=await api('/api/quote/list',{});if(!r.ok)return;const old=new Set(QT.map(x=>x.id)),first=!QT.length&&QV<0;QT=r.quotes;QKEY=r.key;QV=ST?ST.qv:QV;try{if(localStorage.getItem('sc-qseen')===null)qtSeen(QT.length);}catch(e){}
  if(!first)QT.forEach(x=>{if(!old.has(x.id))QNEW[x.id]=1;});$('#qtUrl').value=(r.qport?'http://127.0.0.1:'+r.qport:location.origin)+'/api/quote/add?t='+QKEY;$('#qtSize').value=r.size;$('#qtSizeV').textContent=r.size;qtRender();}
function qtOpen(){if(!ST){setTimeout(qtOpen,300);return;}qtLoad();qtSeen(QT.length||ST.qn||0);}
const qtLive=x=>{const l=ST&&ST.live;return !!(l&&l.mode==='slide'&&l.slide&&l.slide.deck==='quote:'+x.id);};
function qtRender(){const box=$('#qtList'),L=QT.filter(x=>QFILT==='all'||x.star);
  $$('#qtFilt button').forEach(b=>b.classList.toggle('on',b.dataset.f===QFILT));
  box.innerHTML=L.length?L.map(x=>QEDIT===x.id?`<div class="qcard" data-id="${x.id}"><textarea rows="3" data-f="text">${esc(x.text)}</textarea><div class="row"><input type="text" class="lyrform-in" data-f="by" placeholder="Who said it" value="${esc(x.by)}"><input type="text" class="lyrform-in" data-f="ref" placeholder="Source" value="${esc(x.ref)}"><button class="btn pri sm" data-a="done">Done</button></div></div>`
   :`<div class="qcard ${QNEW[x.id]?'new':''} ${qtLive(x)?'on':''}" data-id="${x.id}"><div class="qt">“${esc(x.text)}”</div><div class="qb">${esc([x.by,x.ref].filter(Boolean).join(' · '))}${qtLive(x)?' <b style="color:#ef5350">● ON SCREEN</b>':''}</div>
   <div class="row"><button class="btn pri sm" data-a="own">Our screen</button><button class="btn sm" data-a="pp">ProPresenter</button><button class="btn sm" data-a="both">Both</button><span style="flex:1"></span><button class="btn sm" data-a="star" title="Keep this one handy">${x.star?'★':'☆'}</button><button class="btn sm" data-a="edit">Edit</button><button class="btn sm" data-a="del">✕</button></div></div>`).join(''):'<div class="empty" style="padding:14px">'+(QT.length?'No starred quotes yet.':'No quotes yet. Type one on the left, or send them from the sermon app.')+'</div>';
  $$('#qtList .qcard').forEach(c=>{const id=c.dataset.id,x=QT.find(q=>q.id===id);if(!x)return;
    c.querySelectorAll('[data-a]').forEach(b=>b.onclick=async()=>{const a=b.dataset.a;delete QNEW[id];
      if(a==='own'||a==='pp'||a==='both'){const r=await api('/api/quote/show',{id,to:a});$('#qtMsg').textContent=r.ok?'':r.error;}
      else if(a==='star'){x.star=!x.star;api('/api/quote/edit',{id,star:x.star});qtRender();}
      else if(a==='edit'){QEDIT=id;qtRender();}
      else if(a==='done'){QEDIT=null;qtRender();}
      else if(a==='del'){if(confirm('Remove this quote from the list?')){QT=QT.filter(q=>q.id!==id);api('/api/quote/edit',{id,delete:true});qtRender();}}});
    c.querySelectorAll('[data-f]').forEach(f=>f.oninput=()=>{x[f.dataset.f]=f.value;clearTimeout(f._t);f._t=setTimeout(()=>api('/api/quote/edit',{id,[f.dataset.f]:f.value}),500);});});}
$('#qtAdd').onclick=async()=>{const t=$('#qtText').value.trim();if(!t){$('#qtMsg').textContent='Type the quote first.';return;}const r=await api('/api/quote/add',{text:t,by:$('#qtBy').value,ref:$('#qtRef').value});
  if(r.ok){$('#qtText').value='';$('#qtMsg').textContent='Added.';await qtLoad();}else $('#qtMsg').textContent=r.error;};
$('#qtPaste').onclick=async()=>{try{const t=await navigator.clipboard.readText();if(t){$('#qtText').value=t.trim();$('#qtText').focus();}else $('#qtMsg').textContent='The clipboard is empty.';}catch(e){$('#qtMsg').textContent='Your browser blocked the clipboard. Paste with Ctrl+V instead.';}};
$('#qtCopy').onclick=async()=>{try{await navigator.clipboard.writeText($('#qtUrl').value);$('#qtMsg').textContent='Address copied.';}catch(e){$('#qtUrl').select();$('#qtMsg').textContent='Press Ctrl+C to copy.';}};
$('#qtSize').oninput=e=>{$('#qtSizeV').textContent=e.target.value;api('/api/quote/edit',{size:+e.target.value});};
$('#qtClearOwn').onclick=()=>api('/api/display',{mode:'blank'});$('#qtClearPP').onclick=()=>api('/api/quote/ppclear',{});
$$('#qtFilt button').forEach(b=>b.onclick=()=>{QFILT=b.dataset.f;qtRender();});
setInterval(()=>{if(!ST||ST.qv===undefined)return;const tab=$('#mainTabs>[data-v="qt"]'),open=!$('#v-qt').classList.contains('hide');
  if(ST.qv!==QV){QV=ST.qv;qtLoad().then(()=>{if(open)qtSeen(QT.length);tab.dataset.n=open?0:Math.max(0,QT.length-qtSeenN());});}
  else if(open){qtSeen(QT.length);tab.dataset.n=0;if(QEDIT===null)qtRender();}else tab.dataset.n=Math.max(0,QT.length-qtSeenN());},700);
/* camera */
var CPREV=null,CACTX=null,CAF=0,CDEV={video:'',mic:''};
try{const j=JSON.parse(localStorage.getItem('sc-cam')||'{}');CDEV.video=j.video||'';CDEV.mic=j.mic||'';}catch(e){}
const camApi=o=>api('/api/cam',o);
async function camDevices(){if(!navigator.mediaDevices||!navigator.mediaDevices.enumerateDevices)return;
  const ds=await navigator.mediaDevices.enumerateDevices(),fill=(sel,kind,cur,def)=>{const L=ds.filter(d=>d.kind===kind);$(sel).innerHTML='<option value="">'+def+'</option>'+L.map((d,i)=>`<option value="${esc(d.deviceId)}" ${d.deviceId===cur?'selected':''}>${esc(d.label||(kind==='videoinput'?'Camera ':'Microphone ')+(i+1))}</option>`).join('');};
  fill('#camSelV','videoinput',CDEV.video,'Default camera');fill('#camSelM','audioinput',CDEV.mic,'Default microphone');}
function camStop(){if(CPREV){CPREV.getTracks().forEach(t=>t.stop());CPREV=null;}cancelAnimationFrame(CAF);if(CACTX){try{CACTX.close();}catch(e){}CACTX=null;}
  const v=$('#camVid');if(v)v.srcObject=null;const n=$('#camNo');if(n)n.style.display='';const m=$('#camMeter');if(m)m.style.width='0';}
async function camPreview(){camStop();const msg=$('#camMsg');msg.textContent='';
  if(!navigator.mediaDevices){msg.textContent='The camera needs this page opened on the computer itself (address 127.0.0.1).';return;}
  const dv=CDEV.video?{deviceId:{ideal:CDEV.video}}:true,da=CDEV.mic?{deviceId:{ideal:CDEV.mic}}:true;
  try{CPREV=await navigator.mediaDevices.getUserMedia({video:dv,audio:da});}
  catch(e1){try{CPREV=await navigator.mediaDevices.getUserMedia({video:dv});msg.textContent='No microphone available.';}catch(e2){msg.textContent=(e2.name==='NotAllowedError'?'Permission was refused. Allow the camera for this address in the browser.':(e2.name||'Error')+': '+(e2.message||''));return;}}
  const v=$('#camVid');v.srcObject=CPREV;v.play().catch(()=>{});$('#camNo').style.display='none';await camDevices();
  const at=CPREV.getAudioTracks();if(at.length){try{CACTX=new (window.AudioContext||window.webkitAudioContext)();const an=CACTX.createAnalyser();an.fftSize=512;CACTX.createMediaStreamSource(new MediaStream(at)).connect(an);const buf=new Uint8Array(an.fftSize),bar=$('#camMeter');
    const tick=()=>{an.getByteTimeDomainData(buf);let m=0;for(let i=0;i<buf.length;i++)m=Math.max(m,Math.abs(buf[i]-128));bar.style.width=Math.min(100,Math.round(m/128*140))+'%';CAF=requestAnimationFrame(tick);};tick();}catch(e){}}}
function camRender(){const c=(ST&&ST.live&&ST.live.cam)||{},cs=(ST&&ST.camstat)||{};
  $$('#camLay button').forEach(b=>b.classList.toggle('on',b.dataset.l===c.layout));$$('#camCor button').forEach(b=>b.classList.toggle('on',b.dataset.c===c.corner));
  $('#camCorW').style.display=c.layout==='corner'?'':'none';if(document.activeElement!==$('#camSize'))$('#camSize').value=c.size||30;$('#camSizeV').textContent=c.size||30;
  $('#camAud').checked=!!c.audio;$('#camMir').checked=!!c.mirror;
  $('#camOn').classList.toggle('pri',!c.on);$('#camOff').classList.toggle('pri',!!c.on);
  $('#camStat').innerHTML=c.on?('<b style="color:#ef5350">● ON SCREEN</b>'+(cs.msg?' · '+(cs.ok?'':'<span style="color:#ef5350">')+esc(cs.msg)+(cs.ok?'':'</span>'):'')):(cs.ok===false&&cs.msg?'<span style="color:#ef5350">'+esc(cs.msg)+'</span>':'Off screen');}
function camOpen(){if(!ST){setTimeout(camOpen,300);return;}const c=ST.live.cam||{};if(!c.video&&!c.mic&&(CDEV.video||CDEV.mic))camApi({video:CDEV.video,mic:CDEV.mic});camDevices();camRender();}
function camPill(){const c=(ST&&ST.live&&ST.live.cam)||{};$('#clearCam').classList.toggle('off',!c.on);$('#clearBg').classList.toggle('off',!(ST&&ST.live&&ST.live.mlay&&ST.live.media));$('#camPill').classList.toggle('hide',!c.on);$('#mainTabs>[data-v="cam"]').classList.toggle('rec',!!c.on);}
$('#camStart').onclick=camPreview;$('#camStopB').onclick=camStop;
$('#camSelV').onchange=e=>{CDEV.video=e.target.value;try{localStorage.setItem('sc-cam',JSON.stringify(CDEV));}catch(x){}camApi({video:CDEV.video});if(CPREV)camPreview();};
$('#camSelM').onchange=e=>{CDEV.mic=e.target.value;try{localStorage.setItem('sc-cam',JSON.stringify(CDEV));}catch(x){}camApi({mic:CDEV.mic});if(CPREV)camPreview();};
$$('#camLay button').forEach(b=>b.onclick=()=>camApi({layout:b.dataset.l}));$$('#camCor button').forEach(b=>b.onclick=()=>camApi({corner:b.dataset.c}));
$('#camSize').oninput=e=>{$('#camSizeV').textContent=e.target.value;camApi({size:+e.target.value});};
$('#camAud').onchange=e=>camApi({audio:e.target.checked});$('#camMir').onchange=e=>camApi({mirror:e.target.checked});
$('#camOn').onclick=()=>camApi({on:true,video:CDEV.video,mic:CDEV.mic});$('#camOff').onclick=()=>camApi({on:false});$('#camPillOff').onclick=()=>camApi({on:false});
setInterval(()=>{if(!ST)return;camPill();if(!$('#v-cam').classList.contains('hide'))camRender();},500);
/* lyrics */
var SG=[],SLST=[],CS=null,LMODE='p',LSAVE=null,LKEY='',LDRAG=null;
try{CS=localStorage.getItem('sc-song');}catch(e){}
const curSong=()=>SG.find(x=>x.id===CS)||null;
const abbr=l=>{l=(l||'').trim();const m=l.match(/^(verse|chorus|pre-?chorus|bridge|intro|outro|tag|refrain|interlude|ending|coda)\s*(\d*)/i);if(!m)return l.slice(0,3).toUpperCase();
  const k=m[1].toLowerCase();return ({verse:'V',chorus:'C',bridge:'B',intro:'I',outro:'O',tag:'T',refrain:'R',interlude:'IL',ending:'E',coda:'CD'}[k]||'PC')+m[2];};
function parseLyrics(txt){
  const blocks=txt.replace(/\r/g,'').split(/\n\s*\n/).map(b=>b.trim()).filter(Boolean),hdr=/^\s*[\[(]?\s*(verse|chorus|pre-?chorus|bridge|intro|outro|tag|refrain|interlude|ending|coda)\s*\d*\s*[\])]?\s*:?\s*$/i;
  const parts=[],order=[],byText={};
  blocks.forEach(b=>{const lines=b.split('\n');let label='';
    if(hdr.test(lines[0])){label=lines.shift().trim().replace(/^[\[(]\s*|\s*[\])]$|:$/g,'').trim();label=label.charAt(0).toUpperCase()+label.slice(1);}
    const body=lines.join('\n').trim();
    if(!body){const p=label&&parts.find(x=>x.label.toLowerCase()===label.toLowerCase());if(p)order.push(p.id);return;}
    const key=body.toLowerCase().replace(/\s+/g,' ');if(byText[key]){order.push(byText[key]);return;}
    const p={id:rid(),label,text:body};parts.push(p);byText[key]=p.id;order.push(p.id);});
  const cnt={};order.forEach(i=>cnt[i]=(cnt[i]||0)+1);let hasC=parts.some(p=>/chorus/i.test(p.label)),vn=0;
  parts.forEach(p=>{if(p.label)return;if(cnt[p.id]>1&&!hasC){p.label='Chorus';hasC=true;}else p.label='Verse '+(++vn);});
  return {parts,order};}
async function lyrOpen(){if(!ST){setTimeout(lyrOpen,300);return;}const r=await api('/api/song/list',{});if(r.ok){SG=r.songs;SLST=r.setlist;if(!curSong())CS=SG.length?SG[0].id:null;lyrRender(true);}}
const lyFlag=sl=>{const l=ST&&ST.live;return !!(l&&l.mode==='slide'&&l.slide&&l.slide.deck==='song:'+CS&&l.slide.id===sl.id);};
const showSong=(id,idx)=>api('/api/deck/show',{deck:'song:'+id,idx:idx||0}).then(r=>{if(!r.ok)$('#lyMsg').textContent=r.error;});
function lyrLists(){
  const q=$('#lyQ').value.trim().toLowerCase(),has=x=>!q||(x.title+' '+x.author+' '+x.parts.map(p=>p.text).join(' ')).toLowerCase().includes(q);
  const L=SG.filter(has).sort((a,b)=>a.title.localeCompare(b.title));
  $('#lyList').innerHTML=L.length?L.map(x=>`<div class="pi ${x.id===CS?'cur':''}" data-id="${x.id}"><span class="grow">${esc(x.title)} <small>${esc(x.author)}</small></span><button class="btn sm pl" data-add="${x.id}" title="Add to the set list">+ Set</button></div>`).join(''):'<div class="empty" style="padding:10px">'+(SG.length?'No songs match.':'No songs yet. Press <b>+ New song</b>.')+'</div>';
  $$('#lyList .pi').forEach(e=>e.onclick=()=>{CS=e.dataset.id;try{localStorage.setItem('sc-song',CS);}catch(x){}lyrRender(true);});
  $$('#lyList [data-add]').forEach(b=>b.onclick=ev=>{ev.stopPropagation();if(!SLST.includes(b.dataset.add)){SLST.push(b.dataset.add);api('/api/song/setlist',{ids:SLST});lyrRender(true);}});
  $('#lySet').innerHTML=SLST.length?SLST.map((id,i)=>{const x=SG.find(s=>s.id===id);return x?`<div class="pi" draggable="true" data-i="${i}" data-id="${id}"><b>${i+1}</b><span class="grow">${esc(x.title)}</span><button class="btn sm" data-rm="${i}">✕</button></div>`:'';}).join(''):'<div class="kbd" style="padding:6px">Press <b>+ Set</b> beside a song to build today’s order.</div>';
  $$('#lySet .pi').forEach(e=>{e.onclick=()=>{CS=e.dataset.id;try{localStorage.setItem('sc-song',CS);}catch(x){}showSong(CS,0);lyrRender(true);};
    e.ondragstart=ev=>{LDRAG=+e.dataset.i;ev.dataTransfer.setData('text/plain','x');};e.ondragover=ev=>{if(LDRAG!==null)ev.preventDefault();};
    e.ondrop=ev=>{ev.preventDefault();const f=LDRAG;LDRAG=null;const t=+e.dataset.i;if(f===null||f===t)return;const [m]=SLST.splice(f,1);SLST.splice(t,0,m);api('/api/song/setlist',{ids:SLST});lyrRender(true);};});
  $$('#lySet [data-rm]').forEach(b=>b.onclick=ev=>{ev.stopPropagation();SLST.splice(+b.dataset.rm,1);api('/api/song/setlist',{ids:SLST});lyrRender(true);});}
function lyrRender(force){
  const sg=curSong(),l=ST&&ST.live,k=JSON.stringify([SG.map(x=>[x.id,x.title]),SLST,CS,LMODE,l&&l.mode==='slide'&&l.slide?[l.slide.deck,l.slide.id]:0,ST&&ST.settings.theme,ST&&ST.settings.media]);if(!force&&k===LKEY)return;if(!force&&document.activeElement&&document.activeElement.closest&&document.activeElement.closest('#lyrForm'))return;LKEY=k;
  $('#v-lyr').classList.toggle('edit',LMODE==='e');$$('#lyMode button').forEach(b=>b.classList.toggle('on',b.dataset.m===LMODE));
  lyrLists();$('#lyTitle').textContent=sg?sg.title:'Lyrics';$('#lyrForm').classList.toggle('hide',LMODE!=='e'||!sg);
  $('#lyHelp').innerHTML=!sg?'':LMODE==='e'?'Edit the words and the order. Changes save by themselves and show on the screen at once if that part is live.':'Click a slide to put it on the screen, then use <kbd>→</kbd> / <kbd>←</kbd>.';
  lyrChips();lyrGrid();if(LMODE==='e'&&sg)lyrForm();}
function lyrChips(){const sg=curSong(),box=$('#lyChips');if(!sg){box.innerHTML='';return;}const lab=id=>{const p=sg.parts.find(x=>x.id===id);return p?abbr(p.label):'?';};
  box.innerHTML=sg.order.map((id,i)=>`<span class="lchip" data-i="${i}" ${LMODE==='e'?'draggable="true"':''} title="${esc((sg.parts.find(x=>x.id===id)||{}).label||'')}">${esc(lab(id))}${LMODE==='e'?'<i data-x="'+i+'">✕</i>':''}</span>`).join('')+(LMODE==='e'?sg.parts.map(p=>`<span class="lchip add" data-p="${p.id}" title="Add ${esc(p.label)} to the order">+ ${esc(abbr(p.label))}</span>`).join(''):'');
  if(LMODE!=='e')return;
  $$('#lyChips [data-x]').forEach(x=>x.onclick=ev=>{ev.stopPropagation();sg.order.splice(+x.dataset.x,1);lyrSave();lyrChips();});
  $$('#lyChips .add').forEach(x=>x.onclick=()=>{sg.order.push(x.dataset.p);lyrSave();lyrChips();});
  $$('#lyChips .lchip:not(.add)').forEach(c=>{c.ondragstart=ev=>{LDRAG=+c.dataset.i;ev.dataTransfer.setData('text/plain','x');};c.ondragover=ev=>{if(LDRAG!==null){ev.preventDefault();c.classList.add('over');}};c.ondragleave=()=>c.classList.remove('over');
    c.ondrop=ev=>{ev.preventDefault();const f=LDRAG,t=+c.dataset.i;LDRAG=null;if(f===null||f===t)return;const [m]=sg.order.splice(f,1);sg.order.splice(t,0,m);lyrSave();lyrChips();};});}
function lyrGrid(){const sg=curSong();if(!sg){$('#lyrGrid').innerHTML='<div class="empty" style="padding:14px;grid-column:1/-1">Choose a song on the left, or press <b>+ New song</b>.</div>';return;}
  $('#lyrGrid').innerHTML=sg.slides.length?sg.slides.map((sl,i)=>sldThumb(sl,i,false,lyFlag)).join(''):'<div class="empty" style="padding:14px;grid-column:1/-1">This song has no words yet. Switch to <b>Edit</b>.</div>';
  $$('#lyrGrid .sld').forEach(c=>c.onclick=()=>showSong(sg.id,+c.dataset.i));}
function lyrSave(){clearTimeout(LSAVE);LSAVE=setTimeout(async()=>{const sg=curSong();if(!sg)return;const r=await api('/api/song/save',{song:sg});if(r.ok){sg.slides=r.song.slides;lyrGrid();$('#lyMsg').textContent='Saved.';}else $('#lyMsg').textContent=r.error;},500);}
function lyrForm(){const sg=curSong(),box=$('#lyrForm');if(!sg)return;const imgs=((ST.settings.media)||[]).filter(m=>m.kind==='image'||m.kind==='video');const bgT=!sg.bg?'':(sg.bg[0]==='#'?'c':'m');
  box.innerHTML=`<div class="two"><div><label class="l">Title</label><input type="text" id="lfTitle" class="lyrform-in" style="width:100%" value="${esc(sg.title)}"></div><div><label class="l">Author / copyright (optional)</label><input type="text" id="lfAuth" class="lyrform-in" style="width:100%" value="${esc(sg.author)}"></div></div>
  <div class="row"><button class="btn sm" id="lfPaste">Paste lyrics…</button><button class="btn sm" id="lfAddPart">+ Add part</button></div>
  <div id="lfPasteBox" class="hide"><textarea id="lfPasteTxt" rows="9" class="lyrform-in" style="width:100%" placeholder="Paste the whole song. Put a name line like Verse 1 or Chorus above each part, or just leave a blank line between parts. A part that appears again is reused automatically."></textarea><div class="row" style="margin-top:6px"><button class="btn pri sm" id="lfPasteGo">Make the parts</button><button class="btn sm" id="lfPasteX">Cancel</button></div></div>
  <div id="lfParts" style="display:grid;gap:10px">${sg.parts.map((p,i)=>`<div class="lpart" data-i="${i}"><div class="row"><input type="text" data-f="label" value="${esc(p.label)}" style="width:150px"><span style="flex:1"></span><button class="btn sm" data-a="use" title="Add to the order">+ Order</button><button class="btn sm" data-a="del">Delete</button></div><textarea rows="${Math.max(3,Math.min(8,p.text.split('\n').length+1))}" data-f="text">${esc(p.text)}</textarea></div>`).join('')}</div>
  <div class="two"><div><label class="l">Lines on one slide</label><select id="lfLines" class="sel">${[1,2,3,4,5,6,8].map(n=>`<option ${n===sg.lines?'selected':''}>${n}</option>`).join('')}</select></div><div><label class="l">Text size: <span id="lfSizeV">${sg.size}</span>%</label><input type="range" id="lfSize" min="50" max="200" step="5" value="${sg.size}"></div></div>
  <div class="two"><div><label class="l">Alignment</label><select id="lfAl" class="sel"><option value="">Theme</option><option value="left" ${sg.align==='left'?'selected':''}>Left</option><option value="center" ${sg.align==='center'?'selected':''}>Centred</option><option value="right" ${sg.align==='right'?'selected':''}>Right</option></select></div>
   <div><label class="l">Position</label><select id="lfVal" class="sel"><option value="">Theme</option><option value="top" ${sg.valign==='top'?'selected':''}>Top</option><option value="middle" ${sg.valign==='middle'?'selected':''}>Middle</option><option value="bottom" ${sg.valign==='bottom'?'selected':''}>Bottom</option></select></div></div>
  <div class="two"><div><label class="l">Background</label><select id="lfBgT" class="sel"><option value="" ${bgT===''?'selected':''}>Theme</option><option value="c" ${bgT==='c'?'selected':''}>One colour</option><option value="m" ${bgT==='m'?'selected':''}>A picture or video</option></select></div>
   <div>${bgT==='c'?`<label class="l">Colour</label><input type="color" id="lfBgC" value="${sg.bg}">`:bgT==='m'?`<label class="l">Picture</label><select id="lfBgM" class="sel">${imgs.map(m=>`<option value="${m.id}" ${'media:'+m.id===sg.bg?'selected':''}>${esc(m.name)}${m.kind==='video'?' (video)':''}</option>`).join('')}</select>`:''}</div></div>
  <div class="two"><div><label class="l">Text colour</label><select id="lfColT" class="sel"><option value="" ${!sg.color?'selected':''}>Theme</option><option value="c" ${sg.color?'selected':''}>Choose…</option></select></div><div>${sg.color?`<label class="l">&nbsp;</label><input type="color" id="lfCol" value="${sg.color}">`:''}</div></div>
  <label class="l" style="color:var(--ink)"><input type="checkbox" id="lfCaps" ${sg.caps?'checked':''}> ALL CAPITALS</label><label class="l" style="color:var(--ink)"><input type="checkbox" id="lfBlank" ${sg.blank!==false?'checked':''}> Blank slide at the end of the song</label>
  <div class="row"><button class="btn pri sm" id="lfShow">Show live</button><button class="btn sm" id="lfDup">Duplicate song</button><button class="btn sm" id="lfDel">Delete song</button></div>`;
  const redo=()=>{lyrSave();lyrForm();};
  $('#lfTitle').oninput=e=>{sg.title=e.target.value;$('#lyTitle').textContent=sg.title||'Lyrics';lyrSave();};$('#lfAuth').oninput=e=>{sg.author=e.target.value;lyrSave();};
  $$('#lfParts .lpart').forEach(c=>{const p=sg.parts[+c.dataset.i];
    c.querySelector('[data-f=label]').oninput=e=>{p.label=e.target.value;lyrSave();lyrChips();};c.querySelector('[data-f=text]').oninput=e=>{p.text=e.target.value;lyrSave();};
    c.querySelector('[data-a=use]').onclick=()=>{sg.order.push(p.id);lyrSave();lyrChips();};
    c.querySelector('[data-a=del]').onclick=()=>{if(confirm('Delete the part "'+p.label+'"?')){sg.parts=sg.parts.filter(x=>x!==p);sg.order=sg.order.filter(i=>i!==p.id);lyrSave();lyrChips();lyrForm();}};});
  $('#lfAddPart').onclick=()=>{const p={id:rid(),label:'Verse '+(sg.parts.filter(x=>/verse/i.test(x.label)).length+1),text:''};sg.parts.push(p);sg.order.push(p.id);lyrSave();lyrChips();lyrForm();};
  $('#lfPaste').onclick=()=>$('#lfPasteBox').classList.toggle('hide');$('#lfPasteX').onclick=()=>$('#lfPasteBox').classList.add('hide');
  $('#lfPasteGo').onclick=()=>{const r=parseLyrics($('#lfPasteTxt').value);if(!r.parts.length)return;if(sg.parts.some(p=>p.text.trim())&&!confirm('Replace the parts this song has now with the pasted words?'))return;sg.parts=r.parts;sg.order=r.order;lyrSave();lyrChips();lyrForm();};
  $('#lfLines').onchange=e=>{sg.lines=+e.target.value;redo();};$('#lfSize').oninput=e=>{sg.size=+e.target.value;$('#lfSizeV').textContent=sg.size;lyrSave();};
  $('#lfAl').onchange=e=>{sg.align=e.target.value;lyrSave();};$('#lfVal').onchange=e=>{sg.valign=e.target.value;lyrSave();};
  $('#lfBgT').onchange=e=>{const v=e.target.value;sg.bg=v===''?'':(v==='c'?'#1a1a40':(imgs[0]?'media:'+imgs[0].id:''));redo();};
  if($('#lfBgC'))$('#lfBgC').oninput=e=>{sg.bg=e.target.value;lyrSave();};if($('#lfBgM'))$('#lfBgM').onchange=e=>{sg.bg='media:'+e.target.value;lyrSave();};
  $('#lfColT').onchange=e=>{sg.color=e.target.value==='c'?'#ffffff':'';redo();};if($('#lfCol'))$('#lfCol').oninput=e=>{sg.color=e.target.value;lyrSave();};
  $('#lfCaps').onchange=e=>{sg.caps=e.target.checked;lyrSave();};$('#lfBlank').onchange=e=>{sg.blank=e.target.checked;lyrSave();};
  $('#lfShow').onclick=()=>showSong(sg.id,0);
  $('#lfDup').onclick=async()=>{const c=JSON.parse(JSON.stringify(sg));c.id='';c.title=sg.title+' copy';const r=await api('/api/song/save',{song:c});if(r.ok){SG.push(r.song);CS=r.id;lyrRender(true);}};
  $('#lfDel').onclick=async()=>{if(confirm('Delete the song "'+sg.title+'"?')){await api('/api/song/delete',{id:sg.id});SG=SG.filter(x=>x.id!==sg.id);SLST=SLST.filter(i=>i!==sg.id);CS=SG.length?SG[0].id:null;lyrRender(true);}};}
$$('#lyMode button').forEach(b=>b.onclick=()=>{LMODE=b.dataset.m;lyrRender(true);});$('#lyQ').oninput=()=>lyrLists();
$('#lyNew').onclick=async()=>{const t=prompt('Song title','');if(!t)return;const r=await api('/api/song/save',{song:{id:'',title:t,parts:[{id:rid(),label:'Verse 1',text:''}]}});if(r.ok){SG.push(r.song);CS=r.id;LMODE='e';try{localStorage.setItem('sc-song',CS);}catch(x){}lyrRender(true);}};
setInterval(()=>{if(!$('#v-lyr').classList.contains('hide')&&ST)lyrRender();},700);
/* slides */
var DK=[],CD=null,SI=0,SMODE="p",SSAVE=null,SKEY="",SDRAG=null;
try{CD=localStorage.getItem('sc-deck');}catch(e){}
const rid=()=>Math.random().toString(36).slice(2,10);
const curDeck=()=>DK.find(d=>d.id===CD)||null;
async function sldOpen(){if(!ST){setTimeout(sldOpen,300);return;}const r=await api('/api/deck/list',{});if(r.ok){DK=r.decks;if(!curDeck())CD=DK.length?DK[0].id:null;sldRender(true);}}
function sldFlag(sl){const l=ST&&ST.live;return l&&l.mode==='slide'&&l.slide&&l.slide.deck===CD&&l.slide.id===sl.id;}
function sldThumb(sl,i,sel,fl){fl=fl||sldFlag;const t=themeOf(ST.settings),mu=id=>'/media/'+id+'?t='+T;let bg=themeBgCss(t,mu),col=t.color;
  let vtag='';if(sl.bg){if(sl.bg[0]==='#')bg=sl.bg;else if((medList().find(x=>x.id===sl.bg.slice(6))||{}).kind==='video'){bg='linear-gradient(135deg,#262a44,#0b0d18)';vtag='<span style="position:absolute;right:4px;top:3px;font-size:9px;opacity:.75;color:#fff">\u25b6 video</span>';}else bg='url("'+mu(sl.bg.slice(6))+'") center/cover no-repeat, #000';}if(sl.color)col=sl.color;
  const al=sl.align||t.align,va={top:'flex-start',middle:'center',bottom:'flex-end'}[sl.valign||'middle'];
  const inner=sl.pp?`<div class="ppth" data-i="${i}" style="position:absolute;inset:0"></div>`:sl.media?`<img src="${mu(sl.media)}" style="width:100%;height:100%;object-fit:contain;display:block">`:`<div class="sx" style="color:${col};font-family:'${sl.font||t.font}',system-ui;font-weight:${t.weight};font-size:${(5.4*(sl.size||100)/100).toFixed(2)}cqw;text-align:${al};justify-content:${va};text-transform:${sl.caps?'uppercase':'none'}">${sl.head?`<div style="font-size:${(sl.hsize||130)/100}em;font-weight:700;margin-bottom:.25em;${sl.hfont?"font-family:'"+sl.hfont+"',system-ui;":''}${sl.hcolor?'color:'+sl.hcolor+';':''}">${esc(sl.head)}</div>`:''}${sl.text||!sl.head?`<div>${esc(sl.text)}</div>`:''}</div>`;
  const first=(sl.head||sl.text||'').split('\n')[0]||(sl.media?'Picture':'(empty)');
  return `<div class="sld ${fl(sl)?'on':''} ${sel?'sel':''}" data-i="${i}"><div class="sth" style="background:${bg}">${inner}${vtag}</div><span class="snum">${sl.label?esc(sl.label):i+1}</span>${fl(sl)?'<span class="live">LIVE</span>':''}<div class="slab">${esc(first)}</div></div>`;}
function sldRender(force){
  const d=curDeck(),l=ST&&ST.live,k=JSON.stringify([d,SMODE,SI,l&&l.mode==='slide'&&l.slide?[l.slide.deck,l.slide.id]:0,ST&&ST.settings.theme,ST&&ST.settings.themes,ST&&ST.settings.media],(kk,v)=>kk==='pp'?1:v);if(!force&&k===SKEY)return;if(!force&&document.activeElement&&document.activeElement.closest&&document.activeElement.closest('#sldForm'))return;SKEY=k;
  $('#v-sld').classList.toggle('edit',SMODE==='e');$$('#sldMode button').forEach(b=>b.classList.toggle('on',b.dataset.m===SMODE));
  $('#sldTools').classList.toggle('hide',SMODE!=='e'||!d);$('#sldForm').classList.toggle('hide',SMODE!=='e'||!d);
  $('#sldHelp').innerHTML=SMODE==='e'?'Pick a slide on the left to edit it. Drag slides to rearrange them. Changes save by themselves and show on the screen at once if that slide is live.':'Click a slide to put it on the screen. Then use <kbd>→</kbd> and <kbd>←</kbd> to move through the deck.';
  $('#sldDeck').innerHTML=DK.length?DK.map(x=>`<option value="${x.id}" ${x.id===CD?'selected':''}>${esc(x.name)} (${x.slides.length})</option>`).join(''):'<option value="">(no decks yet)</option>';
  ['sldRen','sldDup','sldDel'].forEach(i=>$('#'+i).disabled=!d);
  if(!d){$('#sldGrid').innerHTML='<div class="empty" style="padding:14px;grid-column:1/-1">No deck yet. Press <b>+ New deck</b> to start, then switch to <b>Edit</b> to add slides.</div>';return;}
  if(SI>=d.slides.length)SI=Math.max(0,d.slides.length-1);
  $('#sldGrid').innerHTML=d.slides.length?d.slides.map((sl,i)=>sldThumb(sl,i,SMODE==='e'&&i===SI)).join(''):'<div class="empty" style="padding:14px;grid-column:1/-1">This deck is empty. Switch to <b>Edit</b> and press <b>+ Slide</b> or <b>Paste text…</b>.</div>';
  $$('#sldGrid .ppth').forEach(el=>{const sl=d.slides[+el.dataset.i];ppRender(el,sl.pp,id=>'/media/'+id+'?t='+T);});
  $$('#sldGrid .sld').forEach(c=>{const i=+c.dataset.i;
    c.onclick=()=>{if(SMODE==='p'){api('/api/deck/show',{deck:d.id,idx:i}).then(r=>{if(!r.ok)$('#sldMsg').textContent=r.error;});}else{SI=i;sldRender(true);}};
    c.ondblclick=()=>{if(SMODE==='e')api('/api/deck/show',{deck:d.id,idx:i});};
    if(SMODE==='e'){c.draggable=true;
      c.ondragstart=e=>{SDRAG=i;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',String(i));c.classList.add('dragging');};
      c.ondragend=()=>{SDRAG=null;$$('#sldGrid .sld').forEach(x=>x.classList.remove('dragging','over'));};
      c.ondragover=e=>{if(SDRAG!==null&&SDRAG!==i){e.preventDefault();c.classList.add('over');}};c.ondragleave=()=>c.classList.remove('over');
      c.ondrop=e=>{e.preventDefault();const f=SDRAG;SDRAG=null;if(f===null||f===i)return;const [m]=d.slides.splice(f,1);d.slides.splice(i,0,m);SI=i;sldSave();sldRender(true);};}});
  if(SMODE==='e')sldForm();
}
function sldSave(){clearTimeout(SSAVE);SSAVE=setTimeout(async()=>{const d=curDeck();if(!d)return;const r=await api('/api/deck/save',{deck:d});if(!r.ok)$('#sldMsg').textContent=r.error;else $('#sldMsg').textContent='Saved.';},400);}
function sldForm(){const d=curDeck(),sl=d&&d.slides[SI],box=$('#sldForm');if(!sl){box.innerHTML='<div class="empty">Add a slide to start editing.</div>';return;}
  if(sl.pp){box.innerHTML='<div class="empty" style="padding:14px"><b>'+esc(sl.label||'Slide')+'</b><br>This slide came from PowerPoint and shows exactly as it does there. To change it, edit it in PowerPoint and import the file again.</div>';return;}
  sl.size=sl.size||100;sl.text=sl.text||'';
  const imgs=((ST.settings.media)||[]).filter(m=>m.kind==='image'||m.kind==='video'),opt=(sel)=>'<option value="">(none)</option>'+imgs.map(m=>`<option value="${m.id}" ${m.id===sel?'selected':''}>${esc(m.name)}${m.kind==='video'?' (video)':''}</option>`).join('');
  const bgType=!sl.bg?'':(sl.bg[0]==='#'?'c':'m');
  const fopt=(cur)=>'<option value="">Theme font</option>'+FONTS.map(f=>`<option ${f===cur?'selected':''}>${f}</option>`).join('');sl.head=sl.head||'';sl.hsize=sl.hsize||130;
  box.innerHTML=`<div class="hbox"><label class="l">Heading (optional) &ndash; its own font and colour</label><textarea id="sfHead" rows="2" ${sl.media?'disabled':''} placeholder="e.g. Welcome">${esc(sl.head)}</textarea>
   <div class="two"><div><label class="l">Heading font</label><select id="sfHF" class="sel">${fopt(sl.hfont)}</select></div><div><label class="l">Heading colour</label><select id="sfHCT" class="sel"><option value="" ${!sl.hcolor?'selected':''}>Same as body</option><option value="c" ${sl.hcolor?'selected':''}>Choose&hellip;</option></select>${sl.hcolor?`<input type="color" id="sfHC" value="${sl.hcolor}" style="margin-top:6px">`:''}</div></div>
   <label class="l">Heading size: <span id="sfHSV">${sl.hsize}</span>% of body</label><input type="range" id="sfHS" min="60" max="250" step="5" value="${sl.hsize}"></div>
  <div><label class="l">Slide ${SI+1} body text</label><textarea id="sfText" rows="6" ${sl.media?'disabled':''}>${esc(sl.text)}</textarea></div><div><label class="l">Body font</label><select id="sfBF" class="sel">${fopt(sl.font)}</select></div>
  <div><label class="l">Or show a whole picture instead of text</label><select id="sfPic" class="sel">${opt(sl.media)}</select></div>
  <div class="two"><div><label class="l">Background</label><select id="sfBgT" class="sel"><option value="" ${bgType===''?'selected':''}>Theme</option><option value="c" ${bgType==='c'?'selected':''}>One colour</option><option value="m" ${bgType==='m'?'selected':''}>A picture or video</option></select></div>
   <div id="sfBgW">${bgType==='c'?`<label class="l">Colour</label><input type="color" id="sfBgC" value="${sl.bg}">`:bgType==='m'?`<label class="l">Picture</label><select id="sfBgM" class="sel">${opt(sl.bg.slice(6))}</select>`:''}</div></div>
  <div class="two"><div><label class="l">Body text colour</label><select id="sfColT" class="sel"><option value="" ${!sl.color?'selected':''}>Theme</option><option value="c" ${sl.color?'selected':''}>Choose…</option></select></div><div>${sl.color?`<label class="l">&nbsp;</label><input type="color" id="sfCol" value="${sl.color}">`:''}</div></div>
  <div><label class="l">Text size: <span id="sfSizeV">${sl.size}</span>%</label><input type="range" id="sfSize" min="50" max="200" step="5" value="${sl.size}"></div>
  <div class="two"><div><label class="l">Alignment</label><select id="sfAl" class="sel"><option value="">Theme</option><option value="left" ${sl.align==='left'?'selected':''}>Left</option><option value="center" ${sl.align==='center'?'selected':''}>Centred</option><option value="right" ${sl.align==='right'?'selected':''}>Right</option></select></div>
   <div><label class="l">Position</label><select id="sfVal" class="sel"><option value="">Theme</option><option value="top" ${sl.valign==='top'?'selected':''}>Top</option><option value="middle" ${sl.valign==='middle'?'selected':''}>Middle</option><option value="bottom" ${sl.valign==='bottom'?'selected':''}>Bottom</option></select></div></div>
  <div class="row"><button class="btn pri sm" id="sfShow">Show live</button><button class="btn sm" id="sfDup">Duplicate</button><button class="btn sm" id="sfDel">Delete slide</button></div>`;
  const ch=(fn,re)=>{fn();sldSave();re?sldRender(true):sldRender(true);};
  $('#sfText').oninput=e=>{sl.text=e.target.value;sldSave();refreshThumb();};$('#sfHead').oninput=e=>{sl.head=e.target.value;sldSave();refreshThumb();};
  $('#sfHF').onchange=e=>{sl.hfont=e.target.value;ch(()=>{});};$('#sfBF').onchange=e=>{sl.font=e.target.value;ch(()=>{});};
  $('#sfHCT').onchange=e=>{sl.hcolor=e.target.value==='c'?'#ffd34d':'';ch(()=>{});};if($('#sfHC'))$('#sfHC').oninput=e=>{sl.hcolor=e.target.value;sldSave();refreshThumb();};
  $('#sfHS').oninput=e=>{sl.hsize=+e.target.value;$('#sfHSV').textContent=sl.hsize;sldSave();refreshThumb();};
  $('#sfPic').onchange=e=>{sl.media=e.target.value;ch(()=>{});};
  $('#sfBgT').onchange=e=>{const v=e.target.value;sl.bg=v===''?'':(v==='c'?'#1a1a40':(imgs[0]?'media:'+imgs[0].id:''));ch(()=>{});};
  if($('#sfBgC'))$('#sfBgC').oninput=e=>{sl.bg=e.target.value;sldSave();refreshThumb();};
  if($('#sfBgM'))$('#sfBgM').onchange=e=>{sl.bg=e.target.value?'media:'+e.target.value:'';ch(()=>{});};
  $('#sfColT').onchange=e=>{sl.color=e.target.value==='c'?'#ffffff':'';ch(()=>{});};
  if($('#sfCol'))$('#sfCol').oninput=e=>{sl.color=e.target.value;sldSave();refreshThumb();};
  $('#sfSize').oninput=e=>{sl.size=+e.target.value;$('#sfSizeV').textContent=sl.size;sldSave();refreshThumb();};
  $('#sfAl').onchange=e=>{sl.align=e.target.value;ch(()=>{});};$('#sfVal').onchange=e=>{sl.valign=e.target.value;ch(()=>{});};
  $('#sfShow').onclick=()=>api('/api/deck/show',{deck:d.id,idx:SI});
  $('#sfDup').onclick=()=>{d.slides.splice(SI+1,0,Object.assign({},sl,{id:rid()}));SI++;sldSave();sldRender(true);};
  $('#sfDel').onclick=()=>{if(confirm('Delete this slide?')){d.slides.splice(SI,1);sldSave();sldRender(true);}};}
function refreshThumb(){const d=curDeck(),sl=d&&d.slides[SI],c=$(`#sldGrid .sld[data-i="${SI}"]`);if(!sl||!c)return;const tmp=document.createElement('div');tmp.innerHTML=sldThumb(sl,SI,true);c.replaceWith(tmp.firstChild);const n=$(`#sldGrid .sld[data-i="${SI}"]`);if(n){n.onclick=()=>{SI=+n.dataset.i;sldRender(true);};}SKEY='';}
$$('#sldMode button').forEach(b=>b.onclick=()=>{SMODE=b.dataset.m;sldRender(true);});
$('#sldDeck').onchange=e=>{CD=e.target.value;try{localStorage.setItem('sc-deck',CD);}catch(x){}SI=0;sldRender(true);};
async function sldSaveNow(d){const r=await api('/api/deck/save',{deck:d});if(r.ok){const i=DK.findIndex(x=>x.id===r.id);if(i>=0)DK[i]=r.deck;else DK.push(r.deck);CD=r.id;try{localStorage.setItem('sc-deck',CD);}catch(x){}}else $('#sldMsg').textContent=r.error;return r;}
function sldGotDeck(r){const m=$('#sldMsg');const i=DK.findIndex(x=>x.id===r.id);if(i>=0)DK[i]=r.deck;else DK.push(r.deck);CD=r.id;try{localStorage.setItem('sc-deck',CD);}catch(x){}SI=0;sldRender(true);
  m.textContent='Imported '+r.slides+' slide'+(r.slides===1?'':'s')+(r.skipped?'; '+r.skipped+' hidden slide'+(r.skipped===1?' was':'s were')+' left out':'')+'.';}
$('#sldPpt').onclick=()=>$('#sldPptFile').click();
$('#sldPptFile').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f)return;const m=$('#sldMsg');m.textContent='Reading '+f.name+'\u2026';
  const r=await fetch('/api/deck/pptx?name='+encodeURIComponent(f.name)+'&t='+T,{method:'POST',headers:{'X-Token':T},body:f}).then(r=>r.json()).catch(()=>({ok:false,error:'Upload failed.'}));
  if(!r.ok){m.textContent=r.error;return;}sldGotDeck(r);};
$('#sldNew').onclick=async()=>{const n=prompt('Name for the new deck','New deck');if(!n)return;await sldSaveNow({id:'',name:n,slides:[{id:rid(),text:''}]});SI=0;SMODE='e';sldRender(true);};
$('#sldRen').onclick=async()=>{const d=curDeck(),n=d&&prompt('New name',d.name);if(n){d.name=n;await sldSaveNow(d);sldRender(true);}};
$('#sldDup').onclick=async()=>{const d=curDeck();if(!d)return;await sldSaveNow({id:'',name:d.name+' copy',slides:d.slides.map(x=>Object.assign({},x,{id:rid()}))});SI=0;sldRender(true);};
$('#sldDel').onclick=async()=>{const d=curDeck();if(d&&confirm('Delete the deck "'+d.name+'" and all its slides?')){await api('/api/deck/delete',{id:d.id});DK=DK.filter(x=>x.id!==d.id);CD=DK.length?DK[0].id:null;sldRender(true);}};
$('#sldAdd').onclick=()=>{const d=curDeck();if(!d)return;d.slides.splice(SI+1,0,{id:rid(),text:''});SI=Math.min(SI+1,d.slides.length-1);sldSave();sldRender(true);};
$('#sldAddPic').onclick=()=>{const d=curDeck(),im=((ST.settings.media)||[]).find(m=>m.kind==='image');if(!d)return;if(!im){$('#sldMsg').textContent='Add a picture on the Media page first.';return;}d.slides.splice(SI+1,0,{id:rid(),text:'',media:im.id});SI=Math.min(SI+1,d.slides.length-1);sldSave();sldRender(true);};
$('#sldPaste').onclick=()=>$('#sldPasteBox').classList.toggle('hide');$('#sldPasteX').onclick=()=>$('#sldPasteBox').classList.add('hide');
$('#sldPasteGo').onclick=()=>{const d=curDeck();if(!d)return;const parts=$('#sldPasteTxt').value.split(/\n\s*\n/).map(x=>x.trim()).filter(Boolean);if(!parts.length)return;
  const at=d.slides.length===1&&!d.slides[0].text&&!d.slides[0].media?0:d.slides.length;if(at===0)d.slides=[];parts.forEach(p=>d.slides.push({id:rid(),text:p}));$('#sldPasteTxt').value='';$('#sldPasteBox').classList.add('hide');SI=at;sldSave();sldRender(true);};
setInterval(()=>{if(!$('#v-sld').classList.contains('hide')&&ST)sldRender();},700);
/* media library */
let MSEL=null,MKEY='';
const NEEDCONV=!document.createElement('video').canPlayType('video/mp4; codecs="avc1.42E01E"')||localStorage.getItem('sc-forceconv')==='1';   // this window cannot play H.264 (.mp4)
const medList=()=>(ST&&ST.settings.media)||[];
const medUnplayable=m=>m.kind==='video'&&NEEDCONV&&m.ext!=='.webm';
function convText(m){if(m.conv==='queued')return 'Waiting to convert\u2026';if(m.conv==='running')return 'Converting '+(m.pct||0)+'%';if(m.conv==='failed')return "Couldn't convert";return medUnplayable(m)?"Can't play here":'';}
const medLive=()=>ST&&ST.live.mlay&&ST.live.media?ST.live.media:null;
let MDRAG=null;
async function medMove(from,to){const ids=medList().map(m=>m.id),fi=ids.indexOf(from),ti=ids.indexOf(to);if(fi<0||ti<0)return;ids.splice(fi,1);ids.splice(ti,0,from);await api('/api/media/order',{ids});}
function medRender(force){
  const L=medLive();bgvSync();medConvInfo();$$('#medGrid .cvb').forEach(b=>{const m=medList().find(x=>x.id===b.dataset.id);if(m){b.textContent=convText(m);}});
  const k=JSON.stringify([medList().map(m=>[m.id,m.name,m.kind,m.ext,m.conv||'',m.pct?1:0]),L&&L.id,L&&L.paused,MSEL]);if(!force&&k===MKEY)return;MKEY=k;
  $('#medGrid').innerHTML=medList().length?medList().map(m=>`<div class="medc ${m.id===MSEL?'sel':''} ${L&&L.id===m.id?'on':''}" data-id="${m.id}">${m.kind==='video'?`<video muted preload="metadata" src="/media/${m.id}?t=${T}#t=0.4"></video>`:`<img loading="lazy" src="/media/${m.id}?t=${T}">`}${L&&L.id===m.id?'<span class="live">ON SCREEN</span>':''}${convText(m)?`<span class="cvb ${m.conv==='running'||m.conv==='queued'?'work':''}" data-id="${m.id}" title="${esc(m.err||'')}">${convText(m)}</span>`:''}<span class="kd">${m.kind==='video'?'VIDEO':'PICTURE'}</span><span class="acts2"><span data-a="left" title="Move earlier">\u25c0</span><span data-a="right" title="Move later">\u25b6</span><span data-a="pin" title="Pin to the Board">\u2606</span><span data-a="ren" title="Rename">\u270e</span><span data-a="del" title="Delete">\u2715</span></span><div class="nm">${esc(m.name)}</div></div>`).join(''):'<div class="empty" style="padding:14px;grid-column:1/-1">Nothing here yet. Choose pictures or videos above.</div>';
  $$('#medGrid .medc').forEach(c=>c.onclick=e=>{const a=e.target.dataset&&e.target.dataset.a;MSEL=c.dataset.id;if(a){medAct(a,c.dataset.id);return;}medRender(true);medShowNow();});
  $$('#medGrid .medc').forEach(c=>{c.draggable=true;
    c.ondragstart=e=>{MDRAG=c.dataset.id;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',MDRAG);c.classList.add('dragging');};
    c.ondragend=()=>{MDRAG=null;$$('#medGrid .medc').forEach(x=>x.classList.remove('dragging','over'));};
    c.ondragover=e=>{if(MDRAG&&MDRAG!==c.dataset.id){e.preventDefault();c.classList.add('over');}};
    c.ondragleave=()=>c.classList.remove('over');
    c.ondrop=e=>{e.preventDefault();c.classList.remove('over');const f=MDRAG;MDRAG=null;if(f&&f!==c.dataset.id)medMove(f,c.dataset.id);};});
  const vid=L&&L.kind==='video';$('#medVid').style.display=vid?'flex':'none';$('#medPause').textContent=vid&&L.paused?'Play':'Pause';
}
async function medUpload(files){const out=[];let i=0;for(const f of files){i++;$('#medBusy').textContent='Adding '+i+' of '+files.length+': '+f.name+'…';
  const r=await fetch('/api/media/upload?name='+encodeURIComponent(f.name)+'&conv='+(NEEDCONV?1:0)+'&t='+T,{method:'POST',headers:{'X-Token':T},body:f}).then(r=>r.json()).catch(()=>({ok:false,error:'Upload failed.'}));
  if(r.ok){out.push(r.item);}else alert(f.name+': '+r.error);}
  $('#medBusy').textContent=out.length?'Added '+out.length+'.':'';return out;}

$('#medFile').onchange=async e=>{const it=await medUpload([...e.target.files]);e.target.value='';if(it.length)MSEL=it[0].id;setTimeout(()=>medRender(true),300);};
async function medShowNow(){const m=medList().find(x=>x.id===MSEL);if(!m)return;
  if(medUnplayable(m)){$('#medMsg').textContent=m.conv==='running'||m.conv==='queued'?'This video is still being converted. It can be shown in a moment.':"This video can't play in this window yet. Use the Convert button above first.";return;}const r=await api('/api/media/show',{id:m.id,fit:$('#medFit').value,loop:$('#medLoop').checked,muted:!$('#medSound').checked});$('#medMsg').textContent=r.ok?'':r.error;}
async function medAct(a,id){const m=medList().find(x=>x.id===id);if(!m)return;
  if(a==='left'||a==='right'){const ids=medList().map(x=>x.id),i=ids.indexOf(id),j=a==='left'?i-1:i+1;if(j<0||j>=ids.length)return;[ids[i],ids[j]]=[ids[j],ids[i]];await api('/api/media/order',{ids});return;}
  if(a==='ren'){const n=prompt('New name',m.name);if(n)await api('/api/media/rename',{id,name:n});}
  else if(a==='del'){if(confirm('Delete "'+m.name+'" from the library?')){await api('/api/media/delete',{id});MSEL=null;}}
  else{const r=await api('/api/board',{op:'get'});const x=await api('/api/board',{op:'save',tiles:(r.tiles||[]).concat([{label:m.name,action:{type:'app_media',id,name:m.name,loop:$('#medLoop').checked}}])});$('#medMsg').textContent=x.ok?'Pinned "'+m.name+'" to the Board.':x.error;}}
$('#medHide').onclick=()=>api('/api/clear',{layer:'media'});
function medConvInfo(){const box=$('#medConv');if(!box||!ST)return;const L=medList(),work=L.filter(m=>m.conv==='running'||m.conv==='queued'),bad=L.filter(m=>medUnplayable(m)&&!m.conv),fail=L.filter(m=>m.conv==='failed');
  let t='';if(work.length)t='Converting '+work.length+' video'+(work.length>1?'s':'')+' so this window can play '+(work.length>1?'them':'it')+'. It takes about as long as the video lasts. You can keep working.';
  else if(bad.length)t=bad.length+' video'+(bad.length>1?'s':'')+" can't play in this window yet. "+(ST.ffok?'<button class="btn sm pri" id="medConvGo">Convert '+(bad.length>1?'them':'it')+'</button>':'The video converter (ffmpeg) was not found, so they cannot be converted. Install ffmpeg, or start the app with the "browser window" shortcut.');
  else if(fail.length)t=fail.length+" video"+(fail.length>1?'s':'')+" couldn't be converted: "+esc(fail[0].err||'unknown problem');
  const k=t;if(box.dataset.k!==k){box.dataset.k=k;box.innerHTML=t;box.classList.toggle('hide',!t);box.classList.toggle('bad',!work.length&&!bad.length&&fail.length>0);const g=$('#medConvGo');if(g)g.onclick=async()=>{g.disabled=true;const r=await api('/api/media/convert',{});if(!r.ok)$('#medMsg').textContent=r.error;};}}
function bgvSave(){clearTimeout(bgvSave.t);bgvSave.t=setTimeout(async()=>{const r=await api('/api/bgvideo',{id:$('#bgvSel').value,dim:+$('#bgvDim').value,scripture:$('#bgvScr').checked,lyrics:$('#bgvLy').checked,slides:$('#bgvSl').checked,idle:$('#bgvIdle').checked});$('#bgvMsg').textContent=r.ok?'':r.error;},120);}
function bgvSync(){if(!ST)return;const BV=ST.settings.bgvideo||{},sel=$('#bgvSel');if(!sel)return;
  const vids=medList().filter(m=>m.kind==='video'),k=JSON.stringify([vids.map(v=>[v.id,v.name,v.ext,v.conv||'']),BV.id||'']);
  if(sel.dataset.k!==k&&document.activeElement!==sel){sel.dataset.k=k;sel.innerHTML='<option value="">(none)</option>'+vids.map(v=>{const bad=medUnplayable(v);return `<option value="${v.id}" ${bad?'disabled':''} ${v.id===BV.id?'selected':''}>${esc(v.name)}${bad?(v.conv==='running'||v.conv==='queued'?' (converting\u2026)':' (convert first)'):''}</option>`;}).join('');sel.value=BV.id||'';}
  const ae=document.activeElement;if(ae!==$('#bgvDim')){$('#bgvDim').value=BV.dim!=null?BV.dim:35;}$('#bgvDimN').textContent=$('#bgvDim').value+'%';
  [['#bgvScr','scripture',true],['#bgvLy','lyrics',true],['#bgvSl','slides',true],['#bgvIdle','idle',false]].forEach(([id,key,def])=>{if(ae!==$(id))$(id).checked=BV[key]!=null?!!BV[key]:def;});}
['#bgvSel','#bgvScr','#bgvLy','#bgvSl','#bgvIdle'].forEach(id=>$(id).onchange=bgvSave);$('#bgvDim').oninput=()=>{$('#bgvDimN').textContent=$('#bgvDim').value+'%';bgvSave();};
$('#medPause').onclick=()=>{const L=medLive();api('/api/media/ctl',{op:L&&L.paused?'play':'pause'}).then(r=>{if(!r.ok)$('#medMsg').textContent=r.error;});};
$('#medRestart').onclick=()=>api('/api/media/ctl',{op:'restart'}).then(r=>{if(!r.ok)$('#medMsg').textContent=r.error;});
$('#medFit').onchange=()=>{if(medLive())api('/api/media/ctl',{op:'fit',value:$('#medFit').value});};
$('#medLoop').onchange=()=>{if(medLive())api('/api/media/ctl',{op:'loop',value:$('#medLoop').checked});};
$('#medSound').onchange=()=>{if(medLive())api('/api/media/ctl',{op:'mute',value:!$('#medSound').checked});};
setInterval(()=>{if(!$('#v-med').classList.contains('hide'))medRender();if($('#setd').open&&!$('#set-thm').classList.contains('hide'))thList();},900);
/* themes */
const FONTS=['Segoe UI','Arial','Georgia','Times New Roman','Verdana','Calibri','Candara','Cambria','Trebuchet MS','Palatino Linotype','Impact'];
const TF=[{k:'name',l:'Theme name',t:'text',w:1},
 {k:'bgType',l:'Background',t:'sel',o:[['color','One colour'],['gradient','Two-colour blend'],['image','A picture']]},{k:'bg',l:'Background colour',t:'color'},
 {k:'bg2',l:'Second colour',t:'color',if:['bgType','gradient']},{k:'angle',l:'Blend direction',t:'range',min:0,max:360,step:5,if:['bgType','gradient']},
 {k:'bgImage',l:'Picture',t:'media',if:['bgType','image']},{k:'dim',l:'Darken the picture',t:'range',min:0,max:0.9,step:0.05,if:['bgType','image']},
 {k:'color',l:'Text colour',t:'color'},{k:'font',l:'Font',t:'sel',o:FONTS.map(f=>[f,f])},
 {k:'weight',l:'Boldness',t:'sel',o:[[400,'Normal'],[500,'Medium'],[700,'Bold'],[900,'Extra bold']]},{k:'maxSize',l:'Biggest text size',t:'range',min:6,max:22,step:1},
 {k:'align',l:'Alignment',t:'sel',o:[['left','Left'],['center','Centred'],['right','Right']]},{k:'valign',l:'Text position',t:'sel',o:[['top','Top'],['middle','Middle'],['bottom','Bottom']]},
 {k:'lineH',l:'Line spacing',t:'range',min:1,max:1.8,step:0.05},{k:'padX',l:'Side margin',t:'range',min:0,max:20,step:1},{k:'padY',l:'Top margin',t:'range',min:0,max:20,step:1},
 {k:'shadow',l:'Soft shadow behind the text',t:'chk'},{k:'outline',l:'Outline thickness',t:'range',min:0,max:8,step:0.5},{k:'outlineColor',l:'Outline colour',t:'color',if:['outline','>0']},
 {k:'italic',l:'Italic',t:'chk'},{k:'caps',l:'ALL CAPITALS',t:'chk'},
 {k:'refShow',l:'Show the reference (like John 3:16)',t:'chk'},{k:'refPos',l:'Reference position',t:'sel',o:[['br','Bottom right'],['bl','Bottom left'],['bc','Bottom centre'],['tc','Top centre'],['tl','Top left'],['tr','Top right']]},
 {k:'refColor',l:'Reference colour',t:'color'},{k:'refSize',l:'Reference size',t:'range',min:2,max:8,step:0.2}];
let TSEL=null,TED=null,TSAVE=null,TLK='';
const allThemes=()=>BUILTIN_THEMES.concat((ST&&ST.settings.themes)||[]);
function thList(force){const cur=ST.settings.theme,k=JSON.stringify([ST.settings.themes,cur,TSEL]);if(!force&&k===TLK)return;TLK=k;
  $('#thList').innerHTML=allThemes().map(t=>`<div class="pi ${t.id===TSEL?'cur':''}" data-id="${t.id}"><span class="grow">${esc(t.name)}</span><small>${t.id===cur?'in use':(t.builtin?'built in':'')}</small></div>`).join('');
  $$('#thList .pi').forEach(e=>e.onclick=()=>thPick(e.dataset.id));}
function thPick(id){clearTimeout(TSAVE);TSEL=id;const t=allThemes().find(x=>x.id===id)||BUILTIN_THEMES[0];TED=Object.assign({},THEME_DEF,t);if(t.builtin){TED.font=ST.settings.font||TED.font;TED.align=ST.settings.align||TED.align;}
  TED.layers=JSON.parse(JSON.stringify(t.layers||[]));TED.lwlayers=JSON.parse(JSON.stringify(t.lwlayers||[]));TED.box=t.box?Object.assign({},t.box):null;TSELI=null;
  thList(true);thForm();thPreview();thDesign();}
function thForm(){const ro=!!TED.builtin;const show=f=>!f.if||(f.if[1]==='>0'?+TED[f.if[0]]>0:TED[f.if[0]]===f.if[1]);
  $('#thForm').innerHTML=TF.filter(show).map(f=>{const v=TED[f.k];let c='';
    if(f.t==='text')c=`<input type="text" data-k="${f.k}" value="${esc(String(v||''))}" ${ro?'disabled':''}>`;
    else if(f.t==='color')c=`<input type="color" data-k="${f.k}" value="${v}" ${ro?'disabled':''}>`;
    else if(f.t==='range')c=`<input type="range" data-k="${f.k}" min="${f.min}" max="${f.max}" step="${f.step}" value="${v}" ${ro?'disabled':''}>`;
    else if(f.t==='chk')c=`<label class="kbd"><input type="checkbox" data-k="${f.k}" ${v?'checked':''} ${ro?'disabled':''}> on</label>`;
    else if(f.t==='sel')c=`<select class="sel" data-k="${f.k}" ${ro?'disabled':''}>${f.o.map(o=>`<option value="${o[0]}" ${String(o[0])===String(v)?'selected':''}>${esc(String(o[1]))}</option>`).join('')}</select>`;
    else if(f.t==='media')c=`<select class="sel" data-k="${f.k}" ${ro?'disabled':''}><option value="">(choose a picture)</option>${medList().filter(m=>m.kind==='image').map(m=>`<option value="${m.id}" ${m.id===v?'selected':''}>${esc(m.name)}</option>`).join('')}</select><input type="file" accept="image/*" data-add="1" ${ro?'disabled':''} style="margin-top:4px">`;
    return `<div class="${f.w?'wide':''}"><label class="l">${esc(f.l)}</label>${c}</div>`;}).join('');
  $$('#thForm [data-k]').forEach(el=>{const k=el.dataset.k;el.oninput=el.onchange=()=>{TED[k]=el.type==='checkbox'?el.checked:(el.type==='range'?+el.value:(['weight'].includes(k)?+el.value:el.value));
    if(['bgType','outline'].includes(k))thForm();thPreview();thSave();};});
  const add=$('#thForm [data-add]');if(add)add.onchange=async e=>{const it=await medUpload([...e.target.files]);if(it.length){TED.bgImage=it[0].id;await new Promise(r=>setTimeout(r,400));thForm();thPreview();thSave();}};
  $('#thUse').disabled=false;$('#thDel').style.display=ro?'none':'';$('#thCopy').style.display=ro?'':'none';}
function thMu(id){return '/media/'+id+'?t='+T;}
function thPreview(){applyTheme(TED,{root:$('#thPrev'),dim:$('#thDim'),box:$('#thBox'),txt:$('#thTxt'),ref:$('#thRef'),layB:$('#thLB'),layF:$('#thLF')},'cqmin',thMu);$('#thTxt').style.fontSize=Math.min(TED.maxSize,6.2)+'cqmin';
  const lw=THM==='lw',P=$('#thPrev'),L=$('#thPrevL');P.classList.toggle('hide',lw);L.classList.toggle('hide',!lw);
  if(lw){const h=(ST.settings.lw_h||20)*0.76;L.style.aspectRatio=(167.8/h).toFixed(2);L.style.fontFamily='"'+TED.font+'",system-ui,Arial,sans-serif';
    thLayers($('#thLBl'),(TED.lwlayers||[]).filter(i=>i.z!=='front'),thMu);thLayers($('#thLFl'),(TED.lwlayers||[]).filter(i=>i.z==='front'),thMu);}}
/* ---- shapes, text, pictures, videos ---- */
let THM='full',TSELI=null;
const thKey=()=>THM==='lw'?'lwlayers':'layers',thItems=()=>TED[thKey()]||(TED[thKey()]=[]),thSelItem=()=>thItems().find(i=>i.id===TSELI);
const thName=i=>({shape:'Shape',text:'Text',pic:'Picture',vid:'Video'}[i.k])+(i.k==='text'?': '+(i.t||'').slice(0,18):(i.k==='pic'||i.k==='vid')&&i.m?': '+((medList().find(m=>m.id===i.m)||{}).name||''):'');
function thDesign(){const ro=!!TED.builtin;$$('#thTools [data-add]').forEach(b=>b.disabled=ro);$('#thAreaBtn').style.display=THM==='full'?'':'none';$('#thAreaBtn').disabled=ro;
  $$('#thMode button').forEach(b=>b.classList.toggle('on',b.dataset.m===THM));
  const L=thItems();let h=ro?'<div class="kbd">This theme is built in. Press <b>Make a copy to edit</b> first, then add items.</div>':'';
  if(THM==='full'&&TED.box)h+=`<div class="thitem ${TSELI==='box'?'cur':''}" data-id="box"><span class="grow">Verse area</span><small>moved</small><button class="btn sm" data-x="boxreset" title="Put the verse area back to full screen">Reset</button></div>`;
  h+=L.map((i,n)=>`<div class="thitem ${i.id===TSELI?'cur':''}" data-id="${i.id}"><span class="grow">${esc(thName(i))}</span><small>${i.z==='front'?'in front':'behind'}</small><button class="btn sm" data-x="up" title="Bring forward">&uarr;</button><button class="btn sm" data-x="dn" title="Send backward">&darr;</button><button class="btn sm" data-x="dup" title="Duplicate">&#10064;</button><button class="btn sm" data-x="del" title="Delete">&times;</button></div>`).join('');
  if(!L.length&&!ro&&!(THM==='full'&&TED.box))h+='<div class="kbd">Nothing added yet. Use the buttons above.</div>';
  $('#thItems').innerHTML=h;$$('#thItems .thitem').forEach(e=>e.onclick=ev=>{const x=ev.target.dataset&&ev.target.dataset.x,id=e.dataset.id,L=thItems(),n=L.findIndex(i=>i.id===id);
    if(x==='boxreset'){TED.box=null;if(TSELI==='box')TSELI=null;thSave();thPreview();thDesign();return;}
    if(x==='del'){L.splice(n,1);if(TSELI===id)TSELI=null;}else if(x==='up'&&n<L.length-1)[L[n],L[n+1]]=[L[n+1],L[n]];else if(x==='dn'&&n>0)[L[n],L[n-1]]=[L[n-1],L[n]];
    else if(x==='dup'){const c=Object.assign({},L[n],{id:Math.random().toString(36).slice(2,10),x:L[n].x+3,y:L[n].y+3});L.splice(n+1,0,c);TSELI=c.id;}
    else{TSELI=id;thDesign();return;}
    thSave();thPreview();thDesign();});
  thProps();thCanvas();}
function thGeo(){return TSELI==='box'?(TED.box||{x:0,y:0,w:100,h:100}):thSelItem();}
function thCanvas(){const host=$(THM==='lw'?'#thCvL':'#thCv');if(!host)return;const ro=!!TED.builtin;let h='';
  if(!ro){if(THM==='full'&&(TSELI==='box')){const b=TED.box||{x:0,y:0,w:100,h:100};h+=`<div class="thsel box on" data-id="box" style="left:${b.x}%;top:${b.y}%;width:${b.w}%;height:${b.h}%"><i data-h="nw"></i><i data-h="ne"></i><i data-h="sw"></i><i data-h="se"></i></div>`;}
  thItems().forEach(i=>{h+=`<div class="thsel ${i.id===TSELI?'on':''}" data-id="${i.id}" style="left:${i.x}%;top:${i.y}%;width:${i.w}%;height:${i.h}%;${i.rot?'transform:rotate('+i.rot+'deg)':''}"><i data-h="nw"></i><i data-h="ne"></i><i data-h="sw"></i><i data-h="se"></i></div>`;});}
  host.innerHTML=h;}
function thLive(){const g=thGeo();if(!g)return;const fr=$((THM==='lw'?'#thCvL':'#thCv')+' .thsel[data-id="'+TSELI+'"]');if(fr){fr.style.left=g.x+'%';fr.style.top=g.y+'%';fr.style.width=g.w+'%';fr.style.height=g.h+'%';if(TSELI!=='box')fr.style.transform=g.rot?'rotate('+g.rot+'deg)':'';}
  if(TSELI==='box')thPreview();else{const el=$((THM==='lw'?'#thPrevL':'#thPrev')+' .thi[data-id="'+TSELI+'"]');if(el)thGeom(el,g);}}
/* snap guides: edges and centres stick to the screen's edges and middle and to the other items (hold Alt to move freely) */
function thSnap(pos,size,axis,edgeOnly,out){const T=1.3,cur=thGeo(),k=axis,s2=axis==='x'?'w':'h',tg=[0,50,100];
  thItems().forEach(i=>{if(i===cur)return;tg.push(i[k],i[k]+i[s2]/2,i[k]+i[s2]);});
  if(THM==='full'&&TED.box&&TSELI!=='box'){const b=TED.box;tg.push(b[k],b[k]+b[s2]/2,b[k]+b[s2]);}
  const pts=edgeOnly?[pos]:[pos,pos+size/2,pos+size];let best=null;
  pts.forEach(p=>tg.forEach(t=>{const d=t-p;if(Math.abs(d)<T&&(best===null||Math.abs(d)<Math.abs(best.d)))best={d,t};}));
  if(best){out.push(best.t);return best.d;}return 0;}
function thGuides(host,gx,gy){host.querySelectorAll('.thguide').forEach(n=>n.remove());
  gx.forEach(v=>{const d=document.createElement('div');d.className='thguide v';d.style.left=v+'%';host.appendChild(d);});
  gy.forEach(v=>{const d=document.createElement('div');d.className='thguide h';d.style.top=v+'%';host.appendChild(d);});}
function thCvDown(e){if(TED.builtin)return;const host=e.currentTarget,fr=e.target.closest('.thsel'),hd=e.target.dataset&&e.target.dataset.h;
  if(!fr){TSELI=null;thDesign();return;}
  const id=fr.dataset.id;if(TSELI!==id){TSELI=id;thDesign();}if(id==='box'&&!TED.box)TED.box={x:0,y:0,w:100,h:100};
  const g=thGeo();if(!g)return;const r=host.getBoundingClientRect(),sx=e.clientX,sy=e.clientY,o={x:g.x,y:g.y,w:g.w,h:g.h};e.preventDefault();
  const mv=ev=>{const dx=(ev.clientX-sx)/r.width*100,dy=(ev.clientY-sy)/r.height*100,G=thGeo();
    const sn=!ev.altKey,gx=[],gy=[];
    if(!hd){let x=o.x+dx,y=o.y+dy;if(sn){const a=thSnap(x,o.w,'x',false,gx),b=thSnap(y,o.h,'y',false,gy);x+=a;y+=b;}G.x=+x.toFixed(1);G.y=+y.toFixed(1);}
    else{let x=o.x,y=o.y,w=o.w,h=o.h;if(hd.includes('e'))w=o.w+dx;if(hd.includes('s'))h=o.h+dy;if(hd.includes('w')){x=o.x+dx;w=o.w-dx;}if(hd.includes('n')){y=o.y+dy;h=o.h-dy;}
      if(sn){if(hd.includes('e')){w+=thSnap(x+w,0,'x',true,gx);}if(hd.includes('w')){const d=thSnap(x,0,'x',true,gx);x+=d;w-=d;}if(hd.includes('s')){h+=thSnap(y+h,0,'y',true,gy);}if(hd.includes('n')){const d=thSnap(y,0,'y',true,gy);y+=d;h-=d;}}
      if(w<2){if(hd.includes('w'))x-=2-w;w=2;}if(h<2){if(hd.includes('n'))y-=2-h;h=2;}G.x=+x.toFixed(1);G.y=+y.toFixed(1);G.w=+w.toFixed(1);G.h=+h.toFixed(1);}
    thLive();thGuides(host,gx,gy);};
  const up=()=>{document.removeEventListener('pointermove',mv);document.removeEventListener('pointerup',up);thGuides(host,[],[]);thProps();thSave();};
  document.addEventListener('pointermove',mv);document.addEventListener('pointerup',up);}
$('#thCv').addEventListener('pointerdown',thCvDown);$('#thCvL').addEventListener('pointerdown',thCvDown);
function thProps(){const box=$('#thProps'),ro=!!TED.builtin,it=TSELI==='box'?null:thSelItem();
  if(TSELI==='box'&&!ro){const b=TED.box||{x:0,y:0,w:100,h:100};box.innerHTML='<div class="wide kbd">The verse area is where the verse and its reference appear. Drag it on the preview, or type the numbers (percent of the screen).</div>'+['x','y','w','h'].map(k=>`<div><label class="l">${{x:'Left',y:'Top',w:'Width',h:'Height'}[k]}</label><input type="number" data-b="${k}" value="${b[k]}" step="1"></div>`).join('');
    $$('#thProps [data-b]').forEach(el=>el.oninput=()=>{if(!TED.box)TED.box={x:0,y:0,w:100,h:100};TED.box[el.dataset.b]=+el.value;thLive();thSave();});return;}
  if(!it||ro){box.innerHTML='';return;}
  const num=(k,l,min,max,st)=>`<div><label class="l">${l}</label><input type="number" data-p="${k}" value="${it[k]==null?0:it[k]}" min="${min}" max="${max}" step="${st||1}"></div>`;
  const col=(k,l)=>`<div><label class="l">${l}</label><input type="color" data-p="${k}" value="${it[k]||'#ffffff'}"></div>`;
  let h=num('x','Left %',-50,150,0.5)+num('y','Top %',-50,150,0.5)+num('w','Width %',1,200,0.5)+num('h','Height %',1,200,0.5)+num('rot','Turn (degrees)',-180,180)+`<div><label class="l">See-through: ${100-(it.op==null?100:it.op)}%</label><input type="range" data-p="op" min="0" max="100" step="2" value="${it.op==null?100:it.op}" title="Left is see-through, right is solid"></div>`
   +`<div class="w2"><label class="l">Position</label><select data-p="z" class="sel"><option value="back" ${it.z!=='front'?'selected':''}>Behind the words</option><option value="front" ${it.z==='front'?'selected':''}>In front of the words</option></select></div>`;
  if(it.k==='shape')h+=`<div><label class="l">Shape</label><select data-p="g" class="sel">${[['rect','Rectangle'],['round','Rounded'],['ellipse','Circle / oval']].map(o=>`<option value="${o[0]}" ${it.g===o[0]?'selected':''}>${o[1]}</option>`).join('')}</select></div>`+col('fill','Colour')+`<div><label class="l">Second colour (fade)</label><div class="row" style="gap:4px"><input type="color" data-p="fill2" value="${it.fill2||'#000000'}" style="flex:1"><button class="btn sm" data-x="nofill2" title="Plain colour, no fade">&times;</button></div></div>`
    +(it.fill2?num('angle','Fade direction',0,360,15):'')+num('bw','Border thickness',0,10,0.1)+col('bc','Border colour')+(it.g==='round'?`<div><label class="l">Roundness</label><input type="range" data-p="rad" min="0" max="50" step="1" value="${it.rad}"></div>`:'');
  else if(it.k==='text')h+=`<div class="wide"><label class="l">Text</label><textarea data-p="t" rows="2">${esc(it.t)}</textarea></div>`+num('size','Size (% of height)',1,80,0.5)+col('color','Colour')+`<div><label class="l">Font</label><select data-p="font" class="sel">${FONTS.map(f=>`<option ${f===it.font?'selected':''}>${esc(f)}</option>`).join('')}</select></div>`
    +`<div><label class="l">Align</label><select data-p="al" class="sel">${[['left','Left'],['center','Centre'],['right','Right']].map(o=>`<option value="${o[0]}" ${it.al===o[0]?'selected':''}>${o[1]}</option>`).join('')}</select></div><div class="w2"><label class="kbd"><input type="checkbox" data-p="bold" ${it.bold?'checked':''}> Bold</label> &nbsp; <label class="kbd"><input type="checkbox" data-p="italic" ${it.italic?'checked':''}> Italic</label> &nbsp; <label class="kbd"><input type="checkbox" data-p="shadow" ${it.shadow?'checked':''}> Shadow</label></div>`;
  else{const kind=it.k==='vid'?'video':'image';h+=`<div class="w2"><label class="l">${it.k==='vid'?'Video':'Picture'}</label><select data-p="m" class="sel"><option value="">(choose one)</option>${medList().filter(m=>m.kind===kind).map(m=>`<option value="${m.id}" ${m.id===it.m?'selected':''}>${esc(m.name)}</option>`).join('')}</select></div>`
    +`<div><label class="l">Fit</label><select data-p="fit" class="sel">${[['cover','Fill (crop)'],['contain','Fit inside'],['fill','Stretch']].map(o=>`<option value="${o[0]}" ${it.fit===o[0]?'selected':''}>${o[1]}</option>`).join('')}</select></div>`
    +`<div class="wide"><label class="l">Add from this computer</label><input type="file" accept="${kind}/*" data-up="1"></div>`+(it.k==='vid'?'<div class="wide kbd">The video plays silently and repeats. If it will not play, convert it in the Media tab first.</div>':'');}
  box.innerHTML=h;
  $$('#thProps [data-p]').forEach(el=>{const k=el.dataset.p;el.oninput=el.onchange=()=>{const v=el.type==='checkbox'?el.checked:(el.type==='number'||el.type==='range'?+el.value:el.value);it[k]=v;
    if(['g','fill2','m','t','k'].includes(k)||(k==='z'))thProps();thPreview();thCanvas();thItemsRefreshLabel();thSave();};});
  const nf=$('#thProps [data-x="nofill2"]');if(nf)nf.onclick=()=>{it.fill2='';thProps();thPreview();thSave();};
  const up=$('#thProps [data-up]');if(up)up.onchange=async e=>{const r=await medUpload([...e.target.files]);if(r.length){it.m=r[0].id;await new Promise(x=>setTimeout(x,400));thProps();thPreview();thDesign();thSave();}};}
function thItemsRefreshLabel(){const i=thSelItem();if(!i)return;const row=$('#thItems .thitem[data-id="'+i.id+'"]');if(row){row.querySelector('.grow').textContent=thName(i);row.querySelector('small').textContent=i.z==='front'?'in front':'behind';}}
$$('#thTools [data-add]').forEach(b=>b.onclick=()=>{if(TED.builtin)return;const k=b.dataset.add,lw=THM==='lw',it={id:Math.random().toString(36).slice(2,10),k,x:lw?40:30,y:lw?15:30,w:lw?20:40,h:lw?70:25,rot:0,op:100,z:'back'};
  if(k==='shape')Object.assign(it,{g:'rect',fill:'#6d5dfc',fill2:'',angle:90,bw:0,bc:'#ffffff',rad:12});
  else if(k==='text')Object.assign(it,{t:'Your text',size:lw?40:8,color:'#ffffff',font:ST.settings.font||'Segoe UI',bold:true,italic:false,al:'center',shadow:false,h:lw?60:15});
  else Object.assign(it,{m:'',fit:'cover'});
  thItems().push(it);TSELI=it.id;thSave();thPreview();thDesign();});
$('#thAreaBtn').onclick=()=>{if(TED.builtin)return;TSELI='box';if(!TED.box)TED.box={x:6,y:8,w:88,h:84};thSave();thPreview();thDesign();};
$$('#thMode button').forEach(b=>b.onclick=()=>{THM=b.dataset.m;TSELI=null;thPreview();thDesign();});
document.addEventListener('keydown',e=>{if(e.key!=='Delete'||!$('#setd').open||$('#set-thm').classList.contains('hide')||TED.builtin||!TSELI||TSELI==='box')return;if(/INPUT|TEXTAREA|SELECT/.test((document.activeElement||{}).tagName))return;
  const L=thItems(),n=L.findIndex(i=>i.id===TSELI);if(n>=0){L.splice(n,1);TSELI=null;thSave();thPreview();thDesign();}});
function thSave(){if(TED.builtin)return;clearTimeout(TSAVE);$('#thMsg').textContent='';TSAVE=setTimeout(async()=>{const r=await api('/api/theme/save',{theme:TED});if(r.ok){if(!TED.id||TSEL!==r.id){TED.id=r.id;TSEL=r.id;}$('#thMsg').textContent='Saved.';thList(true);}else $('#thMsg').textContent=r.error;},350);}

$('#thNew').onclick=async()=>{const base=Object.assign({},TED||THEME_DEF);delete base.builtin;base.id='';base.name='My theme';const r=await api('/api/theme/save',{theme:base});if(r.ok){await new Promise(x=>setTimeout(x,400));thPick(r.id);}else alert(r.error);};
$('#thExp').onclick=()=>{if(!TED)return;const t=JSON.parse(JSON.stringify(TED));['id','builtin'].forEach(k=>delete t[k]);const blob=new Blob([JSON.stringify({app:'Sunday Control theme',version:1,theme:t},null,1)],{type:'application/json'}),a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=(String(TED.name||'theme').replace(/[^\w\- ]+/g,'').trim()||'theme')+'.sctheme.json';document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove();},500);$('#thMsg').textContent='Saved. Pictures and videos are not inside the file.';};
$('#thImp').onclick=()=>$('#thImpF').click();
$('#thImpF').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f)return;let d;try{d=JSON.parse(await f.text());}catch(x){$('#thMsg').textContent='That file is not a theme.';return;}
  const t=d&&d.app==='Sunday Control theme'&&d.theme;if(!t||typeof t!=='object'){$('#thMsg').textContent='That file is not a Sunday Control theme.';return;}
  t.id='';delete t.builtin;t.name=String(t.name||'Imported theme').slice(0,30);const r=await api('/api/theme/save',{theme:t});if(r.ok){await new Promise(x=>setTimeout(x,400));thPick(r.id);$('#thMsg').textContent='Imported "'+t.name+'".';}else $('#thMsg').textContent=r.error||'Could not import.';};
$('#thCopy').onclick=async()=>{const base=Object.assign({},TED);delete base.builtin;base.id='';base.name=TED.name+' (mine)';const r=await api('/api/theme/save',{theme:base});if(r.ok){await new Promise(x=>setTimeout(x,400));thPick(r.id);}else alert(r.error);};
$('#thUse').onclick=async()=>{if(TED.builtin||TED.id){await api('/api/settings',{theme:TSEL});const st=$('#s-theme');if(st.querySelector('option[value="'+TSEL+'"]'))st.value=TSEL;delete st.dataset.t;$('#thMsg').textContent='This theme is now on the Output screen.';}};
$('#thDel').onclick=async()=>{if(TED.builtin||!confirm('Delete the theme "'+TED.name+'"?'))return;await api('/api/theme/delete',{id:TSEL});await new Promise(x=>setTimeout(x,400));thPick(ST.settings.theme);};
/* board */
let BD=[],BDEDIT=false;
function wirePins(sel){$$(sel+' .pin').forEach(b=>b.onclick=async e=>{e.stopPropagation();const p=JSON.parse(b.dataset.pin);const r=await api('/api/board',{op:'get'});
  const tiles=(r.tiles||[]).concat([p]);const x=await api('/api/board',{op:'save',tiles});if(x.ok){b.textContent='★';b.disabled=true;}else alert(x.error);});}
const bdKind=a=>({app_media:'media',pp_media:'media',pp_present:'media',pp_macro:'macro',pp_look:'look',pp_timer:'timer',pp_clear:'clear',clear_scripture:'clear',pp_stage_clear:'clear',pp_announce:'ann'})[a.type]||'other';
async function loadBoard(){const r=await api('/api/board',{op:'get'});BD=r.tiles||[];bdRender();}
function bdRender(){
  $('#bdGrid').innerHTML=BD.length?BD.map((t,i)=>`<button class="bdt k-${bdKind(t.action)}" data-i="${i}"><span>${esc(t.label)}</span>${BDEDIT?`<span class="ed"><span data-m="l">◀</span><span data-m="r">▶</span><span data-m="n">Rename</span><span data-m="x">✕</span></span>`:`<small>${esc(describeA(t.action))}</small>`}</button>`).join(''):'<div class="empty" style="padding:14px;grid-column:1/-1">No buttons yet. Press <b>Add the basics</b>, or pin items with the ☆ star in the other tabs.</div>';
  $$('#bdGrid .bdt').forEach(b=>b.onclick=async e=>{const i=+b.dataset.i,m=e.target.dataset&&e.target.dataset.m;
    if(BDEDIT){if(!m)return;const T=BD.slice();
      if(m==='x')T.splice(i,1);else if(m==='l'&&i>0)[T[i-1],T[i]]=[T[i],T[i-1]];else if(m==='r'&&i<T.length-1)[T[i+1],T[i]]=[T[i],T[i+1]];
      else if(m==='n'){const n=prompt('Name for this button',T[i].label);if(n)T[i]={...T[i],label:n};}
      const x=await api('/api/board',{op:'save',tiles:T});BD=x.tiles||BD;bdRender();return;}
    const r=await api('/api/board',{op:'fire',i});b.classList.add(r.ok?'ok':'bad');setTimeout(()=>b.classList.remove('ok','bad'),900);
    $('#bdMsg').innerHTML=r.ok?'<span style="color:var(--ok)">✓ '+esc(BD[i].label)+'</span>':'<span class="msg">'+esc(r.error)+'</span>';});
}
const describeA=a=>({app_media:'show on our screen',pp_announce:'announcements '+(a.op==='prev'?'back':'next'),pp_clear:'clear '+(a.layer||'all'),clear_scripture:'clear scripture screen',pp_media:'play media',pp_present:'open in ProPresenter',pp_macro:'run macro',pp_look:'switch look',pp_timer:(a.op||'start')+' timer',pp_stage_msg:'stage message',pp_stage_clear:'hide stage message'})[a.type]||a.type;
$('#bdEdit').onclick=()=>{BDEDIT=!BDEDIT;$('#bdEdit').textContent=BDEDIT?'Done editing':'Edit buttons';bdRender();};
$('#bdBasics').onclick=async()=>{const r=await api('/api/board',{op:'basics'});BD=r.tiles||BD;bdRender();};
$('#bdStage').onclick=async()=>{const t=prompt('Stage message to show (for example: Please wrap up)');if(!t)return;
  const r=await api('/api/board',{op:'get'});const x=await api('/api/board',{op:'save',tiles:(r.tiles||[]).concat([{label:t.slice(0,40),action:{type:'pp_stage_msg',text:t}}])});BD=x.tiles||BD;bdRender();};
/* media */
async function loadMediaLists(){
  $('#mpList').innerHTML=none('Loading\u2026');const r=await pp('media_playlists');if(!r.ok){$('#mpList').innerHTML=none(r.error);return;}
  const items=walk(r.data);$('#mpList').innerHTML=items.length?items.map(x=>row(x.name,'',`data-u="${esc(x.uuid)}"`)).join(''):none('No media playlists.');
  $$('#mpList .pi').forEach(el=>el.onclick=async()=>{const pl=el.dataset.u;const d=await pp('media_playlist',{id:pl});if(!d.ok){$('#mpItems').innerHTML=none(d.error);return;}
    const its=walk((d.data&&(d.data.items||(d.data.playlist&&d.data.playlist.items)))||d.data).filter(x=>x.uuid!==pl);
    $('#mpItems').innerHTML=its.length?its.map((x,i)=>row(x.name,x.type,`data-u="${esc(x.uuid)}"`,{label:x.name,action:{type:'pp_media',playlist:pl,item:x.uuid,name:x.name}})).join(''):none('Empty.');
    wirePins('#mpItems');$$('#mpItems .pi').forEach(e=>e.onclick=()=>pp('media',{playlist:pl,item:e.dataset.u}).then(ppErr));});
}
/* check everything */
let CK={safe:[],live:[]};
const SYM={ok:'\u2713',fail:'\u2717',warn:'!',info:'\u2013'};
function ckRender(){
  let h='',g='';
  CK.safe.forEach(r=>{if(r.group!==g){g=r.group;h+=`<div class="ckg">${esc(g)}</div>`;}
    h+=`<div class="ck ${r.status}"><span class="s">${SYM[r.status]}</span><span><b>${esc(r.name)}</b><small>${esc(r.detail)}</small>${r.hint?`<small class="h">${esc(r.hint)}</small>`:''}</span></div>`;});
  $('#ckRes').innerHTML=h;
  const n=s=>CK.safe.filter(r=>r.status===s).length;
  $('#ckInfo').textContent=CK.safe.length?`${n('ok')} ok \u00b7 ${n('warn')} to look at \u00b7 ${n('fail')} failed`:'';
  $('#ckLive').innerHTML=CK.live.map(r=>`<div class="ck ${r.status}"><span class="s">${SYM[r.status]}</span><span><b>${esc(r.name)}</b><small>${esc(r.detail)}</small>${r.hint?`<small class="h">${esc(r.hint)}</small>`:''}</span></div>`).join('');
}
$('#ckRun').onclick=async()=>{$('#ckInfo').textContent='Checking\u2026';$('#ckRun').disabled=true;const r=await pp('selftest');$('#ckRun').disabled=false;
  if(!r.ok){$('#ckInfo').textContent=r.error;return;}CK.safe=r.results;ckRender();};
const LIVE_TESTS={
  scripture:{name:'Scripture on ProPresenter',run:()=>pp('test_send'),undo:()=>pp('test_clear'),where:'the ProPresenter output screen',miss:'Check that the Messages layer is on in the current Look, and that the message has a message theme.'},
  stage:{name:'Stage message',run:()=>pp('stage_msg',{text:'Sunday Control test'}),undo:()=>pp('stage_hide'),where:'a stage screen',miss:'Check the stage screen is showing a layout that includes the Stage Message element.'},
  slide:{name:'Slide forward and back',run:()=>pp('next'),undo:()=>pp('prev'),where:'the ProPresenter output (the slide should move forward)',miss:'Make sure a presentation is on screen and ProPresenter is allowing network control.'}};
$$('[data-live]').forEach(b=>b.onclick=async()=>{
  const t=LIVE_TESTS[b.dataset.live];if(!confirm('This will briefly change what is on your ProPresenter screens ('+t.name+'). Continue?'))return;
  const r=await t.run();
  if(!r.ok){CK.live=CK.live.filter(x=>x.name!==t.name);CK.live.push({name:t.name,status:'fail',detail:r.error,hint:''});ckRender();return;}
  $('#ckLive').insertAdjacentHTML('afterbegin',`<div class="ck info" id="ckAsk"><span class="s">?</span><span><b>${esc(t.name)}</b><small>Look at ${esc(t.where)}. Do you see the test?</small>
    <span class="row" style="margin-top:6px"><button class="btn sm pri" data-a="y">Yes, I see it</button><button class="btn sm" data-a="n">No</button></span></span></div>`);
  $$('#ckAsk [data-a]').forEach(btn=>btn.onclick=async()=>{const yes=btn.dataset.a==='y';await t.undo();
    CK.live=CK.live.filter(x=>x.name!==t.name);CK.live.push({name:t.name,status:yes?'ok':'fail',detail:yes?'You saw it on screen.':'You did not see it.',hint:yes?'':t.miss});ckRender();});
});
$('#ckCopy').onclick=()=>{const L=r=>`${SYM[r.status]} ${r.name}${r.group?' ['+r.group+']':''}: ${r.detail}${r.hint?' -> '+r.hint:''}`;
  const t=['Sunday Control check',...CK.safe.map(L),'Live checks:',...CK.live.map(L)].join('\n');
  const fallback=()=>{const ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();let ok=false;try{ok=document.execCommand('copy');}catch(e){}ta.remove();$('#ckInfo').textContent=ok?'Copied.':'Could not copy automatically \u2014 use the Activity log tab instead.';};
  if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(t).then(()=>{$('#ckInfo').textContent='Copied.';},fallback);else fallback();};
/* stage and stream */
const STAGE_PRESETS=['5 minutes left','2 minutes left','1 minute left','Please wrap up','Time is up','Welcome','Amen'];
$('#stPresets').innerHTML=STAGE_PRESETS.map(p=>`<span class="chip2" data-m="${esc(p)}">${esc(p)}</span>`).join('');
$$('#stPresets .chip2').forEach(c=>c.onclick=()=>pp('stage_msg',{text:c.dataset.m}).then(ppErr));
$('#stSend').onclick=()=>pp('stage_msg',{text:$('#stText').value}).then(ppErr);$('#stHide').onclick=()=>pp('stage_hide').then(ppErr);
$('#stText').onkeydown=e=>{if(e.key==='Enter')$('#stSend').click();};
async function loadStage(){
  const [sc,ly]=await Promise.all([pp('stage_screens'),pp('stage_layouts')]);
  if(!sc.ok){$('#stScreens').innerHTML=none(sc.error);}
  else{const screens=walk(sc.data),layouts=ly.ok?walk(ly.data):[];
    const cur=await Promise.all(screens.map(x=>pp('stage_layout_get',{id:x.uuid})));
    $('#stScreens').innerHTML=screens.length?screens.map((x,i)=>{const c=cur[i].ok&&cur[i].data?(cur[i].data.name||(cur[i].data.id&&cur[i].data.id.name)||''):'';
      return `<div class="pi" style="cursor:default"><span style="flex:0 0 260px"><b style="min-width:0;color:var(--ink)">${esc(x.name)}</b><br><small>${c?'showing '+esc(c):''}</small></span><select data-s="${esc(x.uuid)}" style="flex:1;padding:7px;border-radius:8px;background:var(--panel);color:var(--ink);border:1px solid var(--line)"><option value="">Change layout\u2026</option>${layouts.map(l=>`<option value="${esc(l.uuid)}">${esc(l.name)}</option>`).join('')}</select></div>`;}).join(''):none('No stage screens are set up in ProPresenter.');
    $$('#stScreens select').forEach(sel=>sel.onchange=async()=>{if(!sel.value)return;const r=await pp('stage_layout_set',{id:sel.dataset.s,layout:sel.value});if(ppErr(r))loadStage();});}
  const cs=await pp('capture_status');
  if(cs.ok){const txt=JSON.stringify(cs.data||{}),on=/"(?:status|state)"\s*:\s*"(?:active|recording|streaming|started|running|live)"/i.test(txt);$('#capStatus').innerHTML=(on?'<b style="color:var(--live)">ON AIR</b>':'Not on air')+' \u2014 '+esc(txt.slice(0,120));}else $('#capStatus').textContent=cs.error;
  const au=await pp('audience_get');$('#audState').textContent=au.ok?('Audience screens are '+(au.data===true||au.data==='true'?'ON':'OFF')):au.error;
}
$('#capStart').onclick=async()=>{if(confirm('Start the live stream / recording now?'))ppErr(await pp('capture',{op:'start'}));setTimeout(loadStage,700);};
$('#capStop').onclick=async()=>{if(confirm('Stop the live stream / recording now?'))ppErr(await pp('capture',{op:'stop'}));setTimeout(loadStage,700);};
$('#audOn').onclick=async()=>{ppErr(await pp('audience_set',{on:true}));loadStage();};
$('#audOff').onclick=async()=>{if(confirm('Turn the audience screens OFF? The main screens will go blank.'))ppErr(await pp('audience_set',{on:false}));loadStage();};
/* connect + log */
$('#ppFind').onclick=async()=>{const r=await pp('messages');const sel=$('#ppMsgSel');
  if(!r.ok){$('#ppSetupMsg').innerHTML='<span class="msg">'+esc(r.error)+'</span>';return;}
  const list=walk(r.data);sel.innerHTML='<option value="">\u2014 your ProPresenter messages \u2014</option>'+list.map(m=>{const t=(m.raw.tokens||[]).map(x=>x.name).filter(Boolean);return `<option value="${esc(m.name)}">${esc(m.name)}${t.length?'  ('+esc(t.join(', '))+')':''}</option>`;}).join('');
  $('#ppSetupMsg').textContent=list.length?(list.length+' message'+(list.length>1?'s':'')+' found.'):'ProPresenter has no messages yet.';};
$('#ppMsgSel').onchange=e=>{if(e.target.value)$('#ppMsg').value=e.target.value;};
$('#ppTestSend').onclick=async()=>{$('#ppTestMsg2').textContent='Sending\u2026';
  await pp('config',{msg:$('#ppMsg').value.trim()||'Scripture'});
  const r=await pp('test_send');$('#ppTestMsg2').innerHTML=r.ok?('<span style="color:var(--ok)">\u2713 Sent to message <b>'+esc($('#ppMsg').value||'Scripture')+'</b> (tokens: '+esc((r.tokens||[]).join(', '))+'). <b>Look at the ProPresenter output now.</b></span>'):'<span class="msg">'+esc(r.error)+'</span>';};
$('#ppTestClear').onclick=async()=>{const r=await pp('test_clear');$('#ppTestMsg2').textContent=r.ok?'Cleared.':r.error;};
$('#ppSave').onclick=async()=>{$('#ppTest').textContent='Testing\u2026';
  await pp('config',{host:$('#ppHost').value.trim(),port:+$('#ppPort').value||50000,enabled:$('#ppOn').checked,msg:$('#ppMsg').value.trim()||'Scripture'});
  const r=await pp('test');$('#ppTest').innerHTML=r.ok?'<span style="color:var(--ok)">\u2713 Connected: '+esc((r.data&&(r.data.host_description||r.data.name))||'ProPresenter')+'</span>':'<span class="msg">'+esc(r.error)+'</span>';};
$('#ppSetup').onclick=async()=>{const r=await pp('setup');$('#ppSetupMsg').innerHTML=r.ok?'<span style="color:var(--ok)">\u2713 Message created. Open ProPresenter\u2019s message editor to style it.</span>':'<span class="msg">'+esc(r.error)+'</span> You can also make it yourself in ProPresenter: Messages &rarr; New, with the text <b>{Verse}</b> and <b>{Reference}</b> (two text tokens named exactly that).';};
async function loadLog(){const r=await pp('log');$('#logT').innerHTML=(r.log||[]).map(l=>`<tr><td>${l.t}</td><td>${l.m}</td><td>${esc(l.p)}</td><td>${l.s}</td><td>${esc(l.n)}</td></tr>`).join('')||'<tr><td>Nothing yet.</td></tr>';}
$('#logReload').onclick=loadLog;$('#logCopy').onclick=()=>{const t=[...$$('#logT tr')].map(r=>[...r.children].map(c=>c.textContent).join('  ')).join('\n');navigator.clipboard&&navigator.clipboard.writeText(t);};
function drawPP(S){
  const p=S.pp,c=$('#chipPP');
  c.className='chip '+(p.enabled&&p.connected?'ok':'warn');
  c.querySelector('span').textContent=!p.enabled?'ProPresenter: not set up':(p.connected?('ProPresenter: '+(p.version||'connected')):'ProPresenter: not reachable');
  c.title=p.error||'ProPresenter connection';
  $('#ppState').textContent=!p.enabled?'not connected':(p.connected?'connected':'not reachable');
  $('#ppCur').textContent=p.current||'\u2014';$('#ppNext').textContent=p.next||'\u2014';$('#ppPres').textContent=p.pres?('Presentation: '+p.pres):'';
  const re=$('#ppRouteErr');const bad=p.route!=='own'&&(p.error||!p.enabled);
  re.classList.toggle('hide',!bad);re.textContent=bad?('\u26a0 ProPresenter: '+(p.error||'not connected \u2014 open ProPresenter tools, then Connect.')):'';
  $('#chipAir').classList.toggle('hide',!(p.enabled&&p.connected&&p.onair));
  $('#rOwn').classList.toggle('on',p.route==='own');$('#rPP').classList.toggle('on',p.route==='pp');$('#rBoth').classList.toggle('on',p.route==='both');
}
/* ---------- plan a service ---------- */
let PL={items:[],groups:[],suggest:{}};
$('#planbtn').onclick=()=>{$('#planDone').textContent='';$('#pland').showModal();planRefresh();};$('#planClose').onclick=()=>$('#pland').close();
$('#planFile').onchange=async e=>{const fs=[...e.target.files];$('#planNotes').textContent='Reading '+fs.length+' file'+(fs.length>1?'s':'')+'…';
  for(const f of fs){const r=await fetch('/api/plan/upload?name='+encodeURIComponent(f.name)+'&t='+T,{method:'POST',headers:{'X-Token':T},body:f}).then(r=>r.json()).catch(()=>({ok:false,error:'Could not read that file.'}));
    if(!r.ok){$('#planNotes').innerHTML='<span class="msg">'+esc(f.name+': '+(r.error||'could not be read'))+'</span>';}}
  e.target.value='';planRefresh();};
$('#planClear').onclick=async()=>{await api('/api/plan/clear',{});planRefresh();};
$('#planDay').onchange=()=>planRefresh($('#planDay').value);$('#planIntro').onchange=()=>planRefresh($('#planDay').value);
async function planRefresh(day){
  const r=await api('/api/plan/preview',{day:day||null,intro:$('#planIntro').checked});
  if(!r.ok){$('#planFiles').textContent='';$('#planNotes').textContent=r.error||'';$('#planBody').innerHTML='';$('#planDayRow').classList.add('hide');$('#planApply').classList.add('hide');PL={items:[],groups:[],suggest:{}};return;}
  PL=r;$('#planFiles').innerHTML='Files: '+r.files.map(n=>`<span class="chip2">${esc(n)} <a href="#" data-rm="${esc(n)}" style="text-decoration:none;color:var(--mut)">✕</a></span>`).join(' ');
  $$('#planFiles [data-rm]').forEach(a=>a.onclick=async e=>{e.preventDefault();await api('/api/plan/clear',{name:a.dataset.rm});planRefresh($('#planDay').value);});
  $('#planDayRow').classList.toggle('hide',!r.days.length);
  $('#planDay').innerHTML=r.days.map(d=>`<option value="${d.key}" ${d.key===r.day?'selected':''}>${esc(d.label)}</option>`).join('');
  $('#planNotes').innerHTML=r.notes.map(esc).join('<br>');
  let h='';
  if(r.items.length){h+=`<h2 style="font-size:13px;color:var(--mut);margin:10px 0 4px">SERVICE ORDER — ${r.items.length} items</h2>`+r.items.map((it,i)=>{
     const sg=(r.suggest[String(i)]||[]).map((x,k)=>`<label class="kbd" style="display:block;margin-left:62px"><input type="checkbox" data-sg="${i}:${k}" ${x.default?'checked':''}> ⚡ ${esc(x.label)} when this item starts</label>`).join('');
     return `<div class="pi" style="cursor:default"><b style="min-width:48px;color:var(--ink)">${esc(it.start||'')}</b><span class="grow">${esc(it.title)} <small>${it.min} min${it.who?' · '+esc(it.who):''}</small></span></div>${sg}`;}).join('');}
  if(r.groups.length){h+='<h2 style="font-size:13px;color:var(--mut);margin:14px 0 4px">Scriptures</h2>'+r.groups.map((g,gi)=>`<div style="margin:6px 0"><label><input type="checkbox" data-gall="${gi}" checked> <b>${esc(g.file.replace(/\.docx$/i,''))}</b> <small style="color:var(--mut)">${esc(g.part)} · ${g.refs.length}</small></label>`+
     g.refs.map((x,ri)=>`<label class="rf ${x.found?'':'dim'}" style="margin-left:18px"><input type="checkbox" data-g="${gi}:${ri}" ${x.found?'checked':'disabled'}><b>${esc(x.label)}</b><small>${x.found?(x.count?x.count+' verse'+(x.count>1?'s':''):''):'not in the loaded Bible'}</small></label>`).join('')+'</div>').join('');}
  $('#planBody').innerHTML=h||'<div class="empty" style="padding:10px">Nothing to set up yet — add a file above.</div>';
  $$('#planBody [data-gall]').forEach(c=>c.onchange=()=>$$(`#planBody [data-g^="${c.dataset.gall}:"]:not(:disabled)`).forEach(x=>x.checked=c.checked));
  $('#planApply').classList.toggle('hide',!(r.items.length||r.groups.length));
}
$('#planGo').onclick=async()=>{
  const items=PL.items.map((it,i)=>{const acts=[];(PL.suggest[String(i)]||[]).forEach((x,k)=>{const c=$(`#planBody [data-sg="${i}:${k}"]`);if(c&&c.checked)acts.push(x.action);});
    return {title:it.title,min:it.min,start:it.start,actions:acts};});
  const refs=$$('#planBody [data-g]:checked').map(c=>{const [gi,ri]=c.dataset.g.split(':').map(Number);return PL.groups[gi].refs[ri].q;});
  const r=await api('/api/plan/apply',{items,refs,replace_queue:$('#planRQ').checked,replace_runsheet:$('#planRR').checked});
  $('#planDone').innerHTML=r.ok?('<span style="color:var(--ok)">✓ Done: '+(r.items?r.items+' items in the service order':'service order left as it was')+', '+r.queued+' scripture'+(r.queued===1?'':'s')+' in the queue.</span>'+(r.skipped.length?' Skipped: '+esc(r.skipped.join(', ')):'')):'<span class="msg">'+esc(r.error)+'</span>';};
/* ---------- import scriptures ---------- */
let IMP={refs:[],secs:[]};
function impTab(t){$$('#impTabs button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));$('#imp-paste').classList.toggle('hide',t!=='paste');$('#imp-file').classList.toggle('hide',t!=='file');}
$('#qimport').onclick=()=>{IMP={refs:[],secs:[]};$('#impRes').innerHTML='';$('#impInfo').textContent='';impTab('paste');$('#impd').showModal();};
$('#impClose').onclick=()=>$('#impd').close();$$('#impTabs button').forEach(b=>b.onclick=()=>{impTab(b.dataset.t);$('#impRes').innerHTML='';$('#impInfo').textContent='';});
function showRefs(refs){
  const seen=new Set(),list=refs.filter(r=>!seen.has(r.q)&&seen.add(r.q));IMP.refs=list;
  const loaded=ST&&ST.bible.loaded;
  $('#impInfo').textContent=list.length?(list.length+' scripture'+(list.length>1?'s':'')+' found. Untick any you do not want.'+(loaded?'':' (Load a Bible to check them.)')):'No scriptures were found.';
  $('#impRes').innerHTML=list.map((r,i)=>`<label class="rf ${r.found?'':'dim'}"><input type="checkbox" data-i="${i}" ${r.found?'checked':'disabled'}><b>${esc(r.label)}</b><small>${r.found?(r.count?r.count+' verse'+(r.count>1?'s':''):''):'not in the loaded Bible'}</small></label>`).join('');}
$('#impFind').onclick=async()=>{const r=await api('/api/extract',{text:$('#impText').value});if(!r.ok){$('#impInfo').textContent=r.error;return;}showRefs(r.refs);};
$('#impFile').onchange=async e=>{const f=e.target.files[0];if(!f)return;$('#impInfo').textContent='Reading '+f.name+'\u2026';
  const r=await fetch('/api/extract/upload?name='+encodeURIComponent(f.name)+'&t='+T,{method:'POST',headers:{'X-Token':T},body:f}).then(r=>r.json()).catch(()=>({ok:false,error:'Could not read that file.'}));
  if(!r.ok){$('#impInfo').textContent=r.error;return;}IMP.secs=r.sections;
  $('#impDay').innerHTML=(r.sections.length>1?'<option value="*">The whole document</option>':'')+r.sections.map((s,i)=>`<option value="${i}">${esc(s.title)} (${s.refs.length})</option>`).join('');
  if(r.sections.length>1)$('#impDay').value=r.sections.length>2?'1':'*';showSection();};
function showSection(){
  const v=$('#impDay').value;let refs=[];
  if(v==='*')IMP.secs.forEach(s=>refs.push(...s.refs));
  else{const i=+v;if($('#impIntro').checked&&i>0&&IMP.secs[0].title==='Introduction')refs.push(...IMP.secs[0].refs);refs.push(...IMP.secs[i].refs);}
  showRefs(refs);}
$('#impDay').onchange=showSection;$('#impIntro').onchange=showSection;
$('#impAll').onclick=()=>$$('#impRes input:not(:disabled)').forEach(c=>c.checked=true);$('#impNone').onclick=()=>$$('#impRes input').forEach(c=>c.checked=false);
$('#impAdd').onclick=async()=>{const q=$$('#impRes input:checked').map(c=>IMP.refs[+c.dataset.i].q);if(!q.length){$('#impInfo').textContent='Tick at least one scripture.';return;}
  const r=await api('/api/queue/add',{q:q.join('; ')});if(!r.ok){$('#impInfo').textContent=r.error;return;}$('#impd').close();};
function drawVerSel(S){
  const vs=S.bible.versions||[],row=$('#verRow');row.classList.toggle('hide',vs.length<2);if(vs.length<2)return;
  const act=S.bible.active,cmp=S.bible.compare||'',sig=JSON.stringify([vs.map(x=>x.id),act,cmp]);if(row.dataset.sig===sig)return;row.dataset.sig=sig;
  $('#verSel').innerHTML=vs.map(x=>`<option value="${esc(x.id)}" ${x.id===act?'selected':''}>${esc(x.abbr)}</option>`).join('');
  $('#cmpSel').innerHTML='<option value="">None</option>'+vs.filter(x=>x.id!==act).map(x=>`<option value="${esc(x.id)}" ${x.id===cmp?'selected':''}>${esc(x.abbr)}</option>`).join('');}
$('#verSel').onchange=e=>api('/api/bible/set',{active:e.target.value});
$('#cmpSel').onchange=e=>api('/api/bible/set',{compare:e.target.value||null});
/* ---------- state ---------- */

const UI_ICONS={
 scr:'<path d="M2 4h6a4 4 0 0 1 4 4v12a3 3 0 0 0-3-3H2z"/><path d="M22 4h-6a4 4 0 0 0-4 4v12a3 3 0 0 1 3-3h7z"/>',
 tim:'<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/>',
 pp:'<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
 sld:'<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
 lyr:'<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
 cam:'<rect x="2" y="6" width="13" height="12" rx="2"/><path d="M22 8l-5 3.5v1L22 16z"/>',
 sm:'<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4"/>',
 qt:'<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
 lt:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 13h18M7 17h5"/>',
 med:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="M21 15l-5-5L5 21"/>',
 openout:'<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
 openstage:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 remotebtn:'<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M12 18h.01"/>',
 planbtn:'<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
 layReset:'<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
 setbtn:'<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h0a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h0a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
 themeBtn:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4"/>',
 quit:'<path d="M18.4 6.6a9 9 0 1 1-12.8 0M12 2v10"/>'};
(function(){const svg=k=>'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">'+UI_ICONS[k]+'</svg>';
  $$('#mainTabs>button[data-v]').forEach(b=>{const k=b.dataset.v;if(UI_ICONS[k]){const t=b.textContent.replace(/^\S+\s+/,'');b.dataset.tip=t;b.setAttribute('aria-label',t);b.removeAttribute('title');b.innerHTML=svg(k)+'<span>'+t+'</span>';}});
  Object.keys(UI_ICONS).forEach(k=>{const b=document.getElementById(k);if(b&&b.tagName==='BUTTON'){const t=b.textContent.replace(/^\S+\s*/,'').trim();b.innerHTML=svg(k)+(t&&k!=='layReset'&&k!=='themeBtn'?'<span>'+t+'</span>':'');if(k==='quit')b.innerHTML=svg(k)+'<span>Quit</span>';}});
  $$('.top .acts .btn').forEach(b=>{const t=(b.getAttribute('title')||b.textContent||'').trim();b.dataset.tip=t;b.setAttribute('aria-label',t);b.removeAttribute('title');});const th=document.getElementById('themeBtn');if(th){th.dataset.tip='Switch between light and dark';th.setAttribute('aria-label','Switch between light and dark');}const lr=document.getElementById('layReset');if(lr){lr.setAttribute('aria-label','Reset panel sizes');lr.dataset.tip='Reset panel sizes';}const rb=document.getElementById('railBrand'),lg=document.querySelector('.brand .logo');if(rb&&lg)rb.innerHTML=lg.innerHTML;
})();
(function(){const d=document.getElementById('outOpts');if(!d)return;try{if(localStorage.getItem('sc-opts')==='1')d.open=true;}catch(e){}d.addEventListener('toggle',()=>{try{localStorage.setItem('sc-opts',d.open?'1':'0')}catch(e){}});
  const nm={rOwn:'Our screen',rPP:'ProPresenter',rBoth:'Both'},ly=v=>v==='lower'?'Lower third':'Full screen';
  function sum(){const r=['rOwn','rPP','rBoth'].find(i=>document.getElementById(i)&&document.getElementById(i).classList.contains('on'));
   const on=id=>{const b=document.querySelector('#'+id+' button.on');return b?b.dataset.v:'full'};
   const el=document.getElementById('optSum');if(el)el.textContent=(r&&r!=='rOwn'?nm[r]+' \u00b7 ':'')+'Scripture '+(on('layScr')==='lower'?'lower':'full')+' \u00b7 Lyrics '+(on('laySly')==='lower'?'lower':'full');}
  new MutationObserver(sum).observe(d,{subtree:true,attributes:true,attributeFilter:['class']});setInterval(sum,1500);sum();})();
const LTD={items:[],style:'bar',accent:'#6d5dfc',pos:'left',size:100,hold:8};let LTEDIT='',LTRK='';
function ltCfg(){return Object.assign({},LTD,(ST&&ST.settings&&ST.settings.lt)||{});}
function ltForm(){return {style:$('#ltStyle').value,accent:$('#ltAcc').value,pos:$('#ltPos').value,vpos:$('#ltV').value,edge:+$('#ltEdge').value,size:+$('#ltSize').value,fx:$('#ltFx').value,fxt:+$('#ltFxt').value};}
function ltPrev(){const b=$('#ltPrevBox');if(!b||!b.clientHeight)return;ltBuild($('#ltPrev'),$('#ltL1').value||'Pastor John Smith',$('#ltL2').value||'Senior Pastor',ltForm(),b.clientHeight/100);$('#ltPrev').classList.add('on');}
function lwSync(){
  const s=(ST&&ST.settings)||{},ae=document.activeElement&&document.activeElement.id;if(!$('#lwH'))return;
  $$('#lwPos button').forEach(b=>b.classList.toggle('on',b.dataset.v===(s.lw_pos||'bottom')));
  [['lwRfPos','lw_ref_pos','below'],['lwRfAl','lw_ref_align','right']].forEach(([id,k,d])=>$$('#'+id+' button').forEach(b=>b.classList.toggle('on',b.dataset.v===(s[k]||d))));
  [['lwRfSz','lw_ref_size',60]].forEach(([id,k,d])=>{if(ae!==id)$('#'+id).value=s[k]==null?d:s[k];$('#'+id+'V').textContent=s[k]==null?d:s[k];});
  if(ae!=='lwE')$('#lwE').value=s.lw_edge==null?4:s.lw_edge;$('#lwEV').textContent=s.lw_edge==null?4:s.lw_edge;if(ae!=='lwH')$('#lwH').value=s.lw_h||20;$('#lwHV').textContent=s.lw_h||20;if(ae!=='lwO')$('#lwO').value=s.lw_op==null?86:s.lw_op;$('#lwOV').textContent=s.lw_op==null?86:s.lw_op;
}
let TKEDIT='',TKRK='';
function tkCfg(){return Object.assign({items:[],pos:'bottom',speed:5,size:100,color:'#ffffff',bg:'#0b0e18',op:90},(ST&&ST.settings&&ST.settings.tk)||{});}
function tkRender(){
  if(!$('#tkList'))return;const c=tkCfg(),t=(ST&&ST.tk)||{};
  $('#tkStat').classList.toggle('on',!!t.on);$('#tkHide').classList.toggle('hide',!t.on);
  $('#tkStatT').innerHTML=t.on?('<b>Scrolling now:</b> '+esc(t.text.length>90?t.text.slice(0,90)+'\u2026':t.text)):'Nothing scrolling.';
  const rk=JSON.stringify([c,t.on,t.id]);if(rk===TKRK)return;TKRK=rk;
  $('#tkList').innerHTML=c.items.length?c.items.map(it=>{const on=t.on&&t.id===it.id;return '<div class="ltrow'+(on?' live':'')+'" data-id="'+it.id+'"><div class="ltx"><b style="font-weight:600">'+esc(it.text)+'</b></div><button class="btn sm '+(on?'':'live')+'" data-a="'+(on?'hide':'show')+'">'+(on?'Hide':'Show')+'</button><button class="btn sm" data-a="edit">Edit</button><button class="btn sm" data-a="del">Delete</button></div>';}).join(''):'<p class="kbd">Saved messages will appear here.</p>';
  const ae=document.activeElement&&document.activeElement.id;
  $$('#tkPos button').forEach(b=>b.classList.toggle('on',b.dataset.v===c.pos));
  if(ae!=='tkSp')$('#tkSp').value=c.speed;$('#tkSpV').textContent=c.speed;if(ae!=='tkSz')$('#tkSz').value=c.size;$('#tkSzV').textContent=c.size;
  if(ae!=='tkCol')$('#tkCol').value=c.color;if(ae!=='tkBg')$('#tkBg').value=c.bg;if(ae!=='tkOp')$('#tkOp').value=c.op;$('#tkOpV').textContent=c.op;
  $('#mainTabs>[data-v="lt"]').classList.toggle('rec',!!t.on||!!((ST&&ST.lt)||{}).on);
}
function ltRender(){lwSync();tkRender();
  if(!$('#ltList'))return;const c=ltCfg(),lt=(ST&&ST.lt)||{};
  if(ST&&ST.dkey){const o=location.origin+'/output?obs=1&t='+ST.dkey;$('#ltUrl').value=o;$('#obsU1').value=o;}
  $('#mainTabs>[data-v="lt"]').classList.toggle('rec',!!lt.on||!!((ST&&ST.tk)||{}).on);
  $('#ltStat').classList.toggle('on',!!lt.on);$('#ltHide').classList.toggle('hide',!lt.on);
  $('#ltStatT').innerHTML=lt.on?('<b>On the screen:</b> '+esc(lt.l1)+(lt.l2?' &middot; '+esc(lt.l2):'')):'Nothing on the screen.';
  const rk=JSON.stringify([c,lt.on,lt.id]);if(rk===LTRK)return;LTRK=rk;
  $('#ltList').innerHTML=c.items.length?c.items.map(it=>{const on=lt.on&&lt.id===it.id;return '<div class="ltrow'+(on?' live':'')+'" data-id="'+it.id+'"><div class="ltx"><b>'+esc(it.l1||'(no name)')+'</b><span>'+esc(it.l2)+'</span></div><button class="btn sm '+(on?'':'live')+'" data-a="'+(on?'hide':'show')+'">'+(on?'Hide':'Show')+'</button><button class="btn sm" data-a="edit">Edit</button><button class="btn sm" data-a="del" title="Delete">&times;</button></div>';}).join(''):'<div class="empty">Type a name and title above, press <b>Save to the list</b>, and it will be here for next time.</div>';
  const ae=document.activeElement&&document.activeElement.id;
  if(ae!=='ltFx')$('#ltFx').value=c.fx||'roll';if(ae!=='ltFxt')$('#ltFxt').value=c.fxt||600;$('#ltFxtV').textContent=c.fxt||600;if(ae!=='ltStyle')$('#ltStyle').value=c.style;if(ae!=='ltAcc')$('#ltAcc').value=c.accent;if(ae!=='ltPos')$('#ltPos').value=c.pos;if(ae!=='ltV')$('#ltV').value=c.vpos||'bottom';if(ae!=='ltSize'){$('#ltSize').value=c.size;}$('#ltSizeV').textContent=c.size;if(ae!=='ltEdge')$('#ltEdge').value=c.edge==null?7:c.edge;$('#ltEdgeV').textContent=c.edge==null?7:c.edge;if(ae!=='ltHold')$('#ltHold').value=c.hold;
  ltPrev();
}
let UPD_LATER=false,UPD_GONE=false;
const hrQ=t=>esc(t.length>110?t.slice(0,110)+'\u2026':t);
function hrBtns(e){return '<button class="btn sm live" data-hid="'+e.id+'" data-ha="show">Show</button><button class="btn sm" data-hid="'+e.id+'" data-ha="queue">Add to queue</button><button class="btn sm" data-hid="'+e.id+'" data-ha="ignore">Ignore</button>';}
var HRK='';
function drawHeard(S){
  const hs=S.heard||[],now=S.now||Date.now()/1000,sk=S.settings||{};
  const ask=hs.filter(e=>e.state==='ask').slice(0,3),fresh=hs.filter(e=>e.state==='opened'&&now-e.t<20).slice(0,1);
  const bar=$('#hearBar');if(bar){const k=JSON.stringify([ask.map(e=>e.id),fresh.map(e=>e.id)]);
    if(k!==bar.dataset.k){bar.dataset.k=k;bar.classList.toggle('hide',!ask.length&&!fresh.length);
      bar.innerHTML=fresh.map(e=>'<div class="hr"><span class="grow">&#127911; The preacher said <b>'+esc(e.label)+'</b>, so it is now on the Output screen.</span><button class="btn sm" data-hid="'+e.id+'" data-ha="blank">Blank the screen</button><button class="btn sm" data-hid="'+e.id+'" data-ha="ok">OK</button></div>').join('')+
        ask.map(e=>'<div class="hr"><span class="grow">&#127911; '+(e.kind==='text'?'That sounded like':'Heard')+' <b>'+esc(e.label)+'</b>'+(e.text?' <q>'+hrQ(e.text)+'</q>':'')+'</span>'+hrBtns(e)+'</div>').join('');}}
  if(!$('#hrList'))return;const ae=document.activeElement&&document.activeElement.id;
  {const fb=$('#follow');if(fb){const on=sk.autoadv==='on';fb.dataset.tip='Follow reading: '+(on?'on':'off')+'. Moves to the next verse as the minister reads it (needs Listen on)';fb.classList.toggle('live',on);}}
  if(ae!=='hrRef')$('#hrRef').value=sk.hear_ref||'auto';if(ae!=='hrTxt')$('#hrTxt').value=sk.hear_txt||'ask';
  const k2=JSON.stringify(hs.map(e=>[e.id,e.state]));if(k2===HRK)return;HRK=k2;
  const st={opened:'Opened on screen',shown:'Shown',queued:'In your queue',ignored:'Ignored',ask:'Waiting for you'};
  $('#hrList').innerHTML=hs.length?hs.map(e=>'<div class="hrow"><div class="grow"><b>'+esc(e.label)+'</b> <small style="display:inline">'+(e.kind==='text'?'read or retold':'called out')+' &middot; '+st[e.state]+'</small><small><q>'+hrQ(e.heard||'')+'</q></small></div>'+(e.state==='ask'?hrBtns(e):e.state==='ignored'||e.state==='opened'||e.state==='shown'?'<button class="btn sm" data-hid="'+e.id+'" data-ha="show">Show again</button>':'')+'</div>').join('')+'<div class="row"><button class="btn sm" id="hrClr">Clear this list</button></div>':'<p class="kbd">Nothing heard yet.</p>';
}
setInterval(()=>{if(typeof ST!=='undefined'&&ST)drawHeard(ST);},2500);
document.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('[data-hid]');
  if(b){const a=b.dataset.ha;if(a==='blank'){await api('/api/display',{mode:'blank'});b.closest('.hr').remove();return;}if(a==='ok'){b.closest('.hr').remove();return;}await api('/api/heard/act',{id:b.dataset.hid,act:a});return;}
  if(e.target.id==='hrClr'){await api('/api/heard/clear',{});}
  if(e.target.id==='hrGo'||false){const r=await api('/api/heard/try',{text:$('#hrTry').value});$('#hrMsg').textContent=r.ok?'Done. See what it did below.':r.error;}
});
function drawUpd(S){
  const u=S.update;if(!u)return;const bar=$('#updBar');
  const show=u.avail&&!u.skipped&&!UPD_LATER&&u.on!==false;
  bar.classList.toggle('hide',!show);
  const dl=u.dl||{};
  if(show&&dl.state==='downloading'){bar.innerHTML='<span class="grow">Downloading Sunday Control '+esc(u.ver)+'\u2026 '+(dl.pct||0)+'%. The app will restart by itself when it is ready.</span>';return;}
  if(show&&dl.state==='ready'){bar.innerHTML='<span class="grow">Installing Sunday Control '+esc(u.ver)+'. The app will close and open again in a moment.</span>';return;}
  if(show&&dl.state==='failed'){bar.innerHTML='<span class="grow">The update did not install: '+esc(dl.err)+'</span><button class="btn sm pri" id="updDl">Download it myself</button><button class="btn sm" id="updLater">Later</button>';return;}
  if(show&&!UPD_GONE)bar.innerHTML='<span class="grow">&#127381; <b>Sunday Control '+esc(u.ver)+'</b> is ready. You have '+esc(u.cur)+'.</span>'+(u.oneclick?'<button class="btn sm pri" id="updGo">Update now</button>':'<button class="btn sm pri" id="updDl">Download update</button>')+'<button class="btn sm" id="updNotes">What&rsquo;s new</button><button class="btn sm" id="updLater">Later</button><a class="sk" id="updSkip">Skip this version</a>';
  const t=$('#updTxt');if(t){t.textContent=u.avail?('Version '+u.ver+' is available. You have '+u.cur+'.'+(u.skipped?' (You chose to skip it.)':'')):u.err==='offline'?('You have version '+u.cur+'. Could not reach the internet to check.'):u.err?('You have version '+u.cur+'. Could not read the latest version just now.'):u.ver?('You are up to date: version '+u.cur+'.'):('You have version '+u.cur+'.');$('#updAuto').checked=u.on!==false;}
}
$('#follow').onclick=()=>api('/api/heard/set',{autoadv:(ST&&ST.settings&&ST.settings.autoadv==='on')?'off':'on'});
$('#hrRef').onchange=$('#hrTxt').onchange=()=>api('/api/heard/set',{hear_ref:$('#hrRef').value,hear_txt:$('#hrTxt').value});
$$('#layAll button').forEach(b=>b.onclick=()=>api('/api/layout',{lay_scr:b.dataset.v,lay_sly:b.dataset.v}));
(function(){
  const msg=t=>{$('#ltMsg').textContent=t;setTimeout(()=>{if($('#ltMsg').textContent===t)$('#ltMsg').textContent='';},3500);};
  const vals=()=>({l1:$('#ltL1').value.trim(),l2:$('#ltL2').value.trim()});
  const clear=()=>{LTEDIT='';$('#ltL1').value='';$('#ltL2').value='';$('#ltSave').textContent='Save to the list';$('#ltCancel').classList.add('hide');ltPrev();};
  $('#ltNow').onclick=async()=>{const r=await api('/api/lt/show',vals());if(!r.ok)msg(r.error);};
  $('#ltSave').onclick=async()=>{const r=await api('/api/lt/save',Object.assign({id:LTEDIT},vals()));if(!r.ok)return msg(r.error);clear();msg('Saved.');};
  $('#ltCancel').onclick=clear;$('#ltHide').onclick=()=>api('/api/lt/hide',{});
  ['ltL1','ltL2'].forEach(i=>{$('#'+i).oninput=ltPrev;$('#'+i).onkeydown=e=>{if(e.key==='Enter')$('#ltNow').click();};});
  $('#ltList').onclick=async e=>{const b=e.target.closest('button');if(!b)return;const row=b.closest('.ltrow'),id=row.dataset.id,it=ltCfg().items.find(x=>x.id===id);if(!it)return;
    if(b.dataset.a==='show')await api('/api/lt/show',{id});else if(b.dataset.a==='hide')await api('/api/lt/hide',{});
    else if(b.dataset.a==='edit'){LTEDIT=id;$('#ltL1').value=it.l1;$('#ltL2').value=it.l2;$('#ltSave').textContent='Update this one';$('#ltCancel').classList.remove('hide');ltPrev();$('#ltL1').focus();}
    else if(b.dataset.a==='del'&&confirm('Delete "'+it.l1+'" from the list?')){await api('/api/lt/delete',{id});if(LTEDIT===id)clear();}};
  const sv=()=>{clearTimeout(sv.t);sv.t=setTimeout(()=>api('/api/lt/style',Object.assign(ltForm(),{hold:+$('#ltHold').value||0})),150);};
  ['ltStyle','ltAcc','ltPos','ltV','ltHold','ltFx'].forEach(i=>$('#'+i).onchange=sv);$('#ltFxt').oninput=()=>{$('#ltFxtV').textContent=$('#ltFxt').value;sv();};$('#ltAcc').oninput=()=>{ltPrev();sv();};$('#ltEdge').oninput=()=>{$('#ltEdgeV').textContent=$('#ltEdge').value;ltPrev();sv();};$('#ltSize').oninput=()=>{$('#ltSizeV').textContent=$('#ltSize').value;ltPrev();sv();};
  ['ltStyle','ltPos','ltV'].forEach(i=>$('#'+i).addEventListener('change',ltPrev));
  $$('#lwPos button').forEach(b=>b.onclick=()=>api('/api/layout',{lw_pos:b.dataset.v}));
  [['lwRfPos','lw_ref_pos'],['lwRfAl','lw_ref_align']].forEach(([id,k])=>$$('#'+id+' button').forEach(b=>b.onclick=()=>api('/api/layout',{[k]:b.dataset.v})));
  [['lwRfSz','lw_ref_size']].forEach(([id,k])=>{$('#'+id).oninput=()=>{$('#'+id+'V').textContent=$('#'+id).value;clearTimeout($('#'+id)._t);$('#'+id)._t=setTimeout(()=>api('/api/layout',{[k]:+$('#'+id).value}),120);};});
  const lws=()=>{clearTimeout(lws.t);lws.t=setTimeout(()=>api('/api/layout',{lw_h:+$('#lwH').value,lw_op:+$('#lwO').value,lw_edge:+$('#lwE').value}),120);};$('#lwE').oninput=()=>{$('#lwEV').textContent=$('#lwE').value;lws();};
  $('#lwH').oninput=()=>{$('#lwHV').textContent=$('#lwH').value;lws();};$('#lwO').oninput=()=>{$('#lwOV').textContent=$('#lwO').value;lws();};
  const copyIt=async i=>{let ok=false;try{await navigator.clipboard.writeText(i.value);ok=true;}catch(e){}
    if(!ok){i.focus();i.select();try{ok=document.execCommand('copy');}catch(e){}}
    if(ok){try{i.setSelectionRange(0,0);}catch(e){}i.blur();}return ok;};
  $$('.obscp').forEach(b=>b.onclick=async()=>{const ok=await copyIt($('#'+b.dataset.i));$('#obsMsg').textContent=ok?'Address copied.':'Could not copy. Click the address, press Ctrl+A, then Ctrl+C.';});
  $('#ltCopy').onclick=async()=>msg(await copyIt($('#ltUrl'))?'Copied.':'Could not copy. Click the address, press Ctrl+A, then Ctrl+C.');
  const tmsg=t=>{$('#tkMsg').textContent=t;setTimeout(()=>{if($('#tkMsg').textContent===t)$('#tkMsg').textContent='';},3500);};
  const tclear=()=>{TKEDIT='';$('#tkText').value='';$('#tkSave').textContent='Save to the list';$('#tkCancel').classList.add('hide');};
  $('#tkNow').onclick=async()=>{const r=await api('/api/tk/show',{text:$('#tkText').value});if(!r.ok)tmsg(r.error);};
  $('#tkSave').onclick=async()=>{const r=await api('/api/tk/save',{id:TKEDIT,text:$('#tkText').value});if(!r.ok)return tmsg(r.error);tclear();tmsg('Saved.');};
  $('#tkCancel').onclick=tclear;$('#tkHide').onclick=()=>api('/api/tk/hide',{});
  $('#tkList').onclick=async e=>{const b=e.target.closest('button');if(!b)return;const id=b.closest('.ltrow').dataset.id,it=tkCfg().items.find(x=>x.id===id);if(!it)return;
    if(b.dataset.a==='show')await api('/api/tk/show',{id});else if(b.dataset.a==='hide')await api('/api/tk/hide',{});
    else if(b.dataset.a==='edit'){TKEDIT=id;$('#tkText').value=it.text;$('#tkSave').textContent='Update this one';$('#tkCancel').classList.remove('hide');$('#tkText').focus();}
    else if(b.dataset.a==='del'&&confirm('Delete this saved message?')){await api('/api/tk/delete',{id});if(TKEDIT===id)tclear();}};
  const tks=()=>{clearTimeout(tks.t);tks.t=setTimeout(()=>api('/api/tk/style',{speed:+$('#tkSp').value,size:+$('#tkSz').value,color:$('#tkCol').value,bg:$('#tkBg').value,op:+$('#tkOp').value}),120);};
  $$('#tkPos button').forEach(b=>b.onclick=()=>api('/api/tk/style',{pos:b.dataset.v}));
  $('#tkSp').oninput=()=>{$('#tkSpV').textContent=$('#tkSp').value;tks();};$('#tkSz').oninput=()=>{$('#tkSzV').textContent=$('#tkSz').value;tks();};$('#tkOp').oninput=()=>{$('#tkOpV').textContent=$('#tkOp').value;tks();};$('#tkCol').oninput=tks;$('#tkBg').oninput=tks;
  document.querySelector('#mainTabs>[data-v="lt"]').addEventListener('click',()=>setTimeout(ltPrev,60));
})();
document.addEventListener('click',async e=>{const id=e.target&&e.target.id;if(id==='updGo'){await api('/api/update',{action:'install'});}else if(id==='updDl'){const r=await api('/api/update',{action:'download'});UPD_GONE=true;$('#updBar').innerHTML='<span class="grow">Your browser is downloading the update. When it finishes, <b>close Sunday Control</b>, open the downloaded file and follow the steps. Your songs and settings are kept.</span><button class="btn sm" id="updOk">OK</button>';}
 else if(id==='updOk'){UPD_LATER=true;UPD_GONE=false;$('#updBar').classList.add('hide');}
 else if(id==='updNotes')api('/api/update',{action:'page'});
 else if(id==='updLater'){UPD_LATER=true;$('#updBar').classList.add('hide');}
 else if(id==='updSkip'){await api('/api/update',{action:'skip'});}
 else if(id==='updNow'){$('#updTxt').textContent='Checking\u2026';await api('/api/update',{action:'check'});drawUpd(ST);}
 else if(id==='updAuto'){await api('/api/update',{action:'auto',on:$('#updAuto').checked});}});
function render(S){
  drawUpd(S);drawHeard(S);ltRender();scrSync();if(!$('#set-tr').classList.contains('hide'))trDraw();drawPP(S);$$('#layScr button').forEach(b=>b.classList.toggle('on',b.dataset.v===(S.settings.lay_scr||'full')));$$('#laySly button').forEach(b=>b.classList.toggle('on',b.dataset.v===(S.settings.lay_sly||'full')));{const a=S.settings.lay_scr||'full',c=S.settings.lay_sly||'full';$$('#layAll button').forEach(b=>b.classList.toggle('on',a===c&&b.dataset.v===a));}$('#verTag').textContent=S.update?'v'+S.update.cur:'';
  $('#tAuto').checked=S.runsheet.auto!==false;$('#tRehearse').checked=!!S.runsheet.rehearsal;$('#tStage').checked=!!S.runsheet.stage_warn;$('#chipReh').classList.toggle('hide',!S.runsheet.rehearsal);
  const L=S.live;
  const nv=(S.bible.versions||[]).length;
  $('#chipBible').className='chip '+(S.bible.loaded?'ok':'warn');$('#chipBible span').textContent=S.bible.loaded?('Bible: '+S.bible.name+(nv>1?'  (+'+(nv-1)+')':'')):'No Bible loaded';
  $('#bibcard').classList.toggle('hide',S.bible.loaded);drawVerSel(S);if($('#setd').open)drawVersions(S);
  $('#vOne').classList.toggle('on',S.settings.view!=='group');$('#vMany').classList.toggle('on',S.settings.view==='group');
  $('#next').textContent=S.live.mode==='slide'?'Next slide \u203a':S.settings.view==='group'?'Next screen \u203a':'Next verse \u203a';
  const showing=L.mode==='scripture',isMedia=!!(L.mlay&&L.media)&&!showing&&L.mode!=='slide',isSlide=L.mode==='slide'&&!!L.slide;
  $('#badge').classList.toggle('on',showing||isMedia||isSlide);$('.livep').classList.toggle('onair',showing||isMedia||isSlide);$('#badgeT').textContent=(showing||isMedia||isSlide)?'LIVE':(L.mode==='black'?'BLACK':'CLEARED');
  const multiV=(S.bible.versions||[]).length>1&&S.settings.show_version!==false;
  $('#wLab').textContent=isSlide?L.slide.deckname:isMedia?L.media.name:(showing?L.label+(L.ver2?'  \u00b7 '+L.ver+' / '+L.ver2:(multiV&&L.ver?'  \u00b7 '+L.ver:'')):'');
  $('#wSub').textContent=isSlide?((L.slide.label?L.slide.label+' \u00b7 ':'')+'slide '+(L.slide.idx+1)+' of '+L.slide.n):isMedia?(L.media.kind==='video'?(L.media.paused?'video paused':'video playing'):'picture on screen'):showing?(L.pagecount>1?('verse '+(L.page+1)+' of '+L.pagecount+' in '+L.plabel):(L.pagecount===1?'':'reading on')):'';
  $('#queue').innerHTML=S.queue.map((q,i)=>`<div class="qi ${q.id===L.qid?'on':''}" data-s="${q.id}"><span class="n">${q.id===L.qid?'\u25b6':i+1}</span>
    <span class="lab"><b>${esc(q.label)}</b><small>${q.n} verse${q.n>1?'s':''}${q.verlabel?' \u00b7 '+esc(q.verlabel):''}</small></span>
    <span class="tools"><button class="btn sm" data-u="${q.id}">\u2191</button><button class="btn sm" data-d="${q.id}">\u2193</button><button class="btn sm" data-r="${q.id}">\u2715</button></span></div>`).join('');
  $('#qempty').classList.toggle('hide',S.queue.length>0);
  $$('#queue [data-s]').forEach(b=>b.onclick=()=>api('/api/show',{qid:+b.dataset.s}));
  $$('#queue [data-u]').forEach(b=>b.onclick=e=>{e.stopPropagation();api('/api/queue/edit',{cmd:'up',id:+b.dataset.u});});
  $$('#queue [data-d]').forEach(b=>b.onclick=e=>{e.stopPropagation();api('/api/queue/edit',{cmd:'down',id:+b.dataset.d});});
  $$('#queue [data-r]').forEach(b=>b.onclick=e=>{e.stopPropagation();api('/api/queue/edit',{cmd:'remove',id:+b.dataset.r});});
  {const b=$('#prevScr'),h=(S.hist||[])[0];if(b){b.disabled=!h;b.dataset.tip=h?('Previous scripture: bring back '+h.label):'Previous scripture (none yet)';}}
  {const L=S.live,box=$('#hlWords');if(box){const ok=L.mode==='scripture'&&L.text&&L.text.length;$('#hlD').style.display=ok?'':'none';
    if(ok){const key=L.label+'|'+L.ver+'|'+(L.page||0),act=(S.hl&&S.hl.key===key)?S.hl.w:[],txt=L.text.map(v=>v.t).join(' '),sig=key+'|'+JSON.stringify(act)+'|'+txt.length;if(!$('#hlSw').children.length)hlSwatches();
      if(sig!==HLSIG){HLSIG=sig;const m=new Map(act);
        box.innerHTML=L.text.map((v,vi)=>{let wi=0;return (L.text.length>1?'<sup class="kbd">'+v.n+'</sup> ':'')+v.t.split(/([\p{L}\p{N}'\u2019-]+)/u).map((x,i)=>{if(!(i%2))return esc(x);const p=vi+'.'+(wi++),c=m.get(p);return '<span class="hlw" data-p="'+p+'"'+(c?' style="background:'+c+';color:'+hlTxt(c)+'"':'')+'>'+esc(x)+'</span>';}).join('')+' ';}).join('');
        box._act=act;}}}}
  $('#recent').innerHTML=S.recent.map(r=>`<span class="chip2" data-q="${esc(r.q)}">${esc(r.label)}</span>`).join('');
  $('#rempty').classList.toggle('hide',S.recent.length>0);
  $$('#recent .chip2').forEach(c=>c.onclick=()=>api('/api/show',{q:c.dataset.q}));
  if(L.book&&(L.book!==BR.last?.b||L.chapter!==BR.last?.c)){BR.last={b:L.book,c:L.chapter};BR.b=L.book;BR.c=L.chapter;}
  drawChapter();drawTimerList();drawLan();drawTimer();
}
$('#qclear').onclick=()=>{if(confirm('Remove everything from the queue?'))api('/api/queue/edit',{cmd:'clear'});};
async function outputs(){const r=await fetch('/api/outputs?t='+T).then(r=>r.json()).catch(()=>({n:0}));const c=$('#chipOut');
  c.className='chip '+(r.n?'ok':'warn');c.querySelector('span').textContent=r.n?('Output screen connected'+(r.n>1?' ('+r.n+')':'')):'Output screen not open';}

/* ---- pre-service check, backup, restore, first-run guide ---- */
const PF_ICON={ok:'\u2714',warn:'!',bad:'\u2716',info:'i'};
async function micCheck(){
  const o={id:'mic',label:'Microphone',fix:''};
  try{
    if(!navigator.mediaDevices||!navigator.mediaDevices.enumerateDevices)return Object.assign(o,{st:'warn',msg:'This window cannot list microphones.'});
    const d=(await navigator.mediaDevices.enumerateDevices()).filter(x=>x.kind==='audioinput');
    let perm='';try{perm=(await navigator.permissions.query({name:'microphone'})).state;}catch(e){}
    if(!d.length)return Object.assign(o,{st:'bad',msg:'No microphone was found. Plug one in, or check the Windows sound settings.'});
    if(perm==='denied')return Object.assign(o,{st:'bad',msg:'The microphone is blocked for this app. Allow it in Windows, Privacy, Microphone.'});
    return Object.assign(o,{st:'ok',msg:d.length+' found'+(perm==='granted'?'.':'. It will ask your permission the first time you listen.')});
  }catch(e){return Object.assign(o,{st:'warn',msg:'Could not check the microphone.'});}
}
const PF_FIX={out:['Open Output',()=>$('#openout').click()],bible:['Load a Bible',()=>openSet('bib')],pp:['Open ProPresenter tab',()=>$('#mainTabs [data-v="pp"]').click()],sm:['Open setup',()=>openSet('sm')],bk:['Open backup',()=>openSet('bk')]};
async function pfRun(){
  $('#pfSum').textContent='Checking\u2026';
  const [r,m]=await Promise.all([api('/api/preflight',{}),micCheck()]);
  if(!r||!r.ok){$('#pfSum').textContent='The check could not run.';return;}
  const items=r.items.slice();const i=items.findIndex(x=>x.id==='stt');items.splice(i+1,0,m);
  const bad=items.filter(x=>x.st==='bad').length,warn=items.filter(x=>x.st==='warn').length;
  $('#pfSum').textContent=bad?bad+' thing'+(bad>1?'s':'')+(bad>1?' need':' needs')+' fixing before the service.':warn?'Nearly there: '+warn+' thing'+(warn>1?'s':'')+' to look at.':'Everything looks ready.';
  $('#pfList').innerHTML=items.map(x=>'<div class="pfrow"><span class="pfi '+x.st+'">'+PF_ICON[x.st]+'</span><div class="grow"><b>'+esc(x.label)+'</b><small>'+esc(x.msg)+'</small></div>'+(x.fix&&PF_FIX[x.fix]&&x.st!=='ok'?'<button class="btn sm" data-pff="'+x.fix+'">'+PF_FIX[x.fix][0]+'</button>':'')+'</div>').join('');
  const c=$('#chipPre');c.className='chip '+(bad?'bad':warn?'warn':'ok');c.querySelector('span').textContent=bad?bad+' problem'+(bad>1?'s':''):warn?warn+' to look at':'Ready for service';
}
$('#chipPre').onclick=()=>{$('#pfd').showModal();pfRun();};$('#pfRun').onclick=pfRun;$('#pfClose').onclick=()=>$('#pfd').close();
$('#pfGuide').onclick=()=>{$('#pfd').close();fsOpen();};
setTimeout(()=>{pfRun();},9000);setInterval(()=>{pfRun();},15*60*1000);

async function bkLoad(){const r=await api('/api/backup/list',{});if(!r||!r.ok)return;$('#bkList').innerHTML=r.items.length?r.items.map(x=>'<div class="row" style="margin:4px 0"><span class="grow">'+esc(x.when)+'</span><button class="btn sm" data-bkr="'+x.name+'">Restore this one</button></div>').join(''):'None yet. The first one is made when the app starts.';}
function bkDone(r){$('#bkMsg').textContent=r.ok?'Restored '+r.n+' file'+(r.n>1?'s':'')+'. Close Sunday Control and open it again to finish. Your previous files were kept in the backups folder.':(r.error||'Could not restore.');$('#bkDone').classList.toggle('hide',!r.ok);}
$('#bkExport').onclick=async()=>{const r=await api('/api/backup/export',{keys:$('#bkKeys').checked});if(!r||!r.ok)return;const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(r.bundle,null,1)],{type:'application/json'}));a.download=r.name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove();},3000);$('#bkMsg').textContent='Saving '+r.name+'. Keep a copy on a USB stick.';};
$('#bkImport').onclick=async()=>{const f=$('#bkFile').files[0];if(!f){$('#bkMsg').textContent='Choose a backup file first.';return;}let b;try{b=JSON.parse(await f.text());}catch(e){$('#bkMsg').textContent='That file could not be read.';return;}if(!confirm('Replace your current settings, names, songs and order of service with this backup?'))return;bkDone(await api('/api/backup/import',{bundle:b}));};
$('#bkQuit').onclick=()=>api('/api/quit',{});$('#bkGuide').onclick=()=>{$('#setd').close();fsOpen();};

function drawRestore(S){const b=$('#rsBar');if(!b)return;const r=S.restore;const k=r?JSON.stringify(r.lines)+r.saved:'';if(k===b.dataset.k)return;b.dataset.k=k;b.classList.toggle('hide',!r);
  if(r)b.innerHTML='<div class="hr"><span class="grow">&#8634; Last time Sunday Control closed, the screen was showing <b>'+esc(r.lines.join(', '))+'</b>.</span><button class="btn sm live" id="rsDo">Put it back</button><button class="btn sm" id="rsNo">No thanks</button></div>';}
setInterval(()=>{if(typeof ST!=='undefined'&&ST)drawRestore(ST);},1500);

let FS_STOP=null;
async function fsDraw(){
  const sm=await api('/api/sermon/get',{});const c=(sm&&sm.cfg)||{};
  const bib=ST&&ST.bible&&ST.bible.loaded,outOk=$('#chipOut').classList.contains('ok');
  const sp=c.stt==='deepgram'?(c.has_dgkey?[true,'Deepgram is set up.']:[false,'Deepgram is chosen but has no key yet.']):(c.whisper&&c.model?[true,'Whisper is set up on this computer.']:[false,'Not set up yet. Pick Deepgram (online) or Whisper (on this computer).']);
  const rows=[
    [bib,'A Bible',bib?'Loaded: '+esc(ST.bible.name)+'.':'Load a Bible file so scriptures can be shown.',['fsBible','Load a Bible']],
    [sp[0],'Turn speech into words',sp[1],['fsSpeech','Choose']],
    [outOk,'The Output screen',outOk?'Connected.':'Open it and drag that window onto the projector.',['fsOut','Open Output']],
    [null,'Test the microphone','Press the button, then speak. The bar should move.',['fsMic','Test'],'<div class="meter"><i id="fsMeter"></i></div><small id="fsMicMsg"></small>'],
    [true,'Backups','Made automatically every day. You can also save a copy to a USB stick.',['fsBk','Open backup']]];
  $('#fsList').innerHTML=rows.map(r=>'<div class="pfrow"><span class="pfi '+(r[0]===null?'info':r[0]?'ok':'warn')+'">'+(r[0]===null?'?':r[0]?'\u2714':'!')+'</span><div class="grow"><b>'+r[1]+'</b><small>'+r[2]+'</small>'+(r[4]||'')+'</div><button class="btn sm" id="'+r[3][0]+'">'+r[3][1]+'</button></div>').join('');
}
function fsOpen(){fsDraw();$('#fsd').showModal();}
function fsClose(){if(FS_STOP)FS_STOP();$('#fsd').close();}
$('#fsDone').onclick=async()=>{await api('/api/settings',{setup_done:true});fsClose();};
$('#fsPre').onclick=()=>{fsClose();$('#pfd').showModal();pfRun();};
async function fsMic(){const msg=$('#fsMicMsg'),bar=$('#fsMeter');if(FS_STOP)FS_STOP();let st;try{st=await navigator.mediaDevices.getUserMedia({audio:true});}catch(e){msg.textContent='The microphone could not be opened: '+(e.name==='NotAllowedError'?'it is blocked. Allow it in Windows, Privacy, Microphone.':'none found.');return;}
  const ac=new (window.AudioContext||window.webkitAudioContext)(),an=ac.createAnalyser();an.fftSize=512;ac.createMediaStreamSource(st).connect(an);const buf=new Uint8Array(an.fftSize);let peak=0,on=true;msg.textContent='Listening for 6 seconds\u2026';
  const tick=()=>{if(!on)return;an.getByteTimeDomainData(buf);let m=0;for(const v of buf)m=Math.max(m,Math.abs(v-128));peak=Math.max(peak,m);bar.style.width=Math.min(100,m*1.6)+'%';requestAnimationFrame(tick);};tick();
  const stop=()=>{on=false;st.getTracks().forEach(t=>t.stop());ac.close();bar.style.width='0';FS_STOP=null;};FS_STOP=stop;
  setTimeout(()=>{if(!on)return;stop();msg.textContent=peak>12?'Heard you clearly. The microphone works.':'Almost no sound came in. Check the microphone is on and chosen in Windows.';},6000);}
document.addEventListener('click',async e=>{
  const t=e.target.closest?e.target.closest('button'):null;if(!t)return;
  if(t.dataset.pff){$('#pfd').close();PF_FIX[t.dataset.pff][1]();return;}
  if(t.dataset.bkr){if(confirm('Replace your current settings, names, songs and order of service with this backup?'))bkDone(await api('/api/backup/restore',{name:t.dataset.bkr}));return;}
  if(t.id==='rsDo'){const r=await api('/api/restore/do',{});if(r&&!r.ok)alert(r.error);return;}
  if(t.id==='rsNo'){await api('/api/restore/dismiss',{});return;}
  if(t.id==='fsBible'){fsClose();openSet('bib');}else if(t.id==='fsSpeech'){fsClose();openSet('sm');}else if(t.id==='fsOut'){$('#openout').click();setTimeout(fsDraw,2500);}else if(t.id==='fsMic'){fsMic();}else if(t.id==='fsBk'){fsClose();openSet('bk');}
});
setTimeout(()=>{if(!ST||!ST.settings||ST.settings.setup_done)return;if(ST.bible&&ST.bible.loaded){api('/api/settings',{setup_done:true});return;}fsOpen();},6500);
startPoll(render);setInterval(drawTimer,250);setInterval(outputs,2000);outputs();
</script></body></html>"""

if __name__ == "__main__":
    try:
        main()
    except Exception:                                   # a windowless app cannot show errors, so keep them in a file
        with contextlib.suppress(Exception):
            os.makedirs(APP_DIR, exist_ok=True)
            with open(os.path.join(APP_DIR, "error.log"), "a", encoding="utf8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
        raise
