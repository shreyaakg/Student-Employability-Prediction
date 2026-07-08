"""
Job API integration — uses Remotive (free, no API key required).
Falls back to curated static listings if the API is unavailable.
"""

import urllib.request
import urllib.parse
import json

REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
REQUEST_TIMEOUT = 6  # seconds


# ── Skill → search keyword mapping ───────────────────────────────────────────
_SKILL_KEYWORDS = {
    # comm score bands
    "comm_high":   ["communication", "business analyst", "hr", "management"],
    "comm_medium": ["analyst", "coordinator", "support"],
    "comm_low":    ["data entry", "junior developer"],
    # apt score bands
    "apt_high":    ["software engineer", "data scientist", "machine learning"],
    "apt_medium":  ["developer", "systems analyst", "qa engineer"],
    "apt_low":     ["junior developer", "trainee", "intern"],
}

# ── Company icon map (emoji fallback) ────────────────────────────────────────
_COMPANY_ICONS = {
    "tcs": "🔵", "infosys": "🟣", "wipro": "🟡", "accenture": "🟠",
    "cognizant": "🔷", "hcl": "🟢", "tech mahindra": "🔴", "capgemini": "🔵",
    "zoho": "🟤", "amazon": "🟠", "google": "🔴", "microsoft": "🔷",
    "flipkart": "🟡", "swiggy": "🟠", "zomato": "🔴", "paytm": "🔵",
    "ibm": "🔷", "oracle": "🔴", "deloitte": "🟢", "kpmg": "🔵",
}

# ── Static fallback jobs (shown when API is unavailable) ─────────────────────
_FALLBACK_JOBS = [
    {
        "company": "TCS", "icon": "🔵",
        "role": "Software Engineer", "location": "India (Remote)",
        "salary": "₹3.5 – 7 LPA",
        "url": "https://www.tcs.com/careers",
        "tags": ["Software", "IT Services"],
    },
    {
        "company": "Infosys", "icon": "🟣",
        "role": "Systems Engineer", "location": "India (Hybrid)",
        "salary": "₹3.6 – 8 LPA",
        "url": "https://career.infosys.com",
        "tags": ["IT Services", "Engineering"],
    },
    {
        "company": "Wipro", "icon": "🟡",
        "role": "Project Engineer", "location": "India (On-site)",
        "salary": "₹3.5 – 7 LPA",
        "url": "https://careers.wipro.com",
        "tags": ["IT Services", "Engineering"],
    },
    {
        "company": "Accenture", "icon": "🟠",
        "role": "Associate Software Engineer", "location": "India (Hybrid)",
        "salary": "₹4.5 – 9 LPA",
        "url": "https://www.accenture.com/in-en/careers",
        "tags": ["Consulting", "IT"],
    },
    {
        "company": "Cognizant", "icon": "🔷",
        "role": "Programmer Analyst", "location": "India (Remote)",
        "salary": "₹3.5 – 7 LPA",
        "url": "https://careers.cognizant.com",
        "tags": ["IT Services", "Analytics"],
    },
    {
        "company": "HCL Technologies", "icon": "🟢",
        "role": "Graduate Engineer Trainee", "location": "India (On-site)",
        "salary": "₹3.5 – 6.5 LPA",
        "url": "https://www.hcltech.com/careers",
        "tags": ["IT Services", "Engineering"],
    },
    {
        "company": "Zoho", "icon": "🟤",
        "role": "Member Technical Staff", "location": "Chennai, India",
        "salary": "₹5 – 12 LPA",
        "url": "https://careers.zohocorp.com",
        "tags": ["Product", "SaaS"],
    },
    {
        "company": "Deloitte", "icon": "🟢",
        "role": "Business Technology Analyst", "location": "India (Hybrid)",
        "salary": "₹7 – 14 LPA",
        "url": "https://www2.deloitte.com/in/en/careers.html",
        "tags": ["Consulting", "Analytics"],
    },
    {
        "company": "IBM", "icon": "🔷",
        "role": "Application Developer", "location": "India (Remote)",
        "salary": "₹6 – 12 LPA",
        "url": "https://www.ibm.com/in-en/employment",
        "tags": ["MNC", "Cloud"],
    },
    {
        "company": "Capgemini", "icon": "🔵",
        "role": "Analyst", "location": "India (Hybrid)",
        "salary": "₹3.8 – 7.5 LPA",
        "url": "https://www.capgemini.com/in-en/careers",
        "tags": ["IT Consulting", "Analytics"],
    },
    {
        "company": "Tech Mahindra", "icon": "🔴",
        "role": "Software Engineer", "location": "India (On-site)",
        "salary": "₹3.2 – 6 LPA",
        "url": "https://careers.techmahindra.com",
        "tags": ["IT", "Telecom"],
    },
    {
        "company": "Oracle", "icon": "🔴",
        "role": "Applications Engineer", "location": "India (Hybrid)",
        "salary": "₹8 – 16 LPA",
        "url": "https://www.oracle.com/in/corporate/careers",
        "tags": ["MNC", "Database", "Cloud"],
    },
]


