# ── Company Eligibility Engine ────────────────────────────────────────────────
COMPANIES = [
    {
        "name": "TCS", "logo": "🔵", "tier": "Mass Recruiter", "domain": "IT Services",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 5, "min_comm": 5, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "Infosys", "logo": "🟣", "tier": "Mass Recruiter", "domain": "IT Services",
        "min_tenth": 65, "min_twelfth": 65, "min_degree": 65,
        "min_apt": 6, "min_comm": 6, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "Wipro", "logo": "🟡", "tier": "Mass Recruiter", "domain": "IT Services",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 5, "min_comm": 5, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "Accenture", "logo": "🟠", "tier": "Mass Recruiter", "domain": "Consulting & IT",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 6, "min_comm": 7, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "Cognizant", "logo": "🔷", "tier": "Mass Recruiter", "domain": "IT Services",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 5, "min_comm": 5, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "HCL Technologies", "logo": "🟢", "tier": "Mass Recruiter", "domain": "IT Services",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 5, "min_comm": 5, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "Tech Mahindra", "logo": "🔴", "tier": "Mass Recruiter", "domain": "IT & Telecom",
        "min_tenth": 55, "min_twelfth": 55, "min_degree": 55,
        "min_apt": 5, "min_comm": 5, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "Capgemini", "logo": "🔵", "tier": "Mass Recruiter", "domain": "IT Consulting",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 5, "min_comm": 6, "needs_cert": False, "needs_internship": False,
    },
    {
        "name": "Zoho", "logo": "🟤", "tier": "Product Company", "domain": "SaaS / Product",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 7, "min_comm": 6, "needs_cert": True, "needs_internship": False,
    },
    {
        "name": "Amazon", "logo": "🟠", "tier": "MAANG", "domain": "E-Commerce / Cloud",
        "min_tenth": 70, "min_twelfth": 70, "min_degree": 70,
        "min_apt": 9, "min_comm": 7, "needs_cert": True, "needs_internship": True,
    },
    {
        "name": "Google", "logo": "🔴", "tier": "MAANG", "domain": "Internet / Cloud",
        "min_tenth": 75, "min_twelfth": 75, "min_degree": 75,
        "min_apt": 9, "min_comm": 8, "needs_cert": True, "needs_internship": True,
    },
    {
        "name": "Microsoft", "logo": "🔷", "tier": "MAANG", "domain": "Software / Cloud",
        "min_tenth": 70, "min_twelfth": 70, "min_degree": 70,
        "min_apt": 9, "min_comm": 7, "needs_cert": True, "needs_internship": True,
    },
    {
        "name": "Flipkart", "logo": "🟡", "tier": "Product Company", "domain": "E-Commerce",
        "min_tenth": 65, "min_twelfth": 65, "min_degree": 65,
        "min_apt": 8, "min_comm": 7, "needs_cert": True, "needs_internship": False,
    },
    {
        "name": "Swiggy", "logo": "🟠", "tier": "Startup / Unicorn", "domain": "Food Tech",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 7, "min_comm": 7, "needs_cert": False, "needs_internship": True,
    },
    {
        "name": "Zomato", "logo": "🔴", "tier": "Startup / Unicorn", "domain": "Food Tech",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 7, "min_comm": 7, "needs_cert": False, "needs_internship": True,
    },
    {
        "name": "Paytm", "logo": "🔵", "tier": "Startup / Unicorn", "domain": "Fintech",
        "min_tenth": 60, "min_twelfth": 60, "min_degree": 60,
        "min_apt": 7, "min_comm": 6, "needs_cert": True, "needs_internship": False,
    },
    {
        "name": "IBM", "logo": "🔷", "tier": "MNC", "domain": "IT / Consulting",
        "min_tenth": 65, "min_twelfth": 65, "min_degree": 65,
        "min_apt": 7, "min_comm": 7, "needs_cert": True, "needs_internship": False,
    },
    {
        "name": "Oracle", "logo": "🔴", "tier": "MNC", "domain": "Database / Cloud",
        "min_tenth": 65, "min_twelfth": 65, "min_degree": 65,
        "min_apt": 8, "min_comm": 7, "needs_cert": True, "needs_internship": False,
    },
    {
        "name": "Deloitte", "logo": "🟢", "tier": "Consulting", "domain": "Consulting / Audit",
        "min_tenth": 65, "min_twelfth": 65, "min_degree": 65,
        "min_apt": 7, "min_comm": 8, "needs_cert": False, "needs_internship": True,
    },
    {
        "name": "KPMG", "logo": "🔵", "tier": "Consulting", "domain": "Consulting / Audit",
        "min_tenth": 65, "min_twelfth": 65, "min_degree": 65,
        "min_apt": 7, "min_comm": 8, "needs_cert": False, "needs_internship": True,
    },
]

