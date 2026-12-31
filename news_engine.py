"""Live Indian & Global Market News Aggregator with Hindi Translation & Swara Neural TTS."""
from __future__ import annotations

import asyncio
import datetime
import email.utils
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd
import requests

try:
    IST_TZ = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST_TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORTS_DIR = os.path.join(BASE_DIR, "Reports")
AUDIO_DIR = os.path.join(REPORTS_DIR, "audio")
STORE_FILE = os.path.join(DATA_DIR, "news_store.json")
STORE_DATE_FILE = os.path.join(DATA_DIR, "store_date.txt")
ALERT_SEEN_FILE = os.path.join(DATA_DIR, "alerted_ids.json")
DASHBOARD_HTML = os.path.join(REPORTS_DIR, "News_Market_Dashboard.html")
DHAN_MAP_FILE = os.path.join(BASE_DIR, "dhan_nse_map.csv")

VOICE_HI = "hi-IN-SwaraNeural"
VOICE_EN = "en-IN-NeerjaNeural"
RETENTION_DAYS = 2
MAX_PREGEN_AUDIO = 40 if os.environ.get("GITHUB_ACTIONS") == "true" else 20
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}

RSS_FEEDS: List[Tuple[str, str, str]] = [
    ("Moneycontrol Business", "https://www.moneycontrol.com/rss/business.xml", "INDIA"),
    ("Moneycontrol Markets", "https://www.moneycontrol.com/rss/marketreports.xml", "INDIA"),
    ("Moneycontrol Buzzing", "https://www.moneycontrol.com/rss/buzzingstocks.xml", "INDIA"),
    ("Economic Times Markets", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", "INDIA"),
    ("Economic Times Stocks", "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms", "INDIA"),
    ("LiveMint Markets", "https://www.livemint.com/rss/markets", "INDIA"),
    ("Business Standard", "https://www.business-standard.com/rss/markets-106.rss", "INDIA"),
    ("CNBC-TV18 Market", "https://www.cnbctv18.com/commonfeeds/v1/cne/rss/market.xml", "INDIA"),
    (
        "Corp Actions (Split/Demerger)",
        "https://news.google.com/rss/search?q=(%22stock+split%22+OR+demerger+OR+%22bonus+issue%22+OR+%22rights+issue%22+OR+buyback+OR+delisting+OR+%22record+date%22)+India+NSE+OR+BSE+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "CORP_QUERY",
    ),
    (
        "Stock Deals / Orders / Disputes",
        "https://news.google.com/rss/search?q=(%22order+win%22+OR+%22bags+order%22+OR+%22contract+worth%22+OR+acquisition+OR+dispute+OR+lawsuit+OR+%22SEBI+penalty%22+OR+%22tax+notice%22)+NSE+OR+BSE+stock+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "INDIA",
    ),
    (
        "NSE Stocks Breaking (Good/Bad)",
        "https://news.google.com/rss/search?q=(RVNL+OR+IRCON+OR+IRCTC+OR+HAL+OR+BEL+OR+BHEL+OR+%22HDFC+Bank%22+OR+%22ICICI+Bank%22+OR+SBI+OR+Reliance+OR+Infosys+OR+TCS+OR+Adani+OR+Suzlon+OR+IREDA)+share+price+news+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "INDIA",
    ),
    (
        "NSE Stock Movers Today",
        "https://news.google.com/rss/search?q=(NSE+OR+BSE)+(shares+fall+OR+shares+jump+OR+shares+surge+OR+shares+plunge+OR+shares+slip+OR+target+price)+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "INDIA",
    ),
    (
        "Trump / Trade / Tariffs",
        "https://news.google.com/rss/search?q=(%22Donald+Trump%22+OR+Trump)+(tariff+OR+trade+OR+India+OR+sanction+OR+oil+OR+Fed+OR+China+OR+market)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "GLOBAL",
    ),
    (
        "Fed / RBI / Global Macro",
        "https://news.google.com/rss/search?q=(%22Federal+Reserve%22+OR+%22RBI%22+OR+%22Middle+East%22+OR+US+inflation)+stock+market+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "GLOBAL",
    ),
    (
        "Crypto Major News",
        "https://news.google.com/rss/search?q=(Bitcoin+OR+Ethereum+OR+%22crypto+market%22+OR+%22SEC+crypto%22)+(surge+OR+crash+OR+plunge+OR+rally+OR+ETF+OR+hack+OR+ban+OR+regulation+OR+record+OR+Trump)+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "CRYPTO_QUERY",
    ),
    (
        "Commodities Major News",
        "https://news.google.com/rss/search?q=(%22gold+price%22+OR+%22silver+price%22+OR+%22Brent+crude%22+OR+%22crude+oil%22+OR+%22copper+price%22+OR+OPEC)+(surge+OR+crash+OR+rally+OR+fall+OR+record+OR+India+OR+MCX)+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "COMMODITY_QUERY",
    ),
    (
        "Indian Indices News",
        "https://news.google.com/rss/search?q=(%22Nifty+50%22+OR+%22Bank+Nifty%22+OR+Sensex+OR+FinNifty+OR+%22India+VIX%22+OR+%22Nifty+Midcap%22)+(surge+OR+crash+OR+rally+OR+fall+OR+expiry+OR+outlook+OR+levels+OR+support+OR+resistance+OR+record)+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "INDEX_QUERY",
    ),
    (
        "F&O Stocks / Breakout Setups",
        "https://news.google.com/rss/search?q=(%22F%26O%22+OR+%22open+interest%22+OR+%22short+covering%22+OR+%22long+buildup%22+OR+breakout+OR+%22F%26O+ban%22)+NSE+stock+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
        "FNO_QUERY",
    ),
]

CORP_ACTION_KW = [
    r"\bstock split\b", r"\bshare split\b", r"\bsplit\b", r"\bdemerger\b", r"\bdemerged\b",
    r"\bspin[\s-]?off\b", r"\bbonus share", r"\bbonus issue\b", r"\brights issue\b",
    r"\bbuy[\s-]?back\b", r"\bdelisting\b", r"\bdelist\b", r"\brecord date\b",
    r"\bex[\s-]?date\b", r"\bex[\s-]?dividend\b", r"\bamalgamation\b", r"\bface value\b",
    r"\bsub[\s-]?division\b", r"\bscheme of arrangement\b",
]
NEGATIVE_KW = [
    r"\bdispute\b", r"\blawsuit\b", r"\bplunge[sd]?\b", r"\bcrash(?:es|ed)?\b", r"\bslump[sd]?\b",
    r"\bfall[s]?\b", r"\bfell\b", r"\bdrop[s]?\b", r"\bdecline[sd]?\b", r"\btumble[sd]?\b",
    r"\bpenalty\b", r"\bfine[sd]?\b", r"\bsebi\b.{0,25}\b(ban|notice|order|fine|probe|bar|warn)",
    r"\bnotice\b", r"\bprobe\b", r"\binvestigat", r"\braid(?:s|ed)?\b", r"\bfraud\b",
    r"\bdefault(?:s|ed)?\b", r"\bdebt crisis\b", r"\bdowngrade[sd]?\b", r"\bcut[s]?\b.{0,18}\brating",
    r"\bloss(?:es)?\b", r"\bweak\b", r"\bcancel(?:s|led|ed|lation)?\b", r"\bterminate[sd]?\b",
    r"\breject(?:s|ed)?\b", r"\bsanction(?:s|ed)?\b", r"\btariff(?:s)?\b", r"\btrade war\b",
    r"\bwarning\b", r"\bwar\b", r"\battack\b", r"\btension[s]?\b", r"\bpromoter.{0,15}sell",
    r"\bsell[\s-]?off\b", r"\bhawkish\b", r"\brate hike\b", r"\bmiss(?:es|ed)? estimates\b",
    r"\bblock deal\b.{0,20}\bsell", r"\bsharp fall\b", r"\bworst\b", r"\bfear[s]?\b",
    r"\bthreat(?:s|en)?\b", r"\bban(?:s|ned)?\b", r"\brestrict",
]
POSITIVE_KW = [
    r"\bbags?\b.{0,25}\b(order|contract|deal|project)", r"\bwins?\b.{0,25}\b(order|contract|deal|project|bid)",
    r"\bnew order\b", r"\bnew project\b", r"\border win\b", r"\bcontract worth\b",
    r"\baward(?:s|ed)?\b.{0,20}\bcontract", r"\bacquir(?:e[sd]?|ing)\b", r"\bacquisition\b",
    r"\bmerger\b", r"\bpartnership\b", r"\bjoint venture\b", r"\btie[\s-]?up\b",
    r"\bupgrade[sd]?\b", r"\bdividend\b", r"\bstrong\b.{0,20}\b(profit|q[1-4]|result|growth)",
    r"\bprofit jump", r"\bprofit surge", r"\bnet profit\b.{0,15}\bup\b", r"\brecord high\b",
    r"\ball[\s-]?time high\b", r"\bapproval\b", r"\bapproves?\b", r"\bcleared?\b",
    r"\bexpansion\b", r"\blaunch(?:es|ed)?\b", r"\btarget hike\b", r"\bbuy rating\b",
    r"\brally\b", r"\brallies\b", r"\bsurge[sd]?\b", r"\bgain[s]?\b", r"\bjump[s]?\b",
    r"\bboost[s]?\b", r"\bpositive\b", r"\bbullish\b", r"\brelief\b", r"\bceasefire\b",
    r"\btrade deal\b", r"\btariff cut\b", r"\brate cut\b", r"\binvestment\b",
]
GLOBAL_LEADER_KW = [
    r"\btrump\b", r"\bdonald trump\b", r"\bwhite house\b", r"\bpowell\b", r"\bfed\b",
    r"\bfederal reserve\b", r"\brbi\b", r"\bsebi\b", r"\bmodi\b", r"\bfinance minister\b",
    r"\bnirmala\b", r"\btariff", r"\bsanction", r"\btrade war\b", r"\bcrude\b", r"\biran\b",
    r"\bisrael\b", r"\bmiddle east\b", r"\bchina\b", r"\bputin\b", r"\bukraine\b",
]

# Common brand aliases -> NSE Symbol
COMPANY_ALIASES: List[Tuple[str, str]] = [
    ("hdfc bank", "HDFCBANK"), ("icici bank", "ICICIBANK"), ("state bank of india", "SBIN"),
    ("sbi ", "SBIN"), ("axis bank", "AXISBANK"), ("kotak mahindra", "KOTAKBANK"),
    ("indusind bank", "INDUSINDBK"), ("reliance industries", "RELIANCE"), ("reliance", "RELIANCE"),
    ("tata consultancy", "TCS"), ("tcs ", "TCS"), ("infosys", "INFY"), ("wipro", "WIPRO"),
    ("hcl tech", "HCLTECH"), ("tech mahindra", "TECHM"), ("bharti airtel", "BHARTIARTL"),
    ("airtel", "BHARTIARTL"), ("bajaj finance", "BAJFINANCE"), ("bajaj finserv", "BAJAJFINSV"),
    ("mahindra & mahindra", "M&M"), ("tata motors", "TATAMOTORS"), ("maruti suzuki", "MARUTI"),
    ("tata steel", "TATASTEEL"), ("jsw steel", "JSWSTEEL"), ("hindalco", "HINDALCO"),
    ("larsen & toubro", "LT"), ("l&t ", "LT"), ("adani enterprises", "ADANIENT"),
    ("adani ports", "ADANIPORTS"), ("adani green", "ADANIGREEN"), ("adani power", "ADANIPOWER"),
    ("sun pharma", "SUNPHARMA"), ("dr reddy", "DRREDDY"), ("cipla", "CIPLA"),
    ("itc ", "ITC"), ("hindustan unilever", "HINDUNILVR"), ("asian paints", "ASIANPAINT"),
    ("titan ", "TITAN"), ("ultratech", "ULTRACEMCO"), ("nestle india", "NESTLEIND"),
    ("ntpc", "NTPC"), ("power grid", "POWERGRID"), ("ongc", "ONGC"), ("coal india", "COALINDIA"),
    ("bhel", "BHEL"), ("hal ", "HAL"), ("hindustan aeronautics", "HAL"), ("bel ", "BEL"),
    ("zomato", "ETERNAL"), ("paytm", "PAYTM"), ("jio financial", "JIOFIN"),
    ("indigo", "INDIGO"), ("vedanta", "VEDL"), ("vodafone idea", "IDEA"), ("yes bank", "YESBANK"),
    ("punjab national bank", "PNB"), ("bank of baroda", "BANKBARODA"), ("canara bank", "CANBK"),
    ("trent", "TRENT"), ("dmart", "DMART"), ("avenue supermarts", "DMART"),
    ("rail vikas nigam", "RVNL"), ("rail vikas", "RVNL"), ("rvnl", "RVNL"),
    ("ircon international", "IRCON"), ("ircon", "IRCON"), ("irctc", "IRCTC"), ("irfc", "IRFC"),
    ("nbcc", "NBCC"), ("hudco", "HUDCO"), ("ireda", "IREDA"), ("suzlon", "SUZLON"),
    ("mazagon dock", "MAZDOCK"), ("mazdock", "MAZDOCK"), ("cochin shipyard", "COCHINSHIP"),
    ("garden reach", "GRSE"), ("grse", "GRSE"), ("beml", "BEML"), ("titagarh", "TITAGARH"),
    ("jupiter wagons", "JWL"), ("power finance", "PFC"), ("pfc ", "PFC"),
    ("rec ltd", "RECLTD"), ("rural electrification", "RECLTD"), ("nhpc", "NHPC"), ("sjvn", "SJVN"),
    ("tata power", "TATAPOWER"), ("tata elxsi", "TATAELXSI"), ("kpit", "KPITTECH"),
    ("dlf ", "DLF"), ("godrej properties", "GODREJPROP"), ("swiggy", "SWIGGY"), ("nykaa", "NYKAA"),
    ("polycab", "POLYCAB"), ("dixon", "DIXON"), ("persistent", "PERSISTENT"), ("coforge", "COFORGE"),
    ("apollo hospital", "APOLLOHOSP"), ("federal bank", "FEDERALBNK"), ("idfc first", "IDFCFIRSTB"),
    ("au small finance", "AUBANK"), ("bandhan bank", "BANDHANBNK"), ("cholamandalam", "CHOLAFIN"),
    ("bajaj auto", "BAJAJ-AUTO"), ("eicher motors", "EICHERMOT"), ("hero motocorp", "HEROMOTOCO"),
    ("motherson", "MOTHERSON"), ("siemens", "SIEMENS"), ("abb india", "ABB"), ("cg power", "CGPOWER"),
    ("indian oil", "IOC"), ("bpcl", "BPCL"), ("hpcl", "HPCL"), ("gail ", "GAIL"),
    ("sail ", "SAIL"), ("nmdc", "NMDC"), ("jindal steel", "JINDALSTEL"), ("voltas", "VOLTAS"),
    ("havells", "HAVELLS"), ("pidilite", "PIDILITIND"), ("muthoot finance", "MUTHOOTFIN"),
    ("hdfc life", "HDFCLIFE"), ("sbi life", "SBILIFE"), ("icici prudential", "ICICIPRULI"),
    ("lic ", "LICI"), ("cdsl", "CDSL"), ("bse ltd", "BSE"), ("mcx ", "MCX"),
    ("angel one", "ANGELONE"), ("ptc industries", "PTCIL"),
]


def ensure_dirs() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)
    os.makedirs(AUDIO_DIR, exist_ok=True)


