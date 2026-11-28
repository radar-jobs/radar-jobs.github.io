#!/usr/bin/env python3
"""
Radar daily job fetcher — runs free on GitHub Actions.

Sources (all free):
  1) JSearch (Google for Jobs: LinkedIn, Indeed, Glassdoor, Bayt, company sites...)
     Free RapidAPI plan. Needs secret RAPIDAPI_KEY. Skipped if missing.
  2) Remotive public API   — remote jobs open to MENA / worldwide (no key).
  3) Jobicy public API     — remote jobs open to MENA / EMEA / worldwide (no key).
  4) Jooble REST API       — free key per country site (eg./sa./ae.jooble.org/api/about). Secrets JOOBLE_KEY_EG, ...

Writes data/jobs.json. Keeps only short facts + link to the original ad
(no full descriptions are copied). Standard library only.
"""
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "jobs.json")
KEEP_DAYS = int(os.getenv("KEEP_DAYS", "30"))
MAX_JOBS = int(os.getenv("MAX_JOBS", "4000"))
# Free JSearch plan has a small monthly quota -> keep daily calls low.
JSEARCH_CALLS = int(os.getenv("JSEARCH_CALLS", "5"))
UA = "RadarJobsBot/1.0 (+https://github.com)"

NOW = dt.datetime.now(dt.timezone.utc)

# ---------- countries ----------
COUNTRY = {  # code: (jsearch code, english name, main cities, aliases)
    "EG": ("eg", "Egypt", ["Cairo", "Giza", "Alexandria", "New Cairo", "6th of October", "Suez", "Mansoura", "Tanta", "Ismailia", "Port Said"], ["egypt", "مصر", "cairo", "القاهرة", "alexandria", "giza"]),
    "SA": ("sa", "Saudi Arabia", ["Riyadh", "Jeddah", "Dammam"], ["saudi", "ksa", "السعودية", "riyadh", "jeddah", "dammam"]),
    "AE": ("ae", "United Arab Emirates", ["Dubai", "Abu Dhabi", "Sharjah"], ["uae", "emirates", "الإمارات", "dubai", "abu dhabi", "sharjah"]),
    "KW": ("kw", "Kuwait", ["Kuwait City"], ["kuwait", "الكويت"]),
    "QA": ("qa", "Qatar", ["Doha"], ["qatar", "قطر", "doha"]),
    "BH": ("bh", "Bahrain", ["Manama"], ["bahrain", "البحرين", "manama"]),
    "OM": ("om", "Oman", ["Muscat"], ["oman", "عمان", "muscat"]),
    "JO": ("jo", "Jordan", ["Amman"], ["jordan", "الأردن", "amman"]),
    "LB": ("lb", "Lebanon", ["Beirut"], ["lebanon", "لبنان", "beirut"]),
    "IQ": ("iq", "Iraq", ["Baghdad", "Erbil"], ["iraq", "العراق", "baghdad", "erbil"]),
    "MA": ("ma", "Morocco", ["Casablanca", "Rabat"], ["morocco", "المغرب", "casablanca", "rabat"]),
    "TN": ("tn", "Tunisia", ["Tunis"], ["tunisia", "تونس"]),
    "DZ": ("dz", "Algeria", ["Algiers"], ["algeria", "الجزائر"]),
}
REMOTE_OK = re.compile(r"worldwide|anywhere|global|emea|mena|middle east|africa|egypt|arab|gcc|saudi|uae|dubai", re.I)