# ── Suggested role & expected salary per company ──────────────────────────────
_COMPANY_EXTRA = {
    "TCS":              {"role": "Software Engineer",           "salary": "3.5 – 7 LPA"},
    "Infosys":          {"role": "Systems Engineer",            "salary": "3.6 – 8 LPA"},
    "Wipro":            {"role": "Project Engineer",            "salary": "3.5 – 7 LPA"},
    "Accenture":        {"role": "Associate Software Engineer", "salary": "4.5 – 9 LPA"},
    "Cognizant":        {"role": "Programmer Analyst",          "salary": "3.5 – 7 LPA"},
    "HCL Technologies": {"role": "Graduate Engineer Trainee",   "salary": "3.5 – 6.5 LPA"},
    "Tech Mahindra":    {"role": "Software Engineer",           "salary": "3.2 – 6 LPA"},
    "Capgemini":        {"role": "Analyst",                     "salary": "3.8 – 7.5 LPA"},
    "Zoho":             {"role": "Member Technical Staff",      "salary": "5 – 12 LPA"},
    "Amazon":           {"role": "SDE-1",                       "salary": "18 – 30 LPA"},
    "Google":           {"role": "Software Engineer L3",        "salary": "25 – 45 LPA"},
    "Microsoft":        {"role": "SDE-1",                       "salary": "20 – 40 LPA"},
    "Flipkart":         {"role": "SDE-1",                       "salary": "12 – 22 LPA"},
    "Swiggy":           {"role": "Software Engineer",           "salary": "10 – 18 LPA"},
    "Zomato":           {"role": "Software Engineer",           "salary": "10 – 18 LPA"},
    "Paytm":            {"role": "Software Developer",          "salary": "8 – 15 LPA"},
    "IBM":              {"role": "Application Developer",       "salary": "6 – 12 LPA"},
    "Oracle":           {"role": "Applications Engineer",       "salary": "8 – 16 LPA"},
    "Deloitte":         {"role": "Business Technology Analyst", "salary": "7 – 14 LPA"},
    "KPMG":             {"role": "Technology Analyst",          "salary": "7 – 13 LPA"},
}

# ── Skill improvement tips keyed by gap type ─────────────────────────────────
_SKILL_TIPS = {
    "apt":    "Practise daily aptitude sets — focus on quantitative reasoning, number series, and logical puzzles.",
    "comm":   "Improve communication by reading aloud, joining debate clubs, and writing daily summaries.",
    "tenth":  "While past marks cannot change, highlight strong projects and certifications to compensate.",
    "twelfth":"Strengthen your profile with certifications and internships to offset lower 12th marks.",
    "degree": "Pursue a relevant PG diploma or certification to supplement your degree percentage.",
    "cert":   "Earn a recognised certification (AWS, Google, NPTEL, Coursera) to meet company requirements.",
    "intern": "Apply for internships on Internshala or LinkedIn to gain the experience companies expect.",
}