def _build_search_terms(comm_score: float, apt_score: float) -> list[str]:
    """Return a prioritised list of search keywords based on student scores."""
    terms = []
    if apt_score >= 7:
        terms.extend(_SKILL_KEYWORDS["apt_high"])
    elif apt_score >= 4:
        terms.extend(_SKILL_KEYWORDS["apt_medium"])
    else:
        terms.extend(_SKILL_KEYWORDS["apt_low"])

    if comm_score >= 7:
        terms.extend(_SKILL_KEYWORDS["comm_high"])
    elif comm_score >= 4:
        terms.extend(_SKILL_KEYWORDS["comm_medium"])
    else:
        terms.extend(_SKILL_KEYWORDS["comm_low"])

    # Deduplicate while preserving order
    seen, unique = set(), []
    for t in terms:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique


def _get_company_icon(company_name: str) -> str:
    """Return an emoji icon for a company name."""
    name_lower = company_name.lower()
    for key, icon in _COMPANY_ICONS.items():
        if key in name_lower:
            return icon
    return "🏢"


def _fetch_remotive(search_term: str, limit: int = 6) -> list[dict]:
    """
    Fetch jobs from Remotive API for a given search term.
    Returns a list of normalised job dicts.
    Raises on any network / parse error — caller handles exceptions.
    """
    params = urllib.parse.urlencode({"search": search_term, "limit": limit})
    url = f"{REMOTIVE_URL}?{params}"

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (StudentEmployabilityPredictor/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    jobs = []
    for item in data.get("jobs", []):
        salary_raw = item.get("salary", "") or ""
        salary = salary_raw.strip() if salary_raw.strip() else "Not disclosed"

        jobs.append({
            "company": item.get("company_name", "Unknown"),
            "icon":    _get_company_icon(item.get("company_name", "")),
            "role":    item.get("title", "N/A"),
            "location": item.get("candidate_required_location", "Remote") or "Remote",
            "salary":  salary,
            "url":     item.get("url", "#"),
            "tags":    item.get("tags", [])[:3],
        })
    return jobs


def fetch_jobs(comm_score: float, apt_score: float,
               eligible_companies: list | None = None) -> dict:
    """
    Main entry point.

    Returns:
        {
            "jobs":     list[dict],
            "source":   "api" | "fallback",
            "query":    str,
            "error":    str | None,
        }
    """
    search_terms = _build_search_terms(comm_score, apt_score)

    # Also add eligible company names as search terms
    if eligible_companies:
        for c in eligible_companies[:3]:
            name = c.get("name", "") if isinstance(c, dict) else str(c)
            if name:
                search_terms.insert(0, name)

    # Try each search term until we get results
    for term in search_terms[:4]:
        try:
            jobs = _fetch_remotive(term, limit=8)
            if jobs:
                print(f"[JOBS] Remotive returned {len(jobs)} jobs for '{term}'")
                return {
                    "jobs":   jobs,
                    "source": "api",
                    "query":  term,
                    "error":  None,
                }
        except Exception as e:
            print(f"[JOBS] Remotive failed for '{term}': {e}")
            continue

    # All API attempts failed — use fallback
    print("[JOBS] All API attempts failed — using static fallback jobs")
    return {
        "jobs":   _FALLBACK_JOBS,
        "source": "fallback",
        "query":  search_terms[0] if search_terms else "software engineer",
        "error":  "Live job data is currently unavailable. Showing curated opportunities.",
    }