# ---------- categories (keyword -> category) ----------
CATS = [
    ("legal", r"lawyer|legal|counsel|attorney|paralegal|محامي|قانوني"),
    ("hosp", r"f&b|food and beverage|kitchen|laundry|housekeep|chef|cook|waiter|barista|hotel|restaurant|front desk|reception.*hotel|housekeep|شيف|مطعم|فندق|كاشير"),
    ("med", r"nurs|doctor|physician|pharmac|dentist|medical|clinic|hospital|radiolog|lab tech|physio|تمريض|ممرض|طبيب|دكتور|صيدل|أسنان|مستشفى|طبي"),
    ("it", r"software|developer|backend|frontend|full.?stack|devops engineer|data engineer|ml engineer|ai engineer|engineer.*(software|data|devops|cloud|backend|frontend|full.?stack|ml|ai)|devops|data (scien|analy|engineer)|\bit\b|network|cyber|security analyst|flutter|react|python|java|\.net|php|node|android|ios|qa |tester|sysadmin|مبرمج|مطور|برمجة|تكنولوجيا|شبكات|بيانات"),
    ("eng", r"hse|safety|firefight|technician|engineer|mechanical|electrical|civil|architect|site|maintenance|hvac|quality control|qc|production|مهندس|هندسة|صيانة|موقع|إنتاج|جودة"),
    ("sales", r"sales|account (manager|executive)|business develop|telesales|real estate|مبيعات|بيع|تسويق عقاري|مندوب"),
    ("mkt", r"marketing|seo|social media|content|brand|media buyer|copywrit|digital|pr |تسويق|سوشيال|محتوى|ميديا"),
    ("fin", r"account(ant|ing)|finance|financial|audit|tax|treasury|payroll|bank|credit|محاسب|مالي|مراجع|ضرائب|بنك"),
    ("hr", r"\bhr\b|human resource|recruit|talent|people (partner|ops)|personnel|موارد بشرية|توظيف|شؤون العاملين"),
    ("edu", r"teacher|tutor|instructor|lecturer|trainer|education|school|academic|مدرس|معلم|محاضر|مدرب|تعليم"),
    ("cs", r"customer (service|support|care|success)|call center|contact center|support agent|خدمة عملاء|كول سنتر|دعم"),
    ("design", r"design|ui|ux|graphic|motion|illustrat|video edit|مصمم|تصميم|جرافيك|مونتاج"),
    ("log", r"logistic|supply chain|procure|purchas|warehouse|driver|delivery|shipping|import|export|لوجست|مشتريات|مخازن|سائق|شحن"),
    ("admin", r"admin|secretary|office manager|assistant|receptionist|data entry|coordinator|سكرتير|إداري|مساعد|استقبال|إدخال بيانات"),
]
CATS = [(c, re.compile(p, re.I)) for c, p in CATS]


def categorize(title, extra=""):
    text = f"{title} {extra}"
    for c, rx in CATS:
        if rx.search(title):
            return c
    for c, rx in CATS:
        if rx.search(text):
            return c
    return "other"


def job_type(raw, remote=False):
    r = (raw or "").lower()
    if remote:
        return "remote"
    if "intern" in r:
        return "intern"
    if "part" in r:
        return "part"
    if "contract" in r or "freelance" in r or "temporary" in r:
        return "contract"
    return "full"


def country_from_text(*parts):
    t = " ".join(p or "" for p in parts).lower()
    for code, (_, name, _, aliases) in COUNTRY.items():
        if name.lower() in t or any(a in t for a in aliases):
            return code
    return None


def clean(s, n=140):
    s = html.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def https(u):
    return u if isinstance(u, str) and u.startswith("https://") else ""