def _build_skill_tips(result):
    """Return deduplicated improvement tips based on what failed or is partial."""
    tips = []
    for reason in result["reasons"]:
        if "aptitude" in reason.lower():
            tips.append(_SKILL_TIPS["apt"])
        if "communication" in reason.lower():
            tips.append(_SKILL_TIPS["comm"])
        if "10th" in reason:
            tips.append(_SKILL_TIPS["tenth"])
        if "12th" in reason:
            tips.append(_SKILL_TIPS["twelfth"])
        if "degree" in reason.lower() and "12th" not in reason:
            tips.append(_SKILL_TIPS["degree"])
    for p in result["partial"]:
        if "certification" in p.lower():
            tips.append(_SKILL_TIPS["cert"])
        if "internship" in p.lower():
            tips.append(_SKILL_TIPS["intern"])
    seen, unique = set(), []
    for t in tips:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique


def _check_company(company, tenth, twelfth, degree, apt_score, comm_score,
                   has_cert, has_internship):
    failed, partial, passed = [], [], []

    if tenth < company["min_tenth"]:
        failed.append(f"10th percentage {tenth:.1f}% is below the required {company['min_tenth']}%")
    else:
        passed.append(f"10th percentage {tenth:.1f}% ✓")

    if twelfth < company["min_twelfth"]:
        failed.append(f"12th percentage {twelfth:.1f}% is below the required {company['min_twelfth']}%")
    else:
        passed.append(f"12th percentage {twelfth:.1f}% ✓")

    if degree < company["min_degree"]:
        failed.append(f"Degree percentage {degree:.1f}% is below the required {company['min_degree']}%")
    else:
        passed.append(f"Degree percentage {degree:.1f}% ✓")

    if apt_score < company["min_apt"]:
        failed.append(f"Aptitude score {apt_score:.1f}/10 is below the required {company['min_apt']}/10")
    else:
        passed.append(f"Aptitude score {apt_score:.1f}/10 ✓")

    if comm_score < company["min_comm"]:
        failed.append(f"Communication score {comm_score:.1f}/10 is below the required {company['min_comm']}/10")
    else:
        passed.append(f"Communication score {comm_score:.1f}/10 ✓")

    if company["needs_cert"] and not has_cert:
        partial.append("Certification preferred — having one significantly improves your chances")
    if company["needs_internship"] and not has_internship:
        partial.append("Internship experience preferred — adds significant value to your profile")

    if not failed and not partial:
        status = "Eligible"
    elif not failed and partial:
        status = "Partially Eligible"
    else:
        status = "Not Eligible"

    result = {
        "name":             company["name"],
        "logo":             company["logo"],
        "tier":             company["tier"],
        "domain":           company["domain"],
        "status":           status,
        "reasons":          failed,
        "partial":          partial,
        "passed":           passed,
        "min_tenth":        company["min_tenth"],
        "min_twelfth":      company["min_twelfth"],
        "min_degree":       company["min_degree"],
        "min_apt":          company["min_apt"],
        "min_comm":         company["min_comm"],
        "needs_cert":       company["needs_cert"],
        "needs_internship": company["needs_internship"],
    }

    extra = _COMPANY_EXTRA.get(company["name"], {"role": "Software Engineer", "salary": "N/A"})
    result["suggested_role"]  = extra["role"]
    result["expected_salary"] = extra["salary"]
    result["skill_tips"]      = _build_skill_tips(result)
    return result


def evaluate_all_companies(tenth, twelfth, degree, apt_score, comm_score,
                            has_cert=False, has_internship=False):
    """
    Run eligibility check for all 20 companies.
    Returns list sorted: Eligible → Partially Eligible → Not Eligible.
    """
    results = [
        _check_company(c, tenth, twelfth, degree, apt_score, comm_score,
                       has_cert, has_internship)
        for c in COMPANIES
    ]
    order = {"Eligible": 0, "Partially Eligible": 1, "Not Eligible": 2}
    results.sort(key=lambda r: order[r["status"]])
    return results