def ist_now() -> datetime.datetime:
    return datetime.datetime.now(IST_TZ)


def clean_text(raw: str) -> str:
    txt = html.unescape(raw or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def load_dhan_map() -> Tuple[Dict[str, str], List[Tuple[str, str]]]:
    """Returns (symbol -> DHAN_ID, list of (lowercase_company_phrase, symbol) sorted longest first)."""
    sym_map: Dict[str, str] = {}
    name_index: List[Tuple[str, str]] = []
    if not os.path.exists(DHAN_MAP_FILE):
        return sym_map, name_index
    try:
        df = pd.read_csv(DHAN_MAP_FILE)
        for s, d in zip(df["SYMBOL"], df["DHAN_ID"]):
            if pd.isna(s) or pd.isna(d):
                continue
            sym = str(s).strip().upper()
            did = str(d).strip()
            if not sym or not did:
                continue
            sym_map[sym] = did
            if ":" in did:
                cname = did.split(":", 1)[1].strip().lower()
                # Ignore very generic short names
                if len(cname) >= 6:
                    name_index.append((cname, sym))
    except Exception:
        pass
    name_index.sort(key=lambda x: len(x[0]), reverse=True)
    return sym_map, name_index


def detect_stock(text: str, sym_map: Dict[str, str], name_index: List[Tuple[str, str]]) -> str:
    low = f" {text.lower()} "
    for alias, sym in COMPANY_ALIASES:
        if alias in low:
            return sym
    for cname, sym in name_index:
        if len(cname) >= 8 and cname in low:
            return sym
    # Exact NSE uppercase ticker token check (3+ chars for known tickers like HAL/BEL/TCS/SBI/ITC/DLF)
    for tok in re.findall(r"\b[A-Z]{3,12}\b", text):
        if tok in sym_map and tok not in {
            "NEWS", "DATA", "WEEK", "YEAR", "LIVE", "MARKETS", "STOCK", "STOCKS",
            "INDIA", "INDIAN", "HIGH", "LOWS", "OPEN", "CLOSE", "BANK", "GOLD",
            "CRUDE", "TRADE", "TRUMP", "NEXT", "RATE", "RATES", "BOND", "FUND",
            "FUNDS", "SEBI", "SHARE", "SHARES", "MORE", "HERE", "FROM", "WITH",
            "OVER", "DOWN", "JUMP", "FALL", "GAIN", "LOSS", "DEAL", "PLAN",
            "BEST", "TOP", "CASH", "HOME", "TECH", "AUTO", "POWER", "GLOBAL",
            "AND", "THE", "FOR", "NOT", "BUT", "ALL", "NEW", "OLD", "OUT", "GET",
            "HAS", "HOW", "WHY", "WHO", "NOW", "MAY", "CAN", "SET", "HIT", "BUY",
            "SELL", "YES", "IPO", "ETF", "USD", "INR", "RBI", "FED", "GDP", "CPI",
            "PCE", "FII", "DII", "NSE", "BSE", "MCX", "PSU", "OIL", "GAS", "BIG",
        }:
            return tok
    return ""


def parse_pubdate(raw_dt: str, fallback: datetime.datetime) -> datetime.datetime:
    if not raw_dt:
        return fallback
    try:
        dt = email.utils.parsedate_to_datetime(raw_dt)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(IST_TZ)
    except Exception:
        pass
    try:
        dt = datetime.datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(IST_TZ)
    except Exception:
        return fallback


def make_id(title: str, link: str) -> str:
    norm = re.sub(r"\W+", "", title.lower())[:90]
    if not norm:
        norm = link
    return hashlib.sha1(norm.encode("utf-8", errors="ignore")).hexdigest()[:12]


def _matches_any(text_low: str, patterns: List[str]) -> List[str]:
    hits = []
    for pat in patterns:
        m = re.search(pat, text_low)
        if m:
            hits.append(m.group(0).strip())
    return hits


MAJOR_CRYPTO_KW = [
    r"\bbitcoin\b", r"\bbtc\b", r"\bethereum\b", r"\beth\b", r"\bcrypto\b", r"\bsec\b",
    r"\betf\b", r"\bbinance\b", r"\bcoinbase\b", r"\bhack\b", r"\bban\b", r"\bregulation\b",
    r"\bcrash\b", r"\bplunge\b", r"\bsurge\b", r"\brally\b", r"\brecord high\b", r"\btrump\b",
]
MAJOR_COMMODITY_KW = [
    r"\bgold\b", r"\bsilver\b", r"\bcrude\b", r"\bbrent\b", r"\bcopper\b", r"\bmetal[s]?\b",
    r"\bopec\b", r"\bnatural gas\b", r"\bmcx\b", r"\baluminium\b", r"\bzinc\b",
]


def classify_item(title: str, summary: str, feed_tag: str) -> Tuple[str, bool, List[str]]:
    """Returns (category, is_urgent, matched_tags)."""
    combined = f"{title} {summary}".lower()

    # Keep Crypto & Commodities cleanly separated so they never interrupt stock news playback
    if feed_tag == "CRYPTO_QUERY":
        tags = ["CRYPTO"]
        if any(k in combined for k in ("bitcoin", "btc")):
            tags.append("BTC")
        if any(k in combined for k in ("ethereum", "eth")):
            tags.append("ETH")
        urgent = any(k in combined for k in ("crash", "plunge", "hack", "ban", "surge", "record", "etf"))
        return "CRYPTO", urgent, tags

    if feed_tag == "COMMODITY_QUERY":
        tags = ["COMMODITY"]
        if "gold" in combined:
            tags.append("GOLD")
        if "silver" in combined:
            tags.append("SILVER")
        if "crude" in combined or "brent" in combined or "oil" in combined:
            tags.append("CRUDE")
        if "copper" in combined or "metal" in combined:
            tags.append("METALS")
        urgent = any(k in combined for k in ("crash", "plunge", "surge", "record", "opec"))
        return "COMMODITY", urgent, tags

    if feed_tag == "INDEX_QUERY":
        tags = ["INDEX"]
        if "bank nifty" in combined or "banknifty" in combined:
            tags.append("BANKNIFTY")
        if "nifty 50" in combined or ("nifty" in combined and "bank nifty" not in combined):
            tags.append("NIFTY")
        if "sensex" in combined:
            tags.append("SENSEX")
        if "finnifty" in combined or "fin nifty" in combined:
            tags.append("FINNIFTY")
        if "india vix" in combined or "vix" in combined:
            tags.append("INDIA VIX")
        if "midcap" in combined:
            tags.append("MIDCAP")
        urgent = any(k in combined for k in ("crash", "plunge", "surge", "record", "expiry", "all-time high"))
        return "INDEX", urgent, tags

    if feed_tag == "FNO_QUERY":
        tags = ["F&O"]
        if "long buildup" in combined or "long build" in combined:
            tags.append("LONG BUILDUP")
        if "short covering" in combined:
            tags.append("SHORT COVERING")
        if "breakout" in combined:
            tags.append("BREAKOUT")
        if "open interest" in combined or "oi " in combined:
            tags.append("OI ALERT")
        if "f&o ban" in combined or "ban list" in combined:
            tags.append("F&O BAN")
        urgent = any(k in combined for k in ("short covering", "long buildup", "breakout", "f&o ban", "surge"))
        return "FNO", urgent, tags

    ca_hits = _matches_any(combined, CORP_ACTION_KW)
    # Exclude retrospective summary articles ("674 companies delisted in 5 years") from urgent CA alerts
    if ca_hits and re.search(r"\b(last|past)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(year|month)|companies delisted|\d+\s+companies\s+in\s+(last\s+)?\w+\s+years|historical", combined):
        ca_hits = []
    neg_hits = _matches_any(combined, NEGATIVE_KW)
    pos_hits = _matches_any(combined, POSITIVE_KW)
    leader_hits = _matches_any(combined, GLOBAL_LEADER_KW)

    tags: List[str] = []
    if any(k in combined for k in ("trump", "donald trump")):
        tags.append("TRUMP")
    if any(k in combined for k in ("tariff", "trade war", "sanction")):
        tags.append("TARIFF/TRADE")
    if any(k in combined for k in ("split", "demerger", "spin-off", "spinoff")):
        tags.append("SPLIT/DEMERGER")
    if any(k in combined for k in ("bonus", "rights issue", "buyback", "delist")):
        tags.append("CORP ACTION")
    if any(k in combined for k in ("dispute", "lawsuit", "penalty", "sebi", "raid", "fraud")):
        tags.append("LEGAL/SEBI")
    if any(k in combined for k in ("order", "contract", "project", "acquisition")):
        tags.append("ORDER/DEAL")
    if any(k in combined for k in ("fed", "federal reserve", "powell", "rbi")):
        tags.append("CENTRAL BANK")

    if ca_hits:
        return "CORPORATE_ACTION", True, tags or ["CORP ACTION"]

    if leader_hits and neg_hits:
        return "NEGATIVE", True, tags or ["GLOBAL ALERT"]

    if len(neg_hits) > len(pos_hits) and len(neg_hits) >= 1:
        urgent = any(
            k in combined
            for k in (
                "trump", "tariff", "sanction", "crash", "plunge", "fraud", "raid",
                "lawsuit", "dispute", "penalty", "default", "ban", "cancel", "notice",
                "war", "attack", "probe", "downgrade",
            )
        )
        return "NEGATIVE", urgent, tags

    if len(pos_hits) >= 1 and len(pos_hits) >= len(neg_hits):
        urgent = any(
            k in combined
            for k in ("acquisition", "order win", "contract worth", "bags order", "tariff cut", "rate cut", "ceasefire")
        )
        return "POSITIVE", urgent, tags

    return "MACRO", bool(feed_tag == "GLOBAL" and "TRUMP" in tags), tags


def fetch_single_feed(feed_name: str, url: str, feed_tag: str) -> List[dict]:
    items: List[dict] = []
    now_dt = ist_now()
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code != 200 or not resp.content:
            return items
        root = ET.fromstring(resp.content)
        # Support RSS <item> and Atom <entry>
        nodes = root.findall(".//item")
        if not nodes:
            nodes = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        max_nodes = 10 if feed_tag in ("CRYPTO_QUERY", "COMMODITY_QUERY", "INDEX_QUERY", "FNO_QUERY") else 25
        for node in nodes[:max_nodes]:
            title = clean_text(
                node.findtext("title")
                or node.findtext("{http://www.w3.org/2005/Atom}title")
                or ""
            )
            if not title or len(title) < 12:
                continue
            link = clean_text(
                node.findtext("link")
                or (
                    node.find("{http://www.w3.org/2005/Atom}link").attrib.get("href", "")
                    if node.find("{http://www.w3.org/2005/Atom}link") is not None
                    else ""
                )
            )
            desc = clean_text(
                node.findtext("description")
                or node.findtext("{http://www.w3.org/2005/Atom}summary")
                or ""
            )
            # Clean trailing " - SourceName" from Google News titles
            source_label = feed_name
            if "news.google.com" in url and " - " in title:
                parts = title.rsplit(" - ", 1)
                if len(parts[1]) <= 40:
                    title, source_label = parts[0].strip(), parts[1].strip()
                    desc = "" if desc.startswith(title[:20]) else desc

            pub_raw = (
                node.findtext("pubDate")
                or node.findtext("{http://www.w3.org/2005/Atom}updated")
                or node.findtext("{http://www.w3.org/2005/Atom}published")
                or ""
            )
            pub_dt = parse_pubdate(pub_raw, now_dt)
            if (now_dt - pub_dt).total_seconds() > 36 * 3600:
                continue
            if pub_dt > now_dt + datetime.timedelta(hours=1):
                pub_dt = now_dt

            if len(desc) > 400:
                desc = desc[:397].rsplit(" ", 1)[0] + "..."
            # Avoid duplicate desc equal to title
            if desc and desc.lower().startswith(title.lower()[:35]):
                desc = ""

            if feed_tag == "CRYPTO_QUERY":
                low_t = title.lower()
                # Strict filter: keep ONLY major crypto headlines (Bitcoin/Ethereum/market/SEC/ETF/hack/big moves)
                if not any(k in low_t for k in ("bitcoin", "btc", "ethereum", "eth", "crypto", "binance", "sec", "etf")):
                    continue
                if not any(k in low_t for k in ("surge", "crash", "plunge", "rally", "drop", "jump", "fall", "etf", "hack", "ban", "regulation", "record", "trump", "billion")):
                    continue
            items.append(
                {
                    "id": make_id(title, link),
                    "title_en": title,
                    "summary_en": desc,
                    "source": source_label,
                    "feed_tag": feed_tag,
                    "link": link,
                    "pub_ts": pub_dt.timestamp(),
                    "pub_iso": pub_dt.isoformat(),
                    "pub_display": pub_dt.strftime("%d-%b %H:%M"),
                }
            )
    except Exception:
        return []
    return items


def reset_if_new_day(now_dt: datetime.datetime) -> bool:
    """Erases previous day's stored news, alerted IDs, and MP3 cache when a new IST calendar day begins."""
    today_str = now_dt.strftime("%Y-%m-%d")
    prev_str = ""
    if os.path.exists(STORE_DATE_FILE):
        try:
            with open(STORE_DATE_FILE, "r", encoding="utf-8") as f:
                prev_str = f.read().strip()
        except OSError:
            prev_str = ""

    if prev_str == today_str:
        return False

    # First time tracking today OR a brand-new day: keep fresh start on day rollover
    if prev_str and prev_str != today_str:
        for path in (STORE_FILE, ALERT_SEEN_FILE):
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
        if os.path.isdir(AUDIO_DIR):
            for fn in os.listdir(AUDIO_DIR):
                if fn.endswith(".mp3"):
                    try:
                        os.remove(os.path.join(AUDIO_DIR, fn))
                    except OSError:
                        pass

    try:
        with open(STORE_DATE_FILE, "w", encoding="utf-8") as f:
            f.write(today_str)
    except OSError:
        pass
    return bool(prev_str and prev_str != today_str)


def load_store() -> Dict[str, dict]:
    if not os.path.exists(STORE_FILE):
        return {}
    try:
        with open(STORE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_store(store: Dict[str, dict]) -> None:
    now_dt = ist_now()
    cutoff = _last_market_close_ts(now_dt)
    # Keep only today's session window (since previous market close 3:30 PM IST); previous days auto-erase
    pruned = {k: v for k, v in store.items() if float(v.get("pub_ts", 0)) >= cutoff}
    # Cap to latest 400 items to keep dashboard ultra-fast
    ordered = sorted(pruned.items(), key=lambda kv: float(kv[1].get("pub_ts", 0)), reverse=True)[:400]
    with open(STORE_FILE, "w", encoding="utf-8") as f:
        json.dump(dict(ordered), f, ensure_ascii=False, indent=1)


def _gtx_translate(text: str) -> Optional[str]:
    try:
        r = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "en", "tl": "hi", "dt": "t", "q": text},
            timeout=12,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        if r.status_code == 200:
            data = r.json()
            if data and isinstance(data, list) and data[0]:
                out = "".join(str(seg[0]) for seg in data[0] if seg and seg[0])
                if out.strip():
                    return out.strip()
    except Exception:
        pass
    return None


def _has_devanagari(s: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", s or ""))


def translate_batch_to_hindi(texts: List[str]) -> List[str]:
    """Translates English strings to Hindi using Google gtx endpoint (fast, batched) with fallback."""
    if not texts:
        return []
    out: List[str] = []
    chunk_size = 10
    sep = "\n---\n"
    for i in range(0, len(texts), chunk_size):
        chunk = texts[i : i + chunk_size]
        joined = sep.join(chunk)
        res = _gtx_translate(joined)
        if res:
            parts = [p.strip() for p in re.split(r"\s*-{3,}\s*", res)]
            if len(parts) == len(chunk) and any(_has_devanagari(p) for p in parts):
                out.extend(parts)
                continue
        # Fallback one-by-one for this chunk
        for t in chunk:
            single = _gtx_translate(t)
            if single:
                out.append(single)
            else:
                try:
                    from deep_translator import MyMemoryTranslator
                    out.append(MyMemoryTranslator(source="en-GB", target="hi-IN").translate(t) or t)
                except Exception:
                    out.append(t)
    return out


def build_conclusion(item: dict) -> Tuple[str, str]:
    """Returns (conclusion_hi, conclusion_en) explaining typical market impact (rule-based, non-advisory)."""
    cat = item.get("category", "MACRO")
    combined = f"{item.get('title_en', '')} {item.get('summary_en', '')}".lower()

    if cat == "CORPORATE_ACTION":
        if "buyback" in combined or "buy-back" in combined or "buy back" in combined:
            return (
                "निष्कर्ष: शेयर बायबैक आमतौर पर पॉज़िटिव माना जाता है — शेयर में सपोर्ट या हल्की तेज़ी आ सकती है। बायबैक प्राइस और रिकॉर्ड डेट ज़रूर देखें।",
                "Conclusion: Buybacks are usually positive and may support the stock price. Check the buyback price and record date.",
            )
        if "demerger" in combined or "demerged" in combined or "spin-off" in combined or "spinoff" in combined:
            return (
                "निष्कर्ष: डीमर्जर में बड़ी हलचल हो सकती है — नई कंपनी का वैल्यूएशन और रिकॉर्ड डेट ध्यान से जाँचें, लिस्टिंग पर बड़ा गैप संभव है।",
                "Conclusion: Demergers can cause sharp moves. Check the valuation and record date carefully, as listing gaps are common.",
            )
        if "stock split" in combined or "share split" in combined or "sub-division" in combined or "split" in combined:
            return (
                "निष्कर्ष: स्टॉक स्प्लिट कंपनी की कुल वैल्यू नहीं बदलता, पर शेयर सस्ता दिखने से लिक्विडिटी बढ़ती है। रिकॉर्ड डेट के बाद भाव अनुपात में एडजस्ट होगा।",
                "Conclusion: A stock split does not change total value, though liquidity often rises. Price adjusts proportionally after the record date.",
            )
        if "bonus" in combined:
            return (
                "निष्कर्ष: बोनस इश्यू आमतौर पर पॉज़िटिव सेंटिमेंट लाता है और तेज़ी संभव है, पर रिकॉर्ड डेट के बाद शेयर का भाव अनुपात में कम होकर एडजस्ट होगा।",
                "Conclusion: Bonus issues usually lift sentiment, though the share price adjusts proportionally after the record date.",
            )
        if "rights issue" in combined:
            return (
                "निष्कर्ष: राइट्स इश्यू शॉर्ट टर्म में हल्का नेगेटिव या दबाव वाला हो सकता है क्योंकि शेयरों की संख्या बढ़ती है। इश्यू प्राइस ज़रूर जाँचें।",
                "Conclusion: Rights issues can pressure the stock short-term due to dilution. Check the issue price.",
            )
        if "delist" in combined:
            return (
                "निष्कर्ष: डीलिस्टिंग खबर में तेज़ उतार-चढ़ाव संभव है — फ्लोर प्राइस और ऑफर प्राइस पर ध्यान रखें।",
                "Conclusion: Delisting news can trigger sharp volatility. Watch the floor and offer prices.",
            )
        if "merger" in combined or "amalgamation" in combined:
            return (
                "निष्कर्ष: मर्जर में शेयर स्वैप रेशियो देखना ज़रूरी है — दोनों कंपनियों के शेयरों में उतार-चढ़ाव रह सकता है।",
                "Conclusion: In mergers, watch the share swap ratio closely; both stocks may see volatility.",
            )
        if "dividend" in combined or "ex-dividend" in combined:
            return (
                "निष्कर्ष: डिविडेंड हल्का पॉज़िटिव माना जाता है — एक्स-डेट पर भाव लगभग डिविडेंड जितना एडजस्ट होता है।",
                "Conclusion: Dividends are mildly positive; on the ex-date the price typically adjusts by the dividend amount.",
            )
        return (
            "निष्कर्ष: यह कॉर्पोरेट एक्शन है — रिकॉर्ड डेट और शर्तों की जाँच किए बिना कोई निर्णय न लें।",
            "Conclusion: This is a corporate action. Verify the record date and terms before taking action.",
        )

    if cat == "NEGATIVE":
        if any(k in combined for k in ("trump", "tariff", "sanction", "trade war", "war", "attack")):
            return (
                "निष्कर्ष: ग्लोबल या टैरिफ से जुड़ा नेगेटिव संकेत है — बाजार और एक्सपोर्ट सेक्टर में दबाव या गैप-डाउन आ सकता है। सावधानी रखें।",
                "Conclusion: Global or tariff-related negative cue. Markets and export-facing sectors may face pressure.",
            )
        return (
            "निष्कर्ष: यह नेगेटिव संकेत है — स्टॉक में शॉर्ट टर्म गिरावट या दबाव आ सकता है। सावधानी रखें और स्टॉप लॉस का ध्यान रखें।",
            "Conclusion: Negative cue — the stock may face short-term selling pressure. Stay cautious and respect stop-loss levels.",
        )

    if cat == "POSITIVE":
        if any(k in combined for k in ("order", "contract", "project")):
            return (
                "निष्कर्ष: नया ऑर्डर या प्रोजेक्ट कंपनी के लिए पॉज़िटिव है — शेयर में उछाल या मज़बूती आ सकती है। चार्ट और वॉल्यूम देखकर नज़र रखें।",
                "Conclusion: New order/project win is positive and may boost sentiment. Watch chart confirmation and volume.",
            )
        if "acquir" in combined or "acquisition" in combined:
            return (
                "निष्कर्ष: एक्विज़िशन आमतौर पर ग्रोथ के लिए पॉज़िटिव हो सकता है, पर डील प्राइस और कर्ज पर भी नज़र रखें।",
                "Conclusion: Acquisitions can be positive for growth, though watch deal valuation and debt impact.",
            )
        return (
            "निष्कर्ष: यह पॉज़िटिव संकेत है — शेयर में तेज़ी आ सकती है। कन्फर्मेशन के लिए चार्ट और वॉल्यूम देखें।",
            "Conclusion: Positive cue — the stock may see upward momentum. Confirm with price action and volume.",
        )

    if cat == "CRYPTO":
        return (
            "निष्कर्ष: क्रिप्टो का प्रमुख अपडेट है — बड़े मूव से रिस्क-ऑन या रिस्क-ऑफ सेंटिमेंट पर असर पड़ सकता है।",
            "Conclusion: Major crypto update — sharp moves can reflect broader risk-on or risk-off sentiment.",
        )
    if cat == "COMMODITY":
        return (
            "निष्कर्ष: कमोडिटी अपडेट — गोल्ड, सिल्वर, क्रूड या मेटल की चाल संबंधित सेक्टर (मेटल, पेंट, ऑयल) पर असर डाल सकती है।",
            "Conclusion: Commodity update — moves in gold, silver, crude, or metals can impact related stock sectors.",
        )
    return (
        "निष्कर्ष: सामान्य मार्केट अपडेट — इस पर नज़र रखें, सीधा बड़ा असर किसी बड़े बदलाव या आंकड़े पर निर्भर करेगा।",
        "Conclusion: General market update — direct impact depends on follow-through or major policy/data shifts.",
    )


def _smart_trim(text: str, max_len: int) -> str:
    s = re.sub(r"\s+", " ", (text or "")).strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len]
    # Prefer ending at a sentence boundary
    for sep in ("। ", ". ", "! ", "? "):
        idx = cut.rfind(sep)
        if idx >= max_len // 2:
            return cut[: idx + len(sep)].strip()
    # Fall back to word boundary
    sp = cut.rfind(" ")
    return (cut[:sp] if sp >= max_len // 2 else cut).strip()


def build_speech_script(item: dict) -> str:
    cat = item.get("category", "MACRO")
    sym = item.get("symbol", "")
    title_hi = item.get("title_hi") or item.get("title_en") or ""
    sum_hi = item.get("summary_hi") or ""
    is_urgent = bool(item.get("is_urgent"))
    conc_hi = item.get("conclusion_hi") or build_conclusion(item)[0]

    if cat == "CORPORATE_ACTION":
        prefix = f"ध्यान दें! कॉर्पोरेट एक्शन अलर्ट! {sym + ' के लिए ' if sym else ''}"
    elif cat == "NEGATIVE" and is_urgent:
        prefix = f"सावधान! बड़ी बुरी खबर अलर्ट! {sym + ' के लिए ' if sym else ''}"
    elif cat == "NEGATIVE":
        prefix = f"नेगेटिव खबर। {sym + ' — ' if sym else ''}"
    elif cat == "POSITIVE":
        prefix = f"पॉज़िटिव खबर। {sym + ' — ' if sym else ''}"
    elif cat == "CRYPTO":
        prefix = "क्रिप्टो बड़ी खबर। "
    elif cat == "COMMODITY":
        prefix = "कमोडिटी अपडेट। "
    else:
        prefix = "मार्केट अपडेट। "

    body = title_hi.strip()
    if sum_hi and sum_hi.strip().lower()[:25] != title_hi.strip().lower()[:25]:
        body = f"{body}. {_smart_trim(sum_hi, 380)}"
    return _smart_trim(f"{prefix}{body}. {conc_hi}", 950)


def build_speech_script_en(item: dict) -> str:
    cat = item.get("category", "MACRO")
    sym = item.get("symbol", "")
    title_en = item.get("title_en") or ""
    sum_en = item.get("summary_en") or ""
    is_urgent = bool(item.get("is_urgent"))
    conc_en = item.get("conclusion_en") or build_conclusion(item)[1]

    if cat == "CORPORATE_ACTION":
        prefix = f"Attention! Corporate Action Alert! {sym + ': ' if sym else ''}"
    elif cat == "NEGATIVE" and is_urgent:
        prefix = f"Warning! Urgent negative alert! {sym + ': ' if sym else ''}"
    elif cat == "NEGATIVE":
        prefix = f"Negative news. {sym + ': ' if sym else ''}"
    elif cat == "POSITIVE":
        prefix = f"Positive news. {sym + ': ' if sym else ''}"
    elif cat == "CRYPTO":
        prefix = "Major crypto update. "
    elif cat == "COMMODITY":
        prefix = "Commodity update. "
    else:
        prefix = "Market update. "

    body = title_en.strip()
    if sum_en and sum_en.strip().lower()[:25] != title_en.strip().lower()[:25]:
        body = f"{body}. {_smart_trim(sum_en, 380)}"
    return _smart_trim(f"{prefix}{body}. {conc_en}", 950)


async def _synth_one_mp3(text: str, voice: str, out_path: str) -> bool:
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=voice, rate="-8%")
    await comm.save(out_path)
    return os.path.exists(out_path) and os.path.getsize(out_path) > 500


def ensure_audio_mp3(item: dict, lang: str = "hi") -> Optional[str]:
    """Generates and caches Swara (Hindi) or Neerja (English) Neural MP3 for one news item."""
    ensure_dirs()
    iid = str(item.get("id", "")).strip()
    lang_norm = "en" if str(lang).lower().startswith("en") else "hi"
    if not iid:
        return None
    out_path = os.path.join(AUDIO_DIR, f"{iid}_{lang_norm}.mp3")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
        return f"audio/{iid}_{lang_norm}.mp3"
    if lang_norm == "en":
        script = item.get("speech_en") or build_speech_script_en(item)
        voice = VOICE_EN
    else:
        script = item.get("speech_hi") or build_speech_script(item)
        voice = VOICE_HI
    try:
        asyncio.run(_synth_one_mp3(script, voice, out_path))
        if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
            return f"audio/{iid}_{lang_norm}.mp3"
    except Exception:
        pass
    return None


def _cleanup_old_audio(valid_ids: set) -> None:
    if not os.path.isdir(AUDIO_DIR):
        return
    for fn in os.listdir(AUDIO_DIR):
        if not fn.endswith(".mp3"):
            continue
        stem = fn[:-4]
        base_id = stem.rsplit("_", 1)[0] if stem.endswith(("_hi", "_en")) else stem
        if base_id not in valid_ids:
            try:
                os.remove(os.path.join(AUDIO_DIR, fn))
            except OSError:
                pass


def _show_windows_toast(title: str, message: str) -> None:
    """Non-blocking Windows tray balloon alert for urgent breaking news during market hours."""
    try:
        safe_t = title.replace("'", "''")[:60]
        safe_m = message.replace("'", "''")[:200]
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$n = New-Object System.Windows.Forms.NotifyIcon; "
            "$n.Icon = [System.Drawing.SystemIcons]::Warning; "
            "$n.Visible = $true; "
            f"$n.ShowBalloonTip(8000, '{safe_t}', '{safe_m}', [System.Windows.Forms.ToolTipIcon]::Warning); "
            "Start-Sleep -Seconds 9; $n.Dispose()"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


def _last_market_close_ts(now_dt: datetime.datetime) -> float:
    """Returns epoch timestamp of the most recent NSE trading session close (15:30 IST)."""
    d = now_dt.date()
    close_today = datetime.datetime.combine(d, datetime.time(15, 30), tzinfo=IST_TZ)
    if d.weekday() < 5 and now_dt > close_today:
        return close_today.timestamp()
    prev = d - datetime.timedelta(days=1)
    while prev.weekday() >= 5:
        prev -= datetime.timedelta(days=1)
    return datetime.datetime.combine(prev, datetime.time(15, 30), tzinfo=IST_TZ).timestamp()


def _render_dashboard(items: List[dict], updated_dt: datetime.datetime, last_close_ts: float, new_count: int) -> None:
    payload_rows = []
    for it in items:
        iid = it["id"]
        audio_hi = f"audio/{iid}_hi.mp3" if os.path.exists(os.path.join(AUDIO_DIR, f"{iid}_hi.mp3")) else ""
        audio_en = f"audio/{iid}_en.mp3" if os.path.exists(os.path.join(AUDIO_DIR, f"{iid}_en.mp3")) else ""
        payload_rows.append(
            {
                "id": iid,
                "category": it.get("category", "MACRO"),
                "is_urgent": bool(it.get("is_urgent")),
                "tags": it.get("tags", []),
                "symbol": it.get("symbol", ""),
                "title_en": it.get("title_en", ""),
                "summary_en": it.get("summary_en", ""),
                "title_hi": it.get("title_hi", it.get("title_en", "")),
                "summary_hi": it.get("summary_hi", ""),
                "conclusion_hi": it.get("conclusion_hi", ""),
                "conclusion_en": it.get("conclusion_en", ""),
                "speech_hi": it.get("speech_hi", ""),
                "speech_en": it.get("speech_en", ""),
                "source": it.get("source", ""),
                "link": it.get("link", ""),
                "pub_ts": float(it.get("pub_ts", 0)),
                "pub_display": it.get("pub_display", ""),
                "dhan_url": it.get("dhan_url", ""),
                "tv_url": it.get("tv_url", ""),
                "audio_hi": audio_hi,
                "audio_en": audio_en,
            }
        )

    html_tpl = """<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate" />
<meta http-equiv="Pragma" content="no-cache" />
<meta http-equiv="Expires" content="0" />
<title>News Market — Multi-Language (Hindi &amp; English)</title>
<style>
  :root {
    --bg:#060a14; --panel:#0d1424; --panel2:#111b30; --border:#1f2d47;
    --text:#e2e8f0; --muted:#94a3b8; --accent:#38bdf8;
    --pos:#22c55e; --neg:#ef4444; --corp:#f59e0b;
  }
  * { box-sizing:border-box; }
  body { margin:0; padding:14px; background:var(--bg); color:var(--text); font-family:"Segoe UI",Roboto,system-ui,sans-serif; }
  .wrap { max-width:1460px; margin:0 auto; }
  .topbar {
    display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:12px;
    background:linear-gradient(135deg,#0f172a,#101d38); border:1px solid var(--border);
    border-radius:14px; padding:14px 18px; margin-bottom:12px;
  }
  h1 { margin:0; font-size:20px; color:#f8fafc; display:flex; align-items:center; gap:8px; }
  .sub { margin-top:4px; font-size:12px; color:var(--muted); }
  .top-actions { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
  .btn {
    background:#131f36; color:#e2e8f0; border:1px solid #334155; padding:7px 12px;
    border-radius:9px; cursor:pointer; font-size:12px; font-weight:700; transition:all .15s;
  }
  .btn:hover { border-color:var(--accent); background:#192948; }
  .btn.active { background:var(--accent); color:#04101f; border-color:var(--accent); }
  .btn-play { background:#16a34a; border-color:#22c55e; color:#fff; }
  .btn-play:hover { background:#15803d; }
  .btn-refresh { background:#0284c7; border-color:#38bdf8; color:#fff; }
  .btn-corp { background:rgba(245,158,11,.18); border-color:#f59e0b; color:#fde68a; }
  .btn-neg { background:rgba(239,68,68,.18); border-color:#ef4444; color:#fecaca; }
  .btn-pos { background:rgba(34,197,94,.18); border-color:#22c55e; color:#bbf7d0; }
  .kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:10px; margin-bottom:12px; }
  .kpi {
    background:var(--panel); border:1px solid var(--border); border-radius:11px;
    padding:10px 14px; cursor:pointer;
  }
  .kpi.active { border-color:var(--accent); box-shadow:0 0 0 1px var(--accent); }
  .kpi-t { font-size:11px; font-weight:700; color:var(--muted); text-transform:uppercase; }
  .kpi-n { font-size:24px; font-weight:800; margin-top:3px; }
  .bar {
    display:flex; flex-wrap:wrap; gap:7px; align-items:center;
    background:var(--panel); border:1px solid var(--border); border-radius:11px;
    padding:10px 12px; margin-bottom:10px;
  }
  .player {
    position:sticky; top:8px; z-index:20;
    display:flex; flex-wrap:wrap; gap:8px; align-items:center; justify-content:space-between;
    background:#0c172c; border:1px solid #2563eb; border-radius:12px;
    padding:10px 14px; margin-bottom:12px; box-shadow:0 8px 28px rgba(0,0,0,.45);
  }
  .now-playing { flex:1; min-width:240px; font-size:13px; color:#f8fafc; }
  .now-playing small { display:block; color:var(--accent); font-size:11px; font-weight:700; margin-bottom:2px; }
  select, input[type="number"], input[type="search"] {
    background:#070c18; color:var(--text); border:1px solid #334155;
    border-radius:8px; padding:6px 9px; font-size:12px;
  }
  .alert-box {
    background:linear-gradient(90deg,rgba(245,158,11,.13),rgba(239,68,68,.10));
    border:1px solid rgba(245,158,11,.5); border-radius:12px; padding:12px; margin-bottom:12px;
  }
  .alert-box h2 { margin:0 0 8px; font-size:14px; color:#fde68a; }
  .card {
    display:flex; gap:12px; align-items:flex-start;
    background:var(--panel); border:1px solid var(--border); border-left:4px solid #334155;
    border-radius:11px; padding:12px 14px; margin-bottom:8px; transition:border-color .15s, background .15s;
  }
  .card.cat-CORPORATE_ACTION { border-left-color:var(--corp); background:#14121b; }
  .card.cat-NEGATIVE { border-left-color:var(--neg); }
  .card.cat-POSITIVE { border-left-color:var(--pos); }
  .card.cat-MACRO { border-left-color:var(--accent); }
  .card.cat-CRYPTO { border-left-color:#a855f7; background:#120f1f; }
  .card.cat-COMMODITY { border-left-color:#eab308; background:#17150c; }
  .card.cat-INDEX { border-left-color:#06b6d4; background:#0b1a20; }
  .card.cat-FNO { border-left-color:#f97316; background:#1c120b; }
  .card.heard { opacity:.52; }
  .card.playing { border-color:#38bdf8; box-shadow:0 0 0 1px #38bdf8; opacity:1 !important; background:#11223d; }
  .chk { width:18px; height:18px; margin-top:3px; cursor:pointer; accent-color:#38bdf8; flex-shrink:0; }
  .cbody { flex:1; min-width:0; }
  .meta { display:flex; flex-wrap:wrap; gap:6px; align-items:center; margin-bottom:5px; font-size:11px; }
  .badge { padding:2px 8px; border-radius:999px; font-size:10px; font-weight:800; }
  .b-CORPORATE_ACTION { background:rgba(245,158,11,.22); color:#fde68a; border:1px solid #f59e0b; }
  .b-NEGATIVE { background:rgba(239,68,68,.20); color:#fca5a5; border:1px solid #ef4444; }
  .b-POSITIVE { background:rgba(34,197,94,.20); color:#86efac; border:1px solid #22c55e; }
  .b-MACRO { background:rgba(56,189,248,.16); color:#7dd3fc; border:1px solid #38bdf8; }
  .b-CRYPTO { background:rgba(168,85,247,.20); color:#e9d5ff; border:1px solid #a855f7; }
  .b-COMMODITY { background:rgba(234,179,8,.20); color:#fef08a; border:1px solid #eab308; }
  .b-INDEX { background:rgba(6,182,212,.20); color:#a5f3fc; border:1px solid #06b6d4; }
  .b-FNO { background:rgba(249,115,22,.20); color:#fed7aa; border:1px solid #f97316; }
  .b-sym { background:#1e1b4b; color:#c7d2fe; border:1px solid #4f46e5; }
  .b-urgent { background:#dc2626; color:#fff; }
  .b-heard { background:#1e293b; color:#94a3b8; }
  .b-tag { background:#0f172a; color:#cbd5e1; border:1px solid #334155; }
  .hi-title { font-size:15px; font-weight:700; color:#f8fafc; line-height:1.45; }
  .hi-sum { font-size:12.5px; color:#cbd5e1; margin-top:3px; line-height:1.45; }
  .en-title { font-size:11.5px; color:var(--muted); margin-top:4px; }
  .cactions { display:flex; flex-direction:column; gap:6px; align-items:flex-end; flex-shrink:0; }
  .link-btn {
    text-decoration:none; color:#7dd3fc; border:1px solid #334155; background:#091122;
    padding:3px 8px; border-radius:6px; font-size:11px; font-weight:700;
  }
  .empty { text-align:center; padding:36px; color:var(--muted); }
  #toast { font-size:12px; color:#86efac; font-weight:700; }
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div>
      <h1>🎙️ News Market <span style="font-size:12px;color:#38bdf8;font-weight:600">• Hindi (Swara) &amp; English (Neerja)</span></h1>
      <div class="sub">
        अपडेटेड: <strong>__UPDATED_AT__</strong> | कुल खबरें: <strong>__TOTAL_COUNT__</strong> |
        नए आइटम: <strong>__NEW_COUNT__</strong> | स्रोत: Moneycontrol, ET, LiveMint, BS, CNBC-TV18 + Corp Actions &amp; Global/Trump
      </div>
    </div>
    <div class="top-actions">
      <button class="btn active" id="lang-hi" onclick="setLang('hi')">🇮🇳 हिंदी (Swara)</button>
      <button class="btn" id="lang-en" onclick="setLang('en')">🇬🇧 English (Neerja)</button>
      <button class="btn btn-refresh" id="refreshBtn" onclick="liveRefresh(false)">🔄 अभी ताज़ा न्यूज़ लाओ</button>
      <button class="btn btn-play" onclick="liveRefresh(true)">⚡ Refresh &amp; Play</button>
      <button class="btn" onclick="autoClearCaches(true)" title="Clear old browser cache &amp; reload fresh">🧹 Clear Cache</button>
      <span id="toast"></span>
    </div>
  </div>

  <div class="player">
    <div class="now-playing">
      <small id="npStatus">READY • SWARA HINDI VOICE</small>
      <span id="npText">सुनने के लिए किसी भी प्ले बटन को दबाएँ — जो खबर सुनी जाएगी, वह अपने आप Heard मार्क होकर अगली बार रिपीट नहीं होगी।</span>
    </div>
    <button class="btn btn-play" onclick="playMode('ALL')">▶ All News (लगातार)</button>
    <button class="btn" style="border-color:#6366f1;color:#c7d2fe" onclick="playMode('STOCKS')">📊 Stocks (NSE)</button>
    <button class="btn" onclick="playMode('UNHEARD')">🆕 सिर्फ अनसुनी</button>
    <button class="btn" onclick="playMode('TICKED')">☑ चुनी हुई</button>
    <button class="btn btn-corp" onclick="playMode('CORPORATE_ACTION')">⚠ Corp Actions</button>
    <button class="btn btn-neg" onclick="playMode('NEGATIVE')">🔴 Negative</button>
    <button class="btn btn-pos" onclick="playMode('POSITIVE')">🟢 Positive</button>
    <button class="btn" style="border-color:#a855f7;color:#e9d5ff" onclick="playMode('CRYPTO')">₿ Crypto</button>
    <button class="btn" style="border-color:#eab308;color:#fef08a" onclick="playMode('COMMODITY')">🟡 Commodities</button>
    <button class="btn" style="border-color:#06b6d4;color:#a5f3fc" onclick="playMode('INDEX')">📈 Index</button>
    <button class="btn" style="border-color:#f97316;color:#fed7aa" onclick="playMode('FNO')">🔥 F&O Setups</button>
    <button class="btn" onclick="playPrev()">⏮ Prev</button>
    <button class="btn" onclick="repeatCurrent()">🔁 Repeat</button>
    <button class="btn" onclick="togglePause()" id="pauseBtn">⏸ Pause</button>
    <button class="btn" onclick="playNext()">⏭ Next</button>
    <button class="btn" onclick="stopAudio()">⏹ Stop</button>
    <select id="speedSel" onchange="applySpeed()" title="आवाज़ की गति (Voice Speed)">
      <option value="0.75">0.75x (धीमी)</option>
      <option value="0.85">0.85x</option>
      <option value="0.95">0.95x</option>
      <option value="1" selected>1.0x (Normal)</option>
      <option value="1.1">1.1x</option>
      <option value="1.25">1.25x</option>
    </select>
  </div>

  <div class="kpis">
    <div class="kpi active" id="kpi-ALL" onclick="setCat('ALL')"><div class="kpi-t">सभी खबरें</div><div class="kpi-n" id="kn-ALL">0</div></div>
    <div class="kpi" id="kpi-STOCKS" onclick="setCat('STOCKS')"><div class="kpi-t">📊 Stocks Only (NSE)</div><div class="kpi-n" id="kn-STK" style="color:#a5b4fc">0</div></div>
    <div class="kpi" id="kpi-CORPORATE_ACTION" onclick="setCat('CORPORATE_ACTION')"><div class="kpi-t">⚠ Split / Demerger / CA</div><div class="kpi-n" id="kn-CORP" style="color:#fbbf24">0</div></div>
    <div class="kpi" id="kpi-NEGATIVE" onclick="setCat('NEGATIVE')"><div class="kpi-t">🔴 Negative / Dispute</div><div class="kpi-n" id="kn-NEG" style="color:#f87171">0</div></div>
    <div class="kpi" id="kpi-POSITIVE" onclick="setCat('POSITIVE')"><div class="kpi-t">🟢 Positive / Orders</div><div class="kpi-n" id="kn-POS" style="color:#4ade80">0</div></div>
    <div class="kpi" id="kpi-MACRO" onclick="setCat('MACRO')"><div class="kpi-t">⚪ Global / Macro</div><div class="kpi-n" id="kn-MAC" style="color:#38bdf8">0</div></div>
    <div class="kpi" id="kpi-COMMODITY" onclick="setCat('COMMODITY')"><div class="kpi-t">🟡 Commodities (अलग)</div><div class="kpi-n" id="kn-COM" style="color:#facc15">0</div></div>
    <div class="kpi" id="kpi-CRYPTO" onclick="setCat('CRYPTO')"><div class="kpi-t">₿ Crypto Major (अलग)</div><div class="kpi-n" id="kn-CRY" style="color:#c084fc">0</div></div>
    <div class="kpi" id="kpi-INDEX" onclick="setCat('INDEX')"><div class="kpi-t">📈 Index (Nifty/BN)</div><div class="kpi-n" id="kn-IDX" style="color:#22d3ee">0</div></div>
    <div class="kpi" id="kpi-FNO" onclick="setCat('FNO')"><div class="kpi-t">🔥 F&O Setups</div><div class="kpi-n" id="kn-FNO" style="color:#fb923c">0</div></div>
    <div class="kpi" id="kpi-UNHEARD" onclick="toggleUnheardOnly()"><div class="kpi-t">🆕 अनसुनी (Unheard)</div><div class="kpi-n" id="kn-UNH" style="color:#e879f9">0</div></div>
  </div>

  <div class="bar">
    <span style="font-size:11px;color:#94a3b8;font-weight:700">TIME:</span>
    <button class="btn" id="tm-0.25" onclick="setTime(0.25)">15 मिनट</button>
    <button class="btn" id="tm-1" onclick="setTime(1)">1 घंटा</button>
    <button class="btn" id="tm-3" onclick="setTime(3)">3 घंटे</button>
    <button class="btn" id="tm-5" onclick="setTime(5)">5 घंटे</button>
    <button class="btn active" id="tm-SESSION" onclick="setTime('SESSION')">पिछले सेशन से (3:30 PM)</button>
    <button class="btn" id="tm-24" onclick="setTime(24)">24 घंटे</button>
    <button class="btn" id="tm-ALL" onclick="setTime('ALL')">सभी</button>
    <input type="number" id="customHrs" min="1" max="168" placeholder="Hrs" style="width:66px" onchange="if(this.value)setTime(Number(this.value))" />
    <span style="width:1px;height:20px;background:#334155;margin:0 4px"></span>
    <button class="btn" id="unhBtn" onclick="toggleUnheardOnly()">सिर्फ अनसुनी दिखाएँ</button>
    <button class="btn" onclick="selectAllVisible(true)">☑ सब चुनें</button>
    <button class="btn" onclick="selectAllVisible(false)">☐ अनटिक करें</button>
    <button class="btn" onclick="resetHeard()">↺ Heard रीसेट</button>
    <input type="search" id="searchBox" placeholder="Stock / Trump / Split खोजें..." oninput="render()" style="min-width:210px;margin-left:auto" />
  </div>

  <div id="stockChipsBar" style="display:none;flex-wrap:wrap;gap:6px;align-items:center;padding:10px 12px;border-radius:11px;margin-bottom:10px;border:1px solid #312e81;background:#0e1227"></div>

  <div id="urgentBox" class="alert-box" style="display:none">
    <h2>⚠ तुरंत ध्यान दें — Urgent Corporate Action / बड़ी Negative / Trump-Global अलर्ट</h2>
    <div id="urgentList"></div>
  </div>

  <div id="sectionBanner" style="display:none;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:10px 14px;border-radius:11px;margin-bottom:10px;border:1px solid #334155;background:#101a2e">
    <div id="sectionBannerText" style="font-size:15px;font-weight:800;color:#f8fafc"></div>
    <button class="btn" onclick="setCat('ALL')">← सभी Stock News पर वापस जाएँ</button>
  </div>

  <div id="newsList"></div>
</div>

<audio id="audioPlayer" preload="auto" playsinline></audio>
<script>
const ROWS = __ROWS_JSON__;
const LAST_CLOSE_TS = __LAST_CLOSE_TS__;
const TODAY_ISO = '__TODAY_ISO__';
const BUILD_VER = '__BUILD_VER__';
const HEARD_KEY = 'lmn_heard_' + TODAY_ISO;
const LANG_KEY = 'lmn_lang_v1';
const VER_KEY = 'lmn_build_ver';
const IS_MOBILE = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '');

// Auto-clear previous days' Heard memory & stale browser caches automatically
function autoClearCaches(manual=false) {
  try {
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const k = localStorage.key(i);
      if (!k) continue;
      if (k.startsWith('lmn_heard_') && k !== HEARD_KEY) {
        localStorage.removeItem(k);
      } else if (manual && k === HEARD_KEY) {
        localStorage.removeItem(k);
      }
    }
  } catch (e) {}

  const tasks = [];
  if ('caches' in window && window.caches && window.caches.keys) {
    tasks.push(
      window.caches.keys().then(keys => Promise.all(keys.map(k => window.caches.delete(k)))).catch(() => {})
    );
  }
  if ('serviceWorker' in navigator && navigator.serviceWorker.getRegistrations) {
    tasks.push(
      navigator.serviceWorker.getRegistrations().then(regs => Promise.all(regs.map(r => r.unregister()))).catch(() => {})
    );
  }
  try { localStorage.setItem(VER_KEY, BUILD_VER); } catch (e) {}
  if (manual) {
    const toast = document.getElementById('toast');
    if (toast) toast.textContent = '🧹 Cache साफ़ हो रहा है...';
    Promise.all(tasks).finally(() => {
      try { sessionStorage.clear(); } catch (e) {}
      const cleanUrl = location.pathname + '?v=' + Date.now();
      location.replace(cleanUrl);
    });
  }
}
(function initAutoCacheCleanup() {
  let prevVer = '';
  try { prevVer = localStorage.getItem(VER_KEY) || ''; } catch (e) {}
  // Always remove old days' localStorage keys + clear CacheStorage when build version changes
  for (let i = localStorage.length - 1; i >= 0; i--) {
    const k = localStorage.key(i);
    if (k && k.startsWith('lmn_heard_') && k !== HEARD_KEY) {
      localStorage.removeItem(k);
    }
  }
  if (prevVer !== BUILD_VER) {
    autoClearCaches(false);
  }
})();

let activeLang = localStorage.getItem(LANG_KEY) || 'hi';
let heard = new Set(JSON.parse(localStorage.getItem(HEARD_KEY) || '[]'));
let ticked = new Set();
// Pre-tick only unheard items initially
ROWS.forEach(r => { if (!heard.has(r.id)) ticked.add(r.id); });

let activeCat = 'ALL';
let activeStock = '';
let activeTime = 'SESSION';
let unheardOnly = false;
let queue = [];
let queueIdx = -1;
let currentId = null;
let isPaused = false;
let userStopped = false;
let activeBackend = null; // 'audio' | 'speech' | null
let playSeq = 0;
let watchdogTimer = null;
let fallbackTimer = null;
let chunkResumeState = null; // remembers remaining speechSynthesis chunks on pause
let lastAudioTime = 0;
let lastAudioProgressAt = 0;
let wakeLock = null;
window.__activeUtter = null; // keep strong reference so mobile GC never kills mid-speech

const audioEl = document.getElementById('audioPlayer');
audioEl.preservesPitch = true;

function clearTimers() {
  if (watchdogTimer) { clearTimeout(watchdogTimer); watchdogTimer = null; }
  if (fallbackTimer) { clearInterval(fallbackTimer); fallbackTimer = null; }
}

async function acquireWakeLock() {
  if (!('wakeLock' in navigator) || wakeLock) return;
  try {
    wakeLock = await navigator.wakeLock.request('screen');
    wakeLock.addEventListener('release', () => { wakeLock = null; });
  } catch (e) {}
}
function releaseWakeLock() {
  if (wakeLock) {
    try { wakeLock.release(); } catch (e) {}
    wakeLock = null;
  }
}
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && currentId && !isPaused && !userStopped) {
    acquireWakeLock();
    // If browser paused speechSynthesis when tab was backgrounded, nudge current chunk if stuck
    if (activeBackend === 'speech' && 'speechSynthesis' in window && !window.speechSynthesis.speaking && chunkResumeState) {
      speakChunkQueue(chunkResumeState.item, chunkResumeState.chunks, chunkResumeState.idx, playSeq);
    }
  }
});

function updateMediaSession(item) {
  if (!('mediaSession' in navigator) || !item) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: activeLang === 'en' ? (item.title_en || 'Market News') : (item.title_hi || item.title_en || 'Market News'),
      artist: 'News Market • ' + (activeLang === 'en' ? 'Neerja (EN)' : 'Swara (HI)'),
      album: (item.symbol || item.category || 'NSE') + ' • ' + (item.pub_display || ''),
    });
    navigator.mediaSession.playbackState = isPaused ? 'paused' : 'playing';
    navigator.mediaSession.setActionHandler('play', () => { if (isPaused) togglePause(); });
    navigator.mediaSession.setActionHandler('pause', () => { if (!isPaused) togglePause(); });
    navigator.mediaSession.setActionHandler('previoustrack', () => playPrev());
    navigator.mediaSession.setActionHandler('nexttrack', () => playNext());
    navigator.mediaSession.setActionHandler('stop', () => stopAudio());
  } catch (e) {}
}

function splitSpeechChunks(text, maxLen=120) {
  const clean = String(text || '').replace(/\\s+/g, ' ').trim();
  if (!clean) return [];
  // Split at sentence endings (Devanagari danda, period, exclamation, question, semicolon)
  const sentences = clean.match(/[^।.!?;]+[।.!?;]*/g) || [clean];
  const chunks = [];
  for (const raw of sentences) {
    let s = raw.trim();
    if (!s) continue;
    while (s.length > maxLen) {
      let cut = -1;
      for (const sep of [', ', ' — ', ' - ', ' ']) {
        const idx = s.lastIndexOf(sep, maxLen);
        if (idx >= Math.floor(maxLen * 0.45)) { cut = idx + sep.length; break; }
      }
      if (cut <= 0) cut = maxLen;
      chunks.push(s.slice(0, cut).trim());
      s = s.slice(cut).trim();
    }
    if (s) {
      if (chunks.length && (chunks[chunks.length - 1].length + 1 + s.length) <= maxLen) {
        chunks[chunks.length - 1] += ' ' + s;
      } else {
        chunks.push(s);
      }
    }
  }
  return chunks.filter(Boolean);
}

function pickVoice(langCode) {
  try {
    const voices = window.speechSynthesis.getVoices() || [];
    const target = langCode === 'en' ? 'en-in' : 'hi-in';
    const pref = voices.find(v => (v.lang || '').toLowerCase() === target && /natural|google|swara|neerja|india/i.test(v.name));
    if (pref) return pref;
    const exact = voices.find(v => (v.lang || '').toLowerCase() === target);
    if (exact) return exact;
    const prefix = langCode === 'en' ? 'en' : 'hi';
    return voices.find(v => (v.lang || '').toLowerCase().startsWith(prefix)) || null;
  } catch (e) { return null; }
}
if ('speechSynthesis' in window && window.speechSynthesis.onvoiceschanged !== undefined) {
  window.speechSynthesis.onvoiceschanged = () => { try { window.speechSynthesis.getVoices(); } catch (e) {} };
}

function withCacheBust(url, extra='') {
  if (!url) return '';
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}v=${encodeURIComponent(BUILD_VER)}${extra ? '&' + extra : ''}`;
}

function setLang(l) {
  activeLang = l === 'en' ? 'en' : 'hi';
  localStorage.setItem(LANG_KEY, activeLang);
  document.getElementById('lang-hi').classList.toggle('active', activeLang === 'hi');
  document.getElementById('lang-en').classList.toggle('active', activeLang === 'en');
  document.getElementById('npStatus').textContent = activeLang === 'en' ? 'READY • ENGLISH (NEERJA)' : 'READY • HINDI (SWARA)';
  render();
}

function saveHeard() {
  localStorage.setItem(HEARD_KEY, JSON.stringify([...heard].slice(-1200)));
}
function setCat(c, fromPlayMode=false) {
  const catChanged = (activeCat !== c);
  activeCat = c;
  if (catChanged) activeStock = '';
  // When opening a dedicated section (Stocks, Negative, Positive, Corp Action, Crypto, Commodity),
  // show the COMPLETE section list so no items are hidden by 'unheardOnly'.
  if (c !== 'ALL' && unheardOnly) {
    unheardOnly = false;
    document.getElementById('unhBtn').classList.remove('active');
    document.getElementById('kpi-UNHEARD').classList.remove('active');
  }
  ['ALL','STOCKS','CORPORATE_ACTION','NEGATIVE','POSITIVE','MACRO','COMMODITY','CRYPTO','INDEX','FNO'].forEach(k => {
    const el = document.getElementById('kpi-'+k);
    if (el) el.classList.toggle('active', k === c);
  });
  // If user manually switches category while another category is playing, stop old queue immediately
  if (catChanged && !fromPlayMode && currentId) {
    stopAudio();
  }
  render();
  if (c !== 'ALL') {
    const sb = document.getElementById('sectionBanner');
    if (sb) sb.scrollIntoView({behavior:'smooth', block:'start'});
  }
}
function pickStock(sym) {
  activeStock = (activeStock === sym) ? '' : sym;
  if (activeStock && activeCat === 'ALL') {
    activeCat = 'STOCKS';
    ['ALL','STOCKS','CORPORATE_ACTION','NEGATIVE','POSITIVE','MACRO','COMMODITY','CRYPTO','INDEX','FNO'].forEach(k => {
      const el = document.getElementById('kpi-'+k);
      if (el) el.classList.toggle('active', k === 'STOCKS');
    });
  }
  render();
}
function setTime(t) {
  activeTime = t;
  ['0.25','1','3','5','SESSION','24','ALL'].forEach(k => {
    const el = document.getElementById('tm-'+k);
    if (el) el.classList.toggle('active', String(k) === String(t));
  });
  render();
}
function toggleUnheardOnly() {
  unheardOnly = !unheardOnly;
  document.getElementById('unhBtn').classList.toggle('active', unheardOnly);
  document.getElementById('kpi-UNHEARD').classList.toggle('active', unheardOnly);
  render();
}
function toggleTick(id, checked) {
  if (checked) ticked.add(id); else ticked.delete(id);
}
function selectAllVisible(flag) {
  getFiltered().forEach(r => { if (flag) ticked.add(r.id); else ticked.delete(r.id); });
  render();
}
function markHeard(id) {
  heard.add(id);
  ticked.delete(id);
  saveHeard();
  updateCardStates();
}
function resetHeard() {
  if (!confirm('सभी Heard (सुनी हुई) खबरों का रिकॉर्ड रीसेट करें?')) return;
  heard.clear();
  saveHeard();
  ROWS.forEach(r => ticked.add(r.id));
  render();
}

function passesTime(r) {
  if (activeTime === 'ALL') return true;
  if (activeTime === 'SESSION') return r.pub_ts >= LAST_CLOSE_TS;
  const hrs = Number(activeTime);
  if (!isNaN(hrs) && hrs > 0) return r.pub_ts >= (Date.now()/1000 - hrs * 3600);
  return true;
}
function getFiltered(ignoreCat=false) {
  const q = (document.getElementById('searchBox').value || '').trim().toLowerCase();
  return ROWS.filter(r => {
    if (!passesTime(r)) return false;
    if (!ignoreCat) {
      if (activeCat === 'ALL') {
        // Keep Crypto & Commodities in their own separate tabs so they never disturb stock news
        if (r.category === 'CRYPTO' || r.category === 'COMMODITY') return false;
      } else if (activeCat === 'STOCKS') {
        if (!r.symbol || r.category === 'CRYPTO' || r.category === 'COMMODITY') return false;
      } else if (r.category !== activeCat) {
        return false;
      }
    }
    if (!ignoreCat && activeStock && r.symbol !== activeStock) return false;
    if (unheardOnly && heard.has(r.id)) return false;
    if (q) {
      const hay = `${r.title_en} ${r.title_hi} ${r.summary_hi} ${r.symbol} ${(r.tags||[]).join(' ')} ${r.source}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function cardHtml(r, idPrefix='card-') {
  const isHeard = heard.has(r.id);
  const isChk = ticked.has(r.id);
  const isPlay = currentId === r.id;
  const catLabel = r.category === 'CORPORATE_ACTION' ? '⚠ CORP ACTION' :
                   r.category === 'NEGATIVE' ? '🔴 NEGATIVE' :
                   r.category === 'POSITIVE' ? '🟢 POSITIVE' :
                   r.category === 'CRYPTO' ? '₿ CRYPTO' :
                   r.category === 'INDEX' ? '📈 INDEX' :
                   r.category === 'FNO' ? '🔥 F&O' :
                   r.category === 'COMMODITY' ? '🟡 COMMODITY' : '⚪ MACRO';
  const tags = (r.tags||[]).map(t => `<span class="badge b-tag">${esc(t)}</span>`).join('');
  const symB = r.symbol ? `<span class="badge b-sym">${esc(r.symbol)}</span>` : '';
  const urgB = r.is_urgent ? `<span class="badge b-urgent">URGENT</span>` : '';
  const hrdB = isHeard ? `<span class="badge b-heard">✓ Heard</span>` : '';
  const links = [];
  if (r.dhan_url) links.push(`<a class="link-btn" href="${esc(r.dhan_url)}" target="_blank" rel="noopener">Dhan</a>`);
  if (r.tv_url) links.push(`<a class="link-btn" href="${esc(r.tv_url)}" target="_blank" rel="noopener">TV</a>`);
  if (r.symbol) links.push(`<a class="link-btn" href="https://zerodha.com/markets/stocks/NSE/${encodeURIComponent(r.symbol)}/" target="_blank" rel="noopener" title="Zerodha Markets (Tijori): Splits, Bonus, Dividends &amp; News" style="color:#fcd34d;border-color:#d97706;background:#3b2506;">Tijori</a>`);
  if (r.link) links.push(`<a class="link-btn" href="${esc(r.link)}" target="_blank" rel="noopener">पढ़ें</a>`);
  return `<div class="card cat-${r.category} ${isHeard?'heard':''} ${isPlay?'playing':''}" id="${idPrefix}${r.id}">
    <input type="checkbox" class="chk" ${isChk?'checked':''} onchange="toggleTick('${r.id}', this.checked)" title="चुनें / अनटिक करें" />
    <div class="cbody">
      <div class="meta">
        <span class="badge b-${r.category}">${catLabel}</span>
        ${urgB}${symB}${tags}${hrdB}
        <span style="color:#94a3b8">${esc(r.pub_display)} • ${esc(r.source)}</span>
      </div>
      <div class="hi-title">${esc(r.title_hi || r.title_en)}</div>
      ${r.summary_hi ? `<div class="hi-sum">${esc(r.summary_hi)}</div>` : ''}
      ${(r.conclusion_hi || r.conclusion_en) ? `<div style="margin-top:6px;padding:6px 9px;border-radius:7px;background:rgba(56,189,248,.10);border:1px solid rgba(56,189,248,.28);font-size:12px;color:#e0f2fe;font-weight:600">💡 ${esc(activeLang === 'en' ? (r.conclusion_en || r.conclusion_hi) : (r.conclusion_hi || r.conclusion_en))}</div>` : ''}
      <div class="en-title">${esc(r.title_en)}</div>
    </div>
    <div class="cactions">
      <button class="btn btn-play" style="padding:5px 10px" onclick="playSingle('${r.id}')">🔊 सुनें</button>
      <div style="display:flex;gap:4px">${links.join('')}</div>
    </div>
  </div>`;
}
function esc(s) {
  return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function updateCardStates() {
  const base = getFiltered(true);
  document.getElementById('kn-UNH').textContent = base.filter(r => !heard.has(r.id)).length;
  ROWS.forEach(r => {
    const el = document.getElementById('card-'+r.id);
    if (!el) return;
    el.classList.toggle('heard', heard.has(r.id));
    el.classList.toggle('playing', currentId === r.id);
    const cb = el.querySelector('.chk');
    if (cb) cb.checked = ticked.has(r.id);
  });
}
function render() {
  const base = getFiltered(true);
  const stockBase = base.filter(r => r.category !== 'CRYPTO' && r.category !== 'COMMODITY');
  const namedStocks = stockBase.filter(r => r.symbol);
  document.getElementById('kn-ALL').textContent = stockBase.length;
  document.getElementById('kn-STK').textContent = namedStocks.length;
  document.getElementById('kn-CORP').textContent = base.filter(r=>r.category==='CORPORATE_ACTION').length;
  document.getElementById('kn-NEG').textContent = base.filter(r=>r.category==='NEGATIVE').length;
  document.getElementById('kn-POS').textContent = base.filter(r=>r.category==='POSITIVE').length;
  document.getElementById('kn-MAC').textContent = base.filter(r=>r.category==='MACRO').length;
  document.getElementById('kn-COM').textContent = base.filter(r=>r.category==='COMMODITY').length;
  document.getElementById('kn-CRY').textContent = base.filter(r=>r.category==='CRYPTO').length;
  document.getElementById('kn-IDX').textContent = base.filter(r=>r.category==='INDEX').length;
  document.getElementById('kn-FNO').textContent = base.filter(r=>r.category==='FNO').length;
  document.getElementById('kn-UNH').textContent = stockBase.filter(r=>!heard.has(r.id)).length;

  // Render Stock Ticker Chips bar (click any stock to view ONLY its Good/Bad/CA news)
  const chipsBar = document.getElementById('stockChipsBar');
  if (namedStocks.length && (activeCat === 'STOCKS' || activeCat === 'ALL')) {
    const bySym = {};
    namedStocks.forEach(r => {
      if (!bySym[r.symbol]) bySym[r.symbol] = {sym: r.symbol, neg: 0, pos: 0, ca: 0, tot: 0};
      bySym[r.symbol].tot++;
      if (r.category === 'NEGATIVE') bySym[r.symbol].neg++;
      if (r.category === 'POSITIVE') bySym[r.symbol].pos++;
      if (r.category === 'CORPORATE_ACTION') bySym[r.symbol].ca++;
    });
    const sortedSyms = Object.values(bySym).sort((a,b) => (b.neg*3 + b.ca*2 + b.tot) - (a.neg*3 + a.ca*2 + a.tot));
    const chipsHtml = sortedSyms.slice(0, 35).map(s => {
      const dot = s.neg > 0 ? '🔴' : (s.ca > 0 ? '⚠' : (s.pos > 0 ? '🟢' : '⚪'));
      const bdr = s.neg > 0 ? '#ef4444' : (s.ca > 0 ? '#f59e0b' : (s.pos > 0 ? '#22c55e' : '#334155'));
      const act = activeStock === s.sym ? 'background:#312e81;color:#fff;' : '';
      return `<button class="btn" style="padding:4px 9px;font-size:11px;border-color:${bdr};${act}" onclick="pickStock('${esc(s.sym)}')">${dot} ${esc(s.sym)} (${s.tot})</button>`;
    }).join('');
    const clearBtn = activeStock ? `<button class="btn" style="padding:4px 9px;font-size:11px;background:#334155" onclick="pickStock('${esc(activeStock)}')">✕ Clear</button>` : '';
    chipsBar.style.display = 'flex';
    chipsBar.innerHTML = `<span style="font-size:11px;font-weight:800;color:#a5b4fc;margin-right:4px">📊 आज की स्टॉक न्यूज़:</span>${chipsHtml}${clearBtn}`;
  } else {
    chipsBar.style.display = 'none';
  }

  const urgentItems = base.filter(r => (r.category === 'CORPORATE_ACTION' || (r.category === 'NEGATIVE' && r.is_urgent)) && !heard.has(r.id)).slice(0, 6);
  const uBox = document.getElementById('urgentBox');
  if (urgentItems.length && activeCat === 'ALL') {
    uBox.style.display = 'block';
    document.getElementById('urgentList').innerHTML = urgentItems.map(r => cardHtml(r, 'urg-')).join('');
  } else {
    uBox.style.display = 'none';
  }

  const list = getFiltered(false);
  const sb = document.getElementById('sectionBanner');
  const sbt = document.getElementById('sectionBannerText');
  if (activeCat !== 'ALL') {
    const names = {
      STOCKS: activeStock ? `📊 ${activeStock} स्टॉक न्यूज़` : '📊 NSE STOCKS (Good / Bad / Corp Action) सेक्शन',
      NEGATIVE: '🔴 NEGATIVE / DISPUTE सेक्शन',
      POSITIVE: '🟢 POSITIVE / ORDERS सेक्शन',
      CORPORATE_ACTION: '⚠ CORPORATE ACTIONS (Split / Demerger / Bonus) सेक्शन',
      MACRO: '⚪ GLOBAL / MACRO सेक्शन',
      COMMODITY: '🟡 COMMODITIES (Gold / Silver / Crude / Metals) सेक्शन',
      CRYPTO: '₿ CRYPTO MAJOR सेक्शन',
    };
    const colors = {
      STOCKS: '#6366f1', NEGATIVE: '#ef4444', POSITIVE: '#22c55e', CORPORATE_ACTION: '#f59e0b',
      MACRO: '#38bdf8', COMMODITY: '#eab308', CRYPTO: '#a855f7',
    };
    sb.style.display = 'flex';
    sb.style.borderColor = colors[activeCat] || '#334155';
    sbt.textContent = `${names[activeCat] || activeCat} — कुल ${list.length} खबरें (सिर्फ यही सेक्शन दिख रहा है)`;
  } else {
    sb.style.display = 'none';
  }

  const el = document.getElementById('newsList');
  if (!list.length) {
    el.innerHTML = '<div class="empty">इस समय या फिल्टर के लिए कोई नई खबर नहीं मिली। ऊपर समय फिल्टर बदलें या "अभी ताज़ा न्यूज़ लाओ" दबाएँ।</div>';
    return;
  }
  el.innerHTML = list.map(r => cardHtml(r, 'card-')).join('');
}

function applySpeed() {
  audioEl.playbackRate = Number(document.getElementById('speedSel').value || 1.0);
  audioEl.preservesPitch = true;
}
function stopAudio() {
  userStopped = true;
  playSeq++;
  clearTimers();
  releaseWakeLock();
  chunkResumeState = null;
  window.__activeUtter = null;
  queue = []; queueIdx = -1; currentId = null; isPaused = false; activeBackend = null;
  audioEl.onended = null; audioEl.onerror = null; audioEl.ontimeupdate = null; audioEl.onstalled = null;
  try { audioEl.pause(); audioEl.currentTime = 0; audioEl.removeAttribute('src'); audioEl.load(); } catch (e) {}
  if ('speechSynthesis' in window) {
    try { window.speechSynthesis.cancel(); } catch (e) {}
    setTimeout(() => { try { window.speechSynthesis.cancel(); } catch (e) {} }, 80);
  }
  if ('mediaSession' in navigator) {
    try { navigator.mediaSession.playbackState = 'none'; } catch (e) {}
  }
  document.getElementById('npStatus').textContent = '⏹ STOPPED • ' + (activeLang === 'en' ? 'ENGLISH (NEERJA)' : 'HINDI (SWARA)');
  document.getElementById('pauseBtn').textContent = '⏸ Pause';
  updateCardStates();
}
function togglePause() {
  if (!currentId && !activeBackend) return;
  if (activeBackend === 'audio') {
    if (!audioEl.paused) {
      audioEl.pause();
      isPaused = true;
      clearTimers();
      releaseWakeLock();
      if ('mediaSession' in navigator) try { navigator.mediaSession.playbackState = 'paused'; } catch (e) {}
      document.getElementById('pauseBtn').textContent = '▶ Resume';
      document.getElementById('npStatus').textContent = `⏸ PAUSED (${queueIdx+1}/${queue.length})`;
    } else {
      isPaused = false;
      userStopped = false;
      applySpeed();
      acquireWakeLock();
      lastAudioProgressAt = Date.now();
      audioEl.play().catch(()=>{});
      if ('mediaSession' in navigator) try { navigator.mediaSession.playbackState = 'playing'; } catch (e) {}
      document.getElementById('pauseBtn').textContent = '⏸ Pause';
      const vLbl = activeLang === 'en' ? 'NEERJA (EN)' : 'SWARA (HI)';
      document.getElementById('npStatus').textContent = `▶ PLAYING ${queueIdx+1}/${queue.length} • ${vLbl}`;
    }
    return;
  }
  if (activeBackend === 'speech' && 'speechSynthesis' in window) {
    if (!isPaused) {
      // Android Chrome's speechSynthesis.pause() is unreliable; cancel() guarantees instant silence
      isPaused = true;
      playSeq++;
      clearTimers();
      releaseWakeLock();
      window.__activeUtter = null;
      try { window.speechSynthesis.cancel(); } catch (e) {}
      if ('mediaSession' in navigator) try { navigator.mediaSession.playbackState = 'paused'; } catch (e) {}
      document.getElementById('pauseBtn').textContent = '▶ Resume';
      document.getElementById('npStatus').textContent = `⏸ PAUSED (${queueIdx+1}/${queue.length})`;
    } else {
      isPaused = false;
      userStopped = false;
      acquireWakeLock();
      if (chunkResumeState && chunkResumeState.item && chunkResumeState.item.id === currentId) {
        const mySeq = ++playSeq;
        speakChunkQueue(chunkResumeState.item, chunkResumeState.chunks, chunkResumeState.idx, mySeq);
        document.getElementById('pauseBtn').textContent = '⏸ Pause';
        const vLbl = activeLang === 'en' ? 'NEERJA (EN)' : 'SWARA (HI)';
        document.getElementById('npStatus').textContent = `▶ PLAYING ${queueIdx+1}/${queue.length} • ${vLbl}`;
      } else {
        playCurrent();
      }
    }
  }
}
function playSingle(id) {
  // Continuous mode: start at clicked card and automatically continue through remaining visible items
  const visible = getFiltered(false);
  const startIdx = visible.findIndex(r => r.id === id);
  if (startIdx >= 0) {
    queue = visible.slice(startIdx);
    queueIdx = 0;
  } else {
    const item = ROWS.find(r => r.id === id);
    if (!item) return;
    queue = [item];
    queueIdx = 0;
  }
  playCurrent();
}
function playMode(mode) {
  const timeList = getFiltered(true);
  let items = [];
  if (mode === 'ALL') {
    const base = getFiltered(false);
    items = base.length ? base : timeList.filter(r => r.category !== 'CRYPTO' && r.category !== 'COMMODITY');
  } else if (mode === 'STOCKS') {
    setCat('STOCKS', true);
    const stkList = timeList.filter(r => r.symbol && r.category !== 'CRYPTO' && r.category !== 'COMMODITY');
    const stkUnheard = stkList.filter(r => !heard.has(r.id));
    items = stkUnheard.length ? stkUnheard : stkList;
  } else if (mode === 'UNHEARD') {
    items = timeList.filter(r => r.category !== 'CRYPTO' && r.category !== 'COMMODITY' && !heard.has(r.id));
  } else if (mode === 'TICKED') {
    items = timeList.filter(r => ticked.has(r.id));
  } else {
    // Switch category filter visually so user sees what is playing
    setCat(mode, true);
    const catList = timeList.filter(r => r.category === mode);
    const catUnheard = catList.filter(r => !heard.has(r.id));
    items = catUnheard.length ? catUnheard : catList;
  }
  if (!items.length) {
    document.getElementById('npStatus').textContent = 'कोई खबर नहीं मिली';
    document.getElementById('npText').textContent = 'इस समय या फिल्टर में कोई खबर नहीं है। ऊपर टाइम फिल्टर (24 घंटे / सभी) बदलें।';
    return;
  }
  queue = items; queueIdx = 0;
  playCurrent();
}
function playPrev() {
  clearTimers();
  if (!queue.length) return;
  if (queueIdx > 0) {
    queueIdx--;
    playCurrent();
  } else {
    queueIdx = 0;
    playCurrent();
  }
}
function repeatCurrent() {
  if (queue.length && queueIdx >= 0 && queueIdx < queue.length) {
    playCurrent();
    return;
  }
  const list = getFiltered(false);
  if (list.length) {
    queue = list;
    queueIdx = 0;
    playCurrent();
  }
}
function playNext() {
  clearTimers();
  if (!queue.length) return;
  if (queueIdx + 1 < queue.length) {
    queueIdx++;
    playCurrent();
  } else {
    document.getElementById('npStatus').textContent = '✅ पूरा हुआ!';
    document.getElementById('npText').textContent = `कुल ${queue.length} खबरें लगातार चला दी गईं।`;
    currentId = null;
    updateCardStates();
  }
}
function isLocalServer() {
  return location.hostname === '127.0.0.1' || location.hostname === 'localhost';
}
function prefetchNextAudio() {
  if (!isLocalServer()) return;
  const nextItem = queue[queueIdx + 1];
  if (!nextItem) return;
  const existing = activeLang === 'en' ? nextItem.audio_en : nextItem.audio_hi;
  if (existing) return;
  fetch(`/api/tts?id=${encodeURIComponent(nextItem.id)}&lang=${activeLang}`)
    .then(r => r.json())
    .then(j => {
      if (j && j.audio_url) {
        if (activeLang === 'en') nextItem.audio_en = j.audio_url;
        else nextItem.audio_hi = j.audio_url;
      }
    })
    .catch(() => {});
}
function speakChunkQueue(item, chunks, idx, mySeq) {
  if (mySeq !== playSeq || isPaused || userStopped) return;
  clearTimers();
  if (!chunks.length || idx >= chunks.length) {
    chunkResumeState = null;
    window.__activeUtter = null;
    markHeard(item.id);
    setTimeout(() => { if (mySeq === playSeq && !isPaused && !userStopped) playNext(); }, 250);
    return;
  }
  chunkResumeState = { item, chunks, idx };
  const chunkText = chunks[idx];
  const u = new SpeechSynthesisUtterance(chunkText);
  const voice = pickVoice(activeLang);
  if (voice) u.voice = voice;
  u.lang = activeLang === 'en' ? 'en-IN' : 'hi-IN';
  const rate = Number(document.getElementById('speedSel').value || 1.0);
  u.rate = rate;
  window.__activeUtter = u;

  let done = false;
  const finishChunk = (isFatal=false) => {
    if (done || mySeq !== playSeq || isPaused || userStopped) return;
    done = true;
    clearTimers();
    if (isFatal) {
      // Skip only to next chunk on error rather than dropping the whole news item
      setTimeout(() => speakChunkQueue(item, chunks, idx + 1, mySeq), 200);
    } else {
      setTimeout(() => speakChunkQueue(item, chunks, idx + 1, mySeq), 140);
    }
  };

  u.onend = () => finishChunk(false);
  u.onerror = (ev) => {
    if (ev && (ev.error === 'canceled' || ev.error === 'interrupted')) return;
    finishChunk(true);
  };
  u.onboundary = () => {
    // Progress is happening; reset safety timer for this chunk
    if (mySeq === playSeq && !isPaused && !userStopped) {
      if (watchdogTimer) clearTimeout(watchdogTimer);
      const waitMs = Math.max(18000, Math.round((chunkText.length * 190) / Math.max(0.5, rate)));
      watchdogTimer = setTimeout(() => finishChunk(false), waitMs);
    }
  };

  // NOTE: DO NOT call speechSynthesis.pause()/resume() on Android Chrome/mobile!
  // That hack kills/cuts off speech mid-sentence on mobile browsers.
  // Chunking short sentences avoids Chrome's long-utterance bug cleanly.
  const estMs = Math.max(18000, Math.round((chunkText.length * 220) / Math.max(0.5, rate)));
  watchdogTimer = setTimeout(() => finishChunk(false), estMs);

  try {
    window.speechSynthesis.speak(u);
  } catch (e) {
    finishChunk(true);
  }
}

function speakBrowserFallback(item, mySeq) {
  if (mySeq !== playSeq) return;
  clearTimers();
  activeBackend = 'speech';
  audioEl.onended = null; audioEl.onerror = null; audioEl.ontimeupdate = null; audioEl.onstalled = null;
  // Keep audio element intact (just pause) so mobile browser media unlock stays active
  try { audioEl.pause(); } catch (e) {}
  if (!('speechSynthesis' in window)) {
    markHeard(item.id);
    setTimeout(() => { if (mySeq === playSeq && !isPaused) playNext(); }, 300);
    return;
  }
  try { window.speechSynthesis.cancel(); } catch (e) {}
  const txt = activeLang === 'en'
    ? (item.speech_en || `${item.title_en}. ${item.summary_en || ''}. ${item.conclusion_en || ''}`)
    : (item.speech_hi || `${item.title_hi || item.title_en}. ${item.summary_hi || ''}. ${item.conclusion_hi || ''}`);
  const chunks = splitSpeechChunks(txt, IS_MOBILE ? 110 : 180);
  updateMediaSession(item);
  // Small delay after cancel() prevents Android Chrome from swallowing the first chunk
  setTimeout(() => {
    if (mySeq === playSeq && !isPaused && !userStopped) {
      speakChunkQueue(item, chunks, 0, mySeq);
    }
  }, 120);
}

async function playCurrent() {
  const item = queue[queueIdx];
  if (!item) return;
  userStopped = false;
  const mySeq = ++playSeq;
  clearTimers();
  chunkResumeState = null;
  window.__activeUtter = null;
  isPaused = false;
  activeBackend = null;
  audioEl.onended = null; audioEl.onerror = null; audioEl.ontimeupdate = null; audioEl.onstalled = null;
  // Only pause; DO NOT removeAttribute('src')/load() here on mobile or autoplay unlock breaks!
  try { audioEl.pause(); } catch (e) {}
  if ('speechSynthesis' in window) {
    try { window.speechSynthesis.cancel(); } catch (e) {}
  }

  acquireWakeLock();
  currentId = item.id;
  const vLbl = activeLang === 'en' ? 'NEERJA (EN)' : 'SWARA (HI)';
  document.getElementById('npStatus').textContent = `▶ PLAYING ${queueIdx+1}/${queue.length} • ${item.category} • ${vLbl}`;
  document.getElementById('npText').textContent = activeLang === 'en' ? item.title_en : (item.title_hi || item.title_en);
  document.getElementById('pauseBtn').textContent = '⏸ Pause';
  updateCardStates();
  updateMediaSession(item);
  const card = document.getElementById('card-'+item.id);
  if (card) card.scrollIntoView({behavior:'smooth', block:'center'});

  // Immediately start prefetching next item's MP3 for gapless sequential playback
  prefetchNextAudio();

  let src = activeLang === 'en' ? item.audio_en : item.audio_hi;
  if (!src && isLocalServer()) {
    document.getElementById('npStatus').textContent = `⏳ PREPARING AUDIO ${queueIdx+1}/${queue.length} • ${vLbl}`;
    try {
      const resp = await fetch(`/api/tts?id=${encodeURIComponent(item.id)}&lang=${activeLang}`);
      const j = await resp.json();
      if (j && j.audio_url) {
        src = j.audio_url;
        if (activeLang === 'en') item.audio_en = src; else item.audio_hi = src;
      }
    } catch (e) {}
  }
  if (mySeq !== playSeq) return;
  document.getElementById('npStatus').textContent = `▶ PLAYING ${queueIdx+1}/${queue.length} • ${item.category} • ${vLbl}`;
  if (src) {
    activeBackend = 'audio';
    let advanced = false;
    let retried = false;
    const goNext = () => {
      if (advanced || mySeq !== playSeq || isPaused || userStopped) return;
      advanced = true;
      clearTimers();
      markHeard(item.id);
      setTimeout(() => { if (mySeq === playSeq && !isPaused && !userStopped) playNext(); }, 250);
    };
    const startMp3 = (url) => {
      lastAudioTime = 0;
      lastAudioProgressAt = Date.now();
      audioEl.src = url;
      applySpeed();
      audioEl.onended = goNext;
      audioEl.ontimeupdate = () => {
        if (audioEl.currentTime > lastAudioTime + 0.05) {
          lastAudioTime = audioEl.currentTime;
          lastAudioProgressAt = Date.now();
        }
      };
      audioEl.onerror = () => {
        if (mySeq !== playSeq || isPaused || userStopped) return;
        if (!retried) {
          retried = true;
          setTimeout(() => {
            if (mySeq === playSeq && !isPaused && !userStopped) {
              startMp3(withCacheBust(src, 'r=1'));
            }
          }, 400);
          return;
        }
        speakBrowserFallback(item, mySeq);
      };
      // Progress-aware stall guard: NEVER cut off audio that is still advancing!
      clearTimers();
      fallbackTimer = setInterval(() => {
        if (mySeq !== playSeq) { clearTimers(); return; }
        if (isPaused || userStopped) { lastAudioProgressAt = Date.now(); return; }
        if (audioEl.ended) { goNext(); return; }
        if (Date.now() - lastAudioProgressAt > 25000) {
          if (!retried) {
            retried = true;
            lastAudioProgressAt = Date.now();
            try { audioEl.play().catch(() => speakBrowserFallback(item, mySeq)); } catch (e) { speakBrowserFallback(item, mySeq); }
          } else {
            goNext();
          }
        }
      }, 5000);
      audioEl.play().catch(() => {
        if (mySeq !== playSeq || isPaused || userStopped) return;
        if (!retried) {
          retried = true;
          setTimeout(() => {
            if (mySeq === playSeq && !isPaused && !userStopped) {
              audioEl.play().catch(() => speakBrowserFallback(item, mySeq));
            }
          }, 350);
        } else {
          speakBrowserFallback(item, mySeq);
        }
      });
    };
    startMp3(withCacheBust(src));
  } else {
    speakBrowserFallback(item, mySeq);
  }
}

async function liveRefresh(autoPlay) {
  const btn = document.getElementById('refreshBtn');
  const toast = document.getElementById('toast');
  if (!isLocalServer()) {
    toast.textContent = '🔄 ताज़ा न्यूज़ लोड हो रही हैं (cache clear)...';
    if ('caches' in window && window.caches && window.caches.keys) {
      try { const ks = await window.caches.keys(); await Promise.all(ks.map(k => window.caches.delete(k))); } catch (e) {}
    }
    const qs = `?v=${Date.now()}${autoPlay ? '&autoplay=1' : ''}`;
    location.replace(location.pathname + qs);
    return;
  }
  btn.disabled = true; toast.textContent = '⏳ ताज़ा न्यूज़ आ रही हैं...';
  try {
    const r = await fetch('/api/refresh', {method:'POST'});
    const j = await r.json();
    toast.textContent = `✅ अपडेट हो गया (${j.new_count} नई खबरें)`;
    setTimeout(() => {
      location.href = autoPlay ? `/?autoplay=1&v=${Date.now()}` : `/?v=${Date.now()}`;
    }, 500);
  } catch (e) {
    toast.textContent = '❌ रिफ्रेश एरर — दोबारा कोशिश करें';
    btn.disabled = false;
  }
}

setLang(activeLang);
if (new URLSearchParams(location.search).get('autoplay') === '1') {
  setTimeout(() => playMode('UNHEARD'), 600);
}
</script>
</body>
</html>"""

    out_html = (
        html_tpl.replace("__UPDATED_AT__", updated_dt.strftime("%d-%b-%Y %I:%M:%S %p IST"))
        .replace("__TODAY_ISO__", updated_dt.strftime("%Y-%m-%d"))
        .replace("__BUILD_VER__", updated_dt.strftime("%Y%m%d%H%M%S"))
        .replace("__TOTAL_COUNT__", str(len(payload_rows)))
        .replace("__NEW_COUNT__", str(new_count))
        .replace("__LAST_CLOSE_TS__", str(round(last_close_ts, 2)))
        .replace("__ROWS_JSON__", json.dumps(payload_rows, ensure_ascii=False))
    )
    try:
        from csv_export_widget import inject_csv_export
        out_html = inject_csv_export(out_html, "News_Market")
    except ImportError:
        pass
    with open(DASHBOARD_HTML, "w", encoding="utf-8") as f:
        f.write(out_html)


def run_news_update(pregen_audio: bool = True, notify_urgent: bool = False) -> dict:
    ensure_dirs()
    now_dt = ist_now()
    day_reset = reset_if_new_day(now_dt)
    if day_reset:
        print(f"[INFO] New day ({now_dt.strftime('%Y-%m-%d')}): cleared previous day's news, alerts, and audio.")
    sym_map, name_index = load_dhan_map()
    store = load_store()
    existing_ids = set(store.keys())

    fetched: List[dict] = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(fetch_single_feed, n, u, t) for n, u, t in RSS_FEEDS]
        for fut in as_completed(futs):
            try:
                fetched.extend(fut.result())
            except Exception:
                pass

    new_items: List[dict] = []
    seen_batch = set()
    for it in fetched:
        iid = it["id"]
        if iid in seen_batch:
            continue
        seen_batch.add(iid)
        if iid in existing_ids:
            continue
        cat, urgent, tags = classify_item(it["title_en"], it["summary_en"], it["feed_tag"])
        sym = detect_stock(f"{it['title_en']} {it['summary_en']}", sym_map, name_index)
        dhan_url = f"https://tv.dhan.co/?symbol={quote(sym_map[sym], safe='')}" if (sym and sym in sym_map) else ""
        tv_url = f"https://www.tradingview.com/chart/?symbol={quote(f'NSE:{sym}', safe='')}" if sym else ""
        it.update(
            {
                "category": cat,
                "is_urgent": urgent,
                "tags": tags,
                "symbol": sym,
                "dhan_url": dhan_url,
                "tv_url": tv_url,
            }
        )
        new_items.append(it)

    # Sort newest first and translate ONLY newest 60 new items per refresh for speed
    new_items.sort(key=lambda x: float(x["pub_ts"]), reverse=True)
    to_translate = new_items[:60]
    titles_hi = translate_batch_to_hindi([x["title_en"] for x in to_translate])
    sums_en = [x["summary_en"] for x in to_translate]
    sums_hi = translate_batch_to_hindi([s for s in sums_en if s])
    s_idx = 0
    for i, it in enumerate(to_translate):
        it["title_hi"] = titles_hi[i] if i < len(titles_hi) else it["title_en"]
        if it["summary_en"]:
            it["summary_hi"] = sums_hi[s_idx] if s_idx < len(sums_hi) else it["summary_en"]
            s_idx += 1
        else:
            it["summary_hi"] = ""
        c_hi, c_en = build_conclusion(it)
        it["conclusion_hi"] = c_hi
        it["conclusion_en"] = c_en
        it["speech_hi"] = build_speech_script(it)
        it["speech_en"] = build_speech_script_en(it)
        store[it["id"]] = it

    # Also repair any previously stored items whose Hindi translation failed (no Devanagari yet)
    untranslated = [
        v for v in store.values()
        if v.get("title_en") and not _has_devanagari(v.get("title_hi", ""))
    ][:60]
    if untranslated:
        fix_titles = translate_batch_to_hindi([x["title_en"] for x in untranslated])
        fix_sums_src = [x.get("summary_en", "") for x in untranslated]
        fix_sums_hi = translate_batch_to_hindi([s for s in fix_sums_src if s])
        fs_idx = 0
        for i, it in enumerate(untranslated):
            if i < len(fix_titles) and _has_devanagari(fix_titles[i]):
                it["title_hi"] = fix_titles[i]
            if it.get("summary_en"):
                if fs_idx < len(fix_sums_hi) and _has_devanagari(fix_sums_hi[fs_idx]):
                    it["summary_hi"] = fix_sums_hi[fs_idx]
                fs_idx += 1
            it["speech_hi"] = build_speech_script(it)
            # Remove stale non-Hindi MP3 so Swara re-synthesizes true Hindi audio
            stale_mp3 = os.path.join(AUDIO_DIR, f"{it['id']}_hi.mp3")
            if os.path.exists(stale_mp3):
                try:
                    os.remove(stale_mp3)
                except OSError:
                    pass
            store[it["id"]] = it

    # Re-tag stock symbols & conclusions on existing stored items
    for v in store.values():
        c_hi, c_en = build_conclusion(v)
        v["conclusion_hi"] = c_hi
        v["conclusion_en"] = c_en
        if v.get("category") not in ("CRYPTO", "COMMODITY"):
            new_sym = detect_stock(f"{v.get('title_en', '')} {v.get('summary_en', '')}", sym_map, name_index)
            if new_sym and not v.get("symbol"):
                v["symbol"] = new_sym
                v["dhan_url"] = f"https://tv.dhan.co/?symbol={quote(sym_map[new_sym], safe='')}" if new_sym in sym_map else ""
                v["tv_url"] = f"https://www.tradingview.com/chart/?symbol={quote(f'NSE:{new_sym}', safe='')}"
        v["speech_hi"] = build_speech_script(v)
        v["speech_en"] = build_speech_script_en(v)

    save_store(store)

    all_items = sorted(store.values(), key=lambda x: float(x.get("pub_ts", 0)), reverse=True)
    # Pre-generate Swara (Hindi) & Neerja (English) Neural MP3s for top urgent + newest items
    if pregen_audio:
        priority = [x for x in all_items if x.get("is_urgent")][:6]
        recent = all_items[:MAX_PREGEN_AUDIO]
        seen_p = set()
        targets = []
        for x in priority + recent:
            if x["id"] not in seen_p:
                seen_p.add(x["id"])
                targets.append(x)
        for x in targets[:MAX_PREGEN_AUDIO]:
            ensure_audio_mp3(x, "hi")
            ensure_audio_mp3(x, "en")

    _cleanup_old_audio({x["id"] for x in all_items})

    # Desktop toast for brand-new urgent alerts during background runs
    if notify_urgent and new_items:
        alerted = set()
        if os.path.exists(ALERT_SEEN_FILE):
            try:
                alerted = set(json.load(open(ALERT_SEEN_FILE, "r", encoding="utf-8")))
            except Exception:
                pass
        fresh_urgent = [
            x for x in to_translate
            if x.get("is_urgent") and x["id"] not in alerted
            and x.get("category") in ("CORPORATE_ACTION", "NEGATIVE")
        ]
        if fresh_urgent:
            top = fresh_urgent[0]
            _show_windows_toast(
                f"ALERT: {top.get('symbol') or top.get('category')}",
                top.get("title_hi") or top.get("title_en"),
            )
            for x in fresh_urgent:
                alerted.add(x["id"])
            with open(ALERT_SEEN_FILE, "w", encoding="utf-8") as f:
                json.dump(list(alerted)[-500:], f)

    last_close_ts = _last_market_close_ts(now_dt)
    _render_dashboard(all_items, now_dt, last_close_ts, len(to_translate))
    return {
        "updated_at": now_dt.isoformat(),
        "total_count": len(all_items),
        "new_count": len(to_translate),
        "dashboard": DASHBOARD_HTML,
    }


if __name__ == "__main__":
    notify = "--notify" in sys.argv
    no_audio = "--no-audio" in sys.argv
    res = run_news_update(pregen_audio=not no_audio, notify_urgent=notify)
    print(f"[OK] Updated: {res['total_count']} total | {res['new_count']} new | Dashboard: {res['dashboard']}")