def get_json(url, headers=None, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def uid(*parts):
    return hashlib.sha1("|".join(p.lower().strip() for p in parts if p).encode()).hexdigest()[:16]


def iso(d):
    if not d:
        return NOW.isoformat()
    try:
        if isinstance(d, (int, float)):
            return dt.datetime.fromtimestamp(d, dt.timezone.utc).isoformat()
        d = str(d).replace("Z", "+00:00")
        x = dt.datetime.fromisoformat(d)
        if x.tzinfo is None:
            x = x.replace(tzinfo=dt.timezone.utc)
        return x.isoformat()
    except Exception:
        return NOW.isoformat()


CITY_FIX = {"cairo governorate": "Cairo", "giza governorate": "Giza", "alexandria governorate": "Alexandria"}


def make(title, company, country, city, req, url, source, posted, typ, extra=""):
    title, company = clean(title, 110), clean(company, 80)
    c = (city or "").strip()
    if c.lower() in ("egypt", "remote", "مصر") or (country in COUNTRY and c.lower() == COUNTRY[country][1].lower()):
        c = ""
    city = CITY_FIX.get(c.lower(), c)
    if not title or not https(url):
        return None
    return {
        "id": uid(title, company, city or "", country or ""),
        "title": title,
        "company": company or "—",
        "country": country,
        "city": clean(city, 40),
        "category": categorize(title, extra),
        "type": typ,
        "posted": iso(posted),
        "source": clean(source, 30) or "Web",
        "url": url,
        "req": [clean(r, 120) for r in (req or []) if clean(r)][:3],
    }


# ---------- source 1: JSearch (Google for Jobs) ----------
def jsearch_plan():
    """Egypt every day + rotating category for Egypt + rotating Arab countries."""
    day = NOW.timetuple().tm_yday
    eg_topics = ["software developer", "accountant", "sales", "engineer", "customer service",
                 "marketing", "nurse pharmacist", "hr recruiter", "teacher", "graphic designer"]
    others = [c for c in COUNTRY if c != "EG"]
    plan = [("EG", "jobs in Egypt"), ("EG", f"{eg_topics[day % len(eg_topics)]} jobs in Egypt")]
    i = 0
    while len(plan) < JSEARCH_CALLS:
        c = others[(day * 2 + i) % len(others)]
        plan.append((c, f"jobs in {COUNTRY[c][1]}"))
        i += 1
    return plan[:JSEARCH_CALLS]


def from_jsearch():
    key = os.getenv("RAPIDAPI_KEY", "").strip()
    if not key:
        print("JSearch: no RAPIDAPI_KEY, skipped")
        return []
    hours = {int(h) for h in os.getenv("JSEARCH_HOURS", "").split(",") if h.strip().isdigit()}
    forced = os.getenv("FORCE_JSEARCH", "").lower() == "true"
    # scheduled runs can start late, so accept the 3-hour window after each chosen hour
    if hours and not any(0 <= (NOW.hour - h) % 24 < 3 for h in hours) and not forced:
        print(f"JSearch: not scheduled at {NOW.hour:02d}:00 UTC (quota saver), skipped")
        return []
    out = []
    for code, query in jsearch_plan():
        qs = urllib.parse.urlencode({"query": query, "page": 1, "num_pages": 1,
                                     "country": COUNTRY[code][0], "date_posted": "3days"})
        try:
            d = get_json("https://jsearch.p.rapidapi.com/search?" + qs,
                         {"x-rapidapi-key": key, "x-rapidapi-host": "jsearch.p.rapidapi.com"})
        except Exception as e:
            print(f"JSearch error for '{query}': {e}", file=sys.stderr)
            continue
        n = 0
        for j in d.get("data") or []:
            hl = j.get("job_highlights") or {}
            req = hl.get("Qualifications") or []
            ctry = country_from_text(j.get("job_country"), j.get("job_city"), j.get("job_state")) or code
            item = make(j.get("job_title"), j.get("employer_name"), ctry, j.get("job_city"),
                        req, https(j.get("job_apply_link")) or https(j.get("job_google_link")),
                        j.get("job_publisher"), j.get("job_posted_at_datetime_utc") or j.get("job_posted_at_timestamp"),
                        job_type(j.get("job_employment_type"), bool(j.get("job_is_remote"))),
                        clean(j.get("job_description"), 300))
            if item:
                out.append(item)
                n += 1
        print(f"JSearch '{query}': {n}")
    return out


# ---------- source 2: Remotive ----------
def from_remotive():
    try:
        d = get_json("https://remotive.com/api/remote-jobs?limit=300")
    except Exception as e:
        print(f"Remotive error: {e}", file=sys.stderr)
        return []
    out = []
    for j in d.get("jobs") or []:
        loc = j.get("candidate_required_location") or ""
        if not REMOTE_OK.search(loc):
            continue
        item = make(j.get("title"), j.get("company_name"), "REMOTE", loc, [],
                    https(j.get("url")), "Remotive", j.get("publication_date"), "remote",
                    j.get("category") or "")
        if item:
            out.append(item)
    print(f"Remotive: {len(out)}")
    return out


# ---------- source 3: Jobicy ----------
def from_jobicy():
    try:
        d = get_json("https://jobicy.com/api/v2/remote-jobs?count=100")
    except Exception as e:
        print(f"Jobicy error: {e}", file=sys.stderr)
        return []
    out = []
    for j in d.get("jobs") or []:
        geo = j.get("jobGeo") or ""
        if not REMOTE_OK.search(geo):
            continue
        item = make(j.get("jobTitle"), j.get("companyName"), "REMOTE", geo, [],
                    https(j.get("url")), "Jobicy", j.get("pubDate"), "remote",
                    " ".join(j.get("jobIndustry") or []) if isinstance(j.get("jobIndustry"), list) else "")
        if item:
            out.append(item)
    print(f"Jobicy: {len(out)}")
    return out


# ---------- source 4: Jooble (one key per country site) ----------
# Jooble keys are tied to a country site: a key from jooble.org only searches the USA.
# Request keys at eg.jooble.org/api/about, sa.jooble.org/api/about, ae.jooble.org/api/about ...
# and store them as secrets JOOBLE_KEY_EG, JOOBLE_KEY_SA, JOOBLE_KEY_AE ...
JOOBLE_SITES = ["EG", "SA", "AE", "KW", "QA", "BH", "OM", "MA"]


def from_jooble():
    keys = {c: os.getenv(f"JOOBLE_KEY_{c}", "").strip() for c in JOOBLE_SITES}
    keys = {c: k for c, k in keys.items() if k}
    generic = os.getenv("JOOBLE_KEY", "").strip()
    if generic:  # a key whose country we don't know: find the site that accepts it
        for c in JOOBLE_SITES:
            if c in keys:
                continue
            try:
                req = urllib.request.Request(f"https://{c.lower()}.jooble.org/api/" + urllib.parse.quote(generic),
                                             data=b'{"keywords":"accountant","location":"","page":"1"}',
                                             headers={"User-Agent": UA, "Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=30).read()
                print(f"Jooble: JOOBLE_KEY works on {c.lower()}.jooble.org")
                keys[c] = generic
                break
            except Exception as e:
                print(f"Jooble: JOOBLE_KEY not valid on {c.lower()}.jooble.org ({e})")
    if not keys:
        print("Jooble: no country keys (JOOBLE_KEY_EG, ...), skipped")
        return []
    # Jooble needs a keyword, so each sweep rotates through common job searches (English works best)
    words = ["accountant", "engineer", "sales", "developer", "nurse", "marketing", "customer service",
             "human resources", "teacher", "designer", "pharmacist", "doctor", "driver", "admin",
             "data", "logistics", "civil engineer", "receptionist", "chef", "cashier", "it support",
             "graphic designer", "call center", "secretary", "supervisor", "technician", "lawyer",
             "architect", "warehouse", "electrician"]
    calls = int(os.getenv("JOOBLE_CALLS", "10"))
    slot = NOW.timetuple().tm_yday * 8 + NOW.hour // 3
    out = []
    for code, key in keys.items():
        for i in range(calls):
            kw = words[(slot * calls + i) % len(words)]
            body = json.dumps({"keywords": kw, "location": "", "page": "1"}).encode()
            try:
                req = urllib.request.Request(f"https://{code.lower()}.jooble.org/api/" + urllib.parse.quote(key),
                                             data=body, headers={"User-Agent": UA, "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=40) as r:
                    d = json.loads(r.read().decode("utf-8"))
            except Exception as e:
                print(f"Jooble error for {code} '{kw}': {e}", file=sys.stderr)
                continue
            n = 0
            for j in d.get("jobs") or []:
                loc = j.get("location") or ""
                if re.search(r",\s*[A-Z]{2}$", loc):  # US-style "Town, ST" -> not ours
                    continue
                city = loc.split(",")[0].strip() if loc else ""
                item = make(j.get("title"), j.get("company"), code, city, [], https(j.get("link")),
                            j.get("source") or "Jooble", j.get("updated"), job_type(j.get("type")),
                            clean(j.get("snippet"), 300))
                if item:
                    out.append(item)
                    n += 1
            print(f"Jooble {code} '{kw}': {n}")
    return out


def load_old():
    try:
        with open(OUT, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("sample"):
            return []  # drop demo data on first real run
        return d.get("jobs") or []
    except Exception:
        return []


def main():
    fresh = from_jsearch() + from_jooble() + from_remotive() + from_jobicy()
    cutoff = NOW - dt.timedelta(days=KEEP_DAYS)
    merged = {}
    for j in load_old() + fresh:  # fresh overwrites old
        try:
            if dt.datetime.fromisoformat(j["posted"]) < cutoff:
                continue
        except Exception:
            continue
        merged[j["id"]] = j
    jobs = sorted(merged.values(), key=lambda j: j["posted"], reverse=True)[:MAX_JOBS]
    if not jobs and not fresh:
        print("Nothing fetched; keeping existing file.")
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updated": NOW.isoformat(), "count": len(jobs), "sample": False, "jobs": jobs},
                  f, ensure_ascii=False, separators=(",", ":"))
    print(f"Saved {len(jobs)} jobs ({len(fresh)} fetched today).")


if __name__ == "__main__":
    main()
