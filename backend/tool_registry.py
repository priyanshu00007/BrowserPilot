from urllib.parse import quote_plus

# Format: (id, name, category, mode, url_template_or_action, how_to_and_path)
_RAW_TOOLS = [
    # --- CORE BROWSER & AUTOMATION TOOLS (14) ---
    ("open_page", "Open URL", "Browser Core", "playwright", "action:goto", "Navigate Chromium directly to target URL and wait for DOM."),
    ("click_element", "Semantic Click", "Browser Core", "playwright", "action:click", "Click tagged DOM button/link [id] such as Contact, Next, or Apply."),
    ("fill_form", "Form Input Filler", "Browser Core", "playwright", "action:fill", "Type search terms/filters into tagged <input> [id] and submit."),
    ("scroll_page", "Viewport Scroller", "Browser Core", "playwright", "action:scroll", "Scroll down 60% to trigger lazy-loaded tables and cards."),
    ("paginate_next", "Pagination Hunter", "Browser Core", "playwright", "action:paginate", "Locate 'Next' / 'Load More' buttons to gather multi-page results."),
    ("wait_selector", "Dynamic Wait", "Browser Core", "playwright", "action:wait", "Pause briefly for SPA/React hydration before reading text."),
    ("extract_dom_links", "External Link Extractor", "Browser Core", "playwright", "action:links", "Collect clean external hrefs while filtering ad/tracker URLs."),
    ("scan_contacts", "Regex + Mailto/Tel Harvester", "Browser Core", "playwright", "action:contacts", "Extract emails, Indian/global phone numbers, mailto:, and tel: links."),
    ("detect_tech_stack", "Tech Stack Profiler", "Browser Core", "playwright", "action:tech", "Detect React, Next.js, WordPress, Shopify, AWS/Cloudflare markers."),
    ("capture_screenshot", "Live JPEG Viewport", "Browser Core", "playwright", "action:screenshot", "Stream live 960x540 browser preview to dashboard."),
    ("firecrawl_search", "Firecrawl Web Search", "Search & Bypass", "firecrawl", "api:search", "Live unblocked web search returning clean ranked URLs."),
    ("firecrawl_scrape", "Firecrawl Anti-Bot Scrape", "Search & Bypass", "firecrawl", "api:scrape", "Bypass Cloudflare/Datadome and convert page to clean Markdown."),
    ("firecrawl_map", "Firecrawl Sitemap Mapper", "Search & Bypass", "firecrawl", "api:map", "Discover all sub-URLs (/contact, /careers, /about) on a domain."),
    ("firecrawl_crawl", "Firecrawl Deep Crawl", "Search & Bypass", "firecrawl", "api:crawl", "Recursively crawl multi-page company directories."),

    # --- JOB PORTALS: INDIA & GLOBAL (20) ---
    ("naukri_jobs", "Naukri.com Jobs", "Job Portals", "hybrid", "https://www.naukri.com/{slug}-jobs-in-{loc_slug}", "Path: /<role>-jobs-in-<city> -> Scrape hiring company names & roles -> Enrich official site."),
    ("linkedin_jobs", "LinkedIn Jobs", "Job Portals", "firecrawl", "https://www.linkedin.com/jobs/search/?keywords={q}&location={loc}", "Use Firecrawl/Search for public LinkedIn job cards -> Extract company & role."),
    ("internshala", "Internshala", "Job Portals", "hybrid", "https://internshala.com/jobs/{slug}-jobs-in-{loc_slug}/", "Path: /jobs/<skill>-jobs-in-<city>/ -> Extract startup/company names & stipends."),
    ("wellfound", "Wellfound (AngelList)", "Job Portals", "firecrawl", "https://wellfound.com/location/{loc_slug}", "Path: /location/<city> -> High-signal startups actively hiring."),
    ("indeed_in", "Indeed India", "Job Portals", "firecrawl", "https://in.indeed.com/jobs?q={q}&l={loc}", "Bypass Cloudflare via Firecrawl Scrape -> Extract employer names & job titles."),
    ("glassdoor", "Glassdoor Companies", "Job Portals", "firecrawl", "https://www.glassdoor.co.in/Explore/top-companies-{loc_slug}", "Path: /Explore/top-companies -> Extract ratings, size & active hiring firms."),
    ("foundit", "Foundit (Monster India)", "Job Portals", "hybrid", "https://www.foundit.in/srp/results?query={q}&locations={loc}", "Search Indian IT/corporate listings -> Extract recruiter & company names."),
    ("cutshort", "Cutshort.io", "Job Portals", "firecrawl", "https://cutshort.io/jobs/{slug}-jobs-in-{loc_slug}", "Tech startup hiring portal -> Extract product startups & tech stacks."),
    ("instahyre", "Instahyre", "Job Portals", "firecrawl", "https://www.instahyre.com/search-jobs/?location={loc}", "Curated Indian tech companies hiring engineers."),
    ("hirist", "Hirist.tech", "Job Portals", "hybrid", "https://www.hirist.tech/k/{slug}-jobs-in-{loc_slug}.html", "IT-focused Indian job board -> Extract tech companies & skills."),
    ("shine", "Shine.com", "Job Portals", "hybrid", "https://www.shine.com/job-search/{slug}-jobs-in-{loc_slug}", "Indian job directory -> Extract hiring companies."),
    ("timesjobs", "TimesJobs", "Job Portals", "hybrid", "https://www.timesjobs.com/candidate/job-search.html?txtKeywords={q}&txtLocation={loc}", "Corporate & IT jobs across Indian cities."),
    ("ambitionbox", "AmbitionBox Hiring", "Job Portals", "firecrawl", "https://www.ambitionbox.com/companies-in-{loc_slug}", "Path: /companies-in-<city> -> Reviews, salaries & company size."),
    ("hirect", "Hirect Startups", "Job Portals", "firecrawl", "https://www.hirect.in/", "Direct founder-to-candidate startup hiring directory."),
    ("apna", "Apna Jobs", "Job Portals", "firecrawl", "https://apna.co/jobs?location={loc}", "Local & SME hiring businesses in Indian cities."),
    ("unstop", "Unstop Hiring", "Job Portals", "hybrid", "https://unstop.com/jobs?searchTerm={q}", "Campus & early-career tech hiring challenges & companies."),
    ("remoteok", "RemoteOK", "Job Portals", "playwright", "https://remoteok.com/remote-{slug}-jobs", "Global remote tech startups hiring worldwide."),
    ("weworkremotely", "We Work Remotely", "Job Portals", "playwright", "https://weworkremotely.com/remote-jobs/search?term={q}", "Remote SaaS & engineering companies."),
    ("himalayas", "Himalayas.app", "Job Portals", "playwright", "https://himalayas.app/jobs?q={q}", "Clean remote company profiles with tech stacks."),
    ("yc_jobs", "YC Work at a Startup", "Job Portals", "firecrawl", "https://www.workatastartup.com/companies", "Funded Y Combinator startups actively hiring."),

    # --- B2B DIRECTORIES & AGENCY LEADS (16) ---
    ("clutch", "Clutch.co", "B2B Directories", "firecrawl", "https://clutch.co/in/developers/{loc_slug}", "Path: /in/developers/<city> -> Top verified IT agencies + websites + team size."),
    ("goodfirms", "GoodFirms", "B2B Directories", "firecrawl", "https://www.goodfirms.co/directory/city/top-software-development-companies/{loc_slug}", "Verified software agencies filtered by city."),
    ("topdevelopers", "TopDevelopers.co", "B2B Directories", "hybrid", "https://www.topdevelopers.co/directory/software-developers-{loc_slug}", "IT service providers directory with hourly rates & websites."),
    ("designrush", "DesignRush", "B2B Directories", "firecrawl", "https://www.designrush.com/agency/software-development/in/{loc_slug}", "Agency rankings by city & specialization."),
    ("themanifest", "The Manifest", "B2B Directories", "firecrawl", "https://themanifest.com/in/software-development/companies/{loc_slug}", "Shortlisted B2B service providers with client reviews."),
    ("techbehemoths", "TechBehemoths", "B2B Directories", "hybrid", "https://techbehemoths.com/companies/india/{loc_slug}", "Clean IT agency profiles with direct websites & services."),
    ("sortlist", "Sortlist", "B2B Directories", "firecrawl", "https://www.sortlist.com/s/software-development/{loc_slug}-in", "Digital & software agencies directory."),
    ("itfirms", "IT Firms", "B2B Directories", "hybrid", "https://www.itfirms.co/top-software-development-companies-in-{loc_slug}/", "Curated IT firms by city."),
    ("justdial", "Justdial", "B2B Directories", "firecrawl", "https://www.justdial.com/{loc}/Software-Companies", "Indian local business directory with phones & addresses."),
    ("indiamart", "IndiaMART", "B2B Directories", "firecrawl", "https://dir.indiamart.com/search.mp?ss={q}", "B2B suppliers, manufacturers & IT service vendors in India."),
    ("sulekha", "Sulekha Business", "B2B Directories", "firecrawl", "https://www.sulekha.com/software-companies/{loc_slug}", "Local Indian business listings & phone contacts."),
    ("tradeindia", "TradeIndia", "B2B Directories", "hybrid", "https://www.tradeindia.com/search.html?keyword={q}", "Indian B2B exporters & suppliers directory."),
    ("g2", "G2 SaaS Directory", "B2B Directories", "firecrawl", "https://www.g2.com/search?query={q}", "B2B SaaS products, categories & user reviews."),
    ("capterra", "Capterra", "B2B Directories", "firecrawl", "https://www.capterra.com/search/?search={q}", "SaaS software vendor comparisons & features."),
    ("trustradius", "TrustRadius", "B2B Directories", "firecrawl", "https://www.trustradius.com/search?q={q}", "Enterprise SaaS buyers guide & vendors."),
    ("softwaresuggest", "SoftwareSuggest", "B2B Directories", "hybrid", "https://www.softwaresuggest.com/search?q={q}", "Indian & global SaaS software directory (headquartered in Ahmedabad!)."),

    # --- GOOGLE MAPS & LOCAL LEADS (8) ---
    ("gmaps_search", "Google Maps Business Search", "Maps & Local", "hybrid", "https://www.google.com/maps/search/{q}", "Search local businesses -> Extract Name, Address, Phone, Website."),
    ("gmaps_web_index", "Google Maps via Firecrawl", "Maps & Local", "firecrawl", "site:google.com/maps {q}", "Fast unblocked search for Google Maps local business listings."),
    ("bing_maps", "Bing Local Places", "Maps & Local", "hybrid", "https://www.bing.com/maps?q={q}", "Alternative local business map listings with phone & website."),
    ("yelp", "Yelp Local", "Maps & Local", "firecrawl", "https://www.yelp.com/search?find_desc={q}&find_loc={loc}", "Local businesses, ratings & addresses (US/Global)."),
    ("yellowpages", "YellowPages", "Maps & Local", "firecrawl", "https://www.yellowpages.com/search?search_terms={q}&geo_location_terms={loc}", "Local business phone & address directory."),
    ("foursquare", "Foursquare Places", "Maps & Local", "firecrawl", "https://foursquare.com/explore?q={q}&near={loc}", "City business & venue directory."),
    ("opencorporates", "OpenCorporates", "Maps & Local", "firecrawl", "https://opencorporates.com/companies?q={q}", "Global registered company lookup."),
    ("zaubacorp", "ZaubaCorp (India MCA)", "Maps & Local", "firecrawl", "https://www.zaubacorp.com/companysearchresults/{q}", "Indian registered private limited companies, CIN & directors."),

    # --- STARTUPS, SAAS & FUNDING (16) ---
    ("producthunt", "Product Hunt", "Startups & SaaS", "hybrid", "https://www.producthunt.com/search?q={q}", "Discover newly launched SaaS/AI products & makers."),
    ("yc_companies", "Y Combinator Directory", "Startups & SaaS", "playwright", "https://www.ycombinator.com/companies?query={q}", "Search YC-backed startups by batch, industry & location."),
    ("crunchbase", "Crunchbase Profiles", "Startups & SaaS", "firecrawl", "site:crunchbase.com/organization {q}", "Funding stage, founders, headquarters & website."),
    ("tracxn", "Tracxn India Startups", "Startups & SaaS", "firecrawl", "site:tracxn.com {q}", "Indian startup intelligence, investors & competitors."),
    ("yourstory", "YourStory Startups", "Startups & SaaS", "hybrid", "https://yourstory.com/search?q={q}", "Indian startup news & founder interviews."),
    ("inc42", "Inc42 Startup Tracker", "Startups & SaaS", "hybrid", "https://inc42.com/?s={q}", "Indian startup funding & SaaS ecosystem news."),
    ("entrackr", "Entrackr", "Startups & SaaS", "hybrid", "https://entrackr.com/?s={q}", "Indian tech startup & funding intelligence."),
    ("techcrunch", "TechCrunch", "Startups & SaaS", "hybrid", "https://techcrunch.com/?s={q}", "Global startup funding & product launches."),
    ("betalist", "BetaList", "Startups & SaaS", "playwright", "https://betalist.com/search?q={q}", "Early-stage SaaS startups looking for beta users."),
    ("indiehackers", "IndieHackers", "Startups & SaaS", "firecrawl", "site:indiehackers.com/product {q}", "Bootstrapped micro-SaaS founders & revenue stories."),
    ("acquire", "Acquire.com Startups", "Startups & SaaS", "firecrawl", "site:acquire.com {q}", "SaaS startups & valuations."),
    ("f6s", "F6S Startups", "Startups & SaaS", "firecrawl", "https://www.f6s.com/companies?q={q}", "Global accelerator & startup profiles."),
    ("saashub", "SaaSHub", "Startups & SaaS", "playwright", "https://www.saashub.com/search?q={q}", "SaaS alternatives & competitor mapping."),
    ("alternativeto", "AlternativeTo", "Startups & SaaS", "firecrawl", "https://alternativeto.net/browse/search/?q={q}", "Find competitor SaaS tools in any niche."),
    ("tofler", "Tofler India Financials", "Startups & SaaS", "firecrawl", "site:tofler.in {q}", "Indian company financials & registration details."),
    ("dealroom", "Dealroom", "Startups & SaaS", "firecrawl", "site:app.dealroom.co {q}", "Startup ecosystem & investor mapping."),

    # --- DEVELOPER & AI ECOSYSTEMS (10) ---
    ("github_trending", "GitHub Trending", "Dev & AI", "playwright", "https://github.com/trending", "Fastest-growing open-source repositories & AI tools."),
    ("github_orgs", "GitHub Org Search", "Dev & AI", "playwright", "https://github.com/search?q={q}&type=users", "Find tech companies & engineering orgs on GitHub."),
    ("huggingface", "Hugging Face Hub", "Dev & AI", "playwright", "https://huggingface.co/models?search={q}", "Open-source AI models, datasets & AI startups."),
    ("hackernews_hiring", "HN Who Is Hiring", "Dev & AI", "playwright", "https://hn.algolia.com/?q={q}", "Direct founder/CTO hiring posts from Hacker News."),
    ("devto", "Dev.to Community", "Dev & AI", "playwright", "https://dev.to/search?q={q}", "Developer tools & engineering blogs."),
    ("npm_registry", "npm Registry", "Dev & AI", "playwright", "https://www.npmjs.com/search?q={q}", "JavaScript/TypeScript packages & maintainer orgs."),
    ("pypi", "PyPI Registry", "Dev & AI", "playwright", "https://pypi.org/search/?q={q}", "Python libraries & AI agent tooling."),
    ("ollama_lib", "Ollama Model Library", "Dev & AI", "playwright", "https://ollama.com/library?q={q}", "Local open-weights LLM catalog (Qwen, Llama, Gemma)."),
    ("theresanaiforthat", "There's An AI For That", "Dev & AI", "firecrawl", "site:theresanaiforthat.com {q}", "Comprehensive AI SaaS tools directory."),
    ("futurepedia", "Futurepedia AI", "Dev & AI", "firecrawl", "site:futurepedia.io {q}", "Categorized AI tools & startup websites."),

    # --- CONTACT & COMPANY ENRICHMENT TOOLS (12) ---
    ("enrich_official_site", "Official Website Finder", "Enrichment", "firecrawl", "search:{company} official website", "Resolve company name from job board -> official corporate domain."),
    ("enrich_contact_page", "Contact Page Hunter", "Enrichment", "playwright", "path:/contact,/contact-us,/reach-us", "Visit corporate contact subpages to capture email, phone & address."),
    ("enrich_about_team", "Leadership & About Hunter", "Enrichment", "playwright", "path:/about,/about-us,/team,/leadership", "Find founders, CEO, CTO & company size."),
    ("enrich_careers", "Careers Page Detector", "Enrichment", "playwright", "path:/careers,/jobs,/join-us", "Verify active hiring directly on the company's own career portal."),
    ("enrich_hr_email", "HR & Recruiter Email Finder", "Enrichment", "playwright", "pattern:hr@,careers@,jobs@,info@,hello@", "Prioritize HR/hiring & business emails found on official site."),
    ("enrich_phone_in", "India Phone Extractor", "Enrichment", "playwright", "pattern:+91,079,mobile", "Extract +91 mobile and Ahmedabad (079) landline numbers."),
    ("enrich_social", "Social Links Mapper", "Enrichment", "playwright", "dom:a[href*=linkedin],a[href*=github]", "Extract official LinkedIn, X, and GitHub profile URLs."),
    ("enrich_address", "HQ Address Parser", "Enrichment", "playwright", "pattern:SG Highway,Prahlad Nagar,Sindhu Bhavan,Ahmedabad", "Verify physical city/office presence."),
    ("enrich_services", "Service & Category Classifier", "Enrichment", "qwen", "llm:classify", "Categorize into SaaS, AI/ML, Mobile/Web Agency, Enterprise IT, Product."),
    ("enrich_pricing", "SaaS Pricing Extractor", "Enrichment", "playwright", "path:/pricing,/plans", "Extract SaaS tiers, free plans, and enterprise pricing."),
    ("enrich_privacy_entity", "Legal Entity Extractor", "Enrichment", "playwright", "path:/privacy,/terms", "Extract registered legal Pvt Ltd / LLP name from footer policies."),
    ("dedupe_verify", "Deduplication & Sanity Gate", "Enrichment", "python", "python:verify", "Block AI chatbot links, placeholder names (Company A/B), and duplicates."),

    # --- E-COMMERCE, REVIEWS & MARKET RESEARCH (12) ---
    ("trustpilot", "Trustpilot Reviews", "Market & Reviews", "firecrawl", "https://www.trustpilot.com/search?query={q}", "Customer sentiment & company verification."),
    ("reddit_research", "Reddit Market Research", "Market & Reviews", "firecrawl", "site:reddit.com {q}", "Real user discussions, pain points & recommendations."),
    ("quora_research", "Quora Insights", "Market & Reviews", "firecrawl", "site:quora.com {q}", "Local Indian city tech company & career discussions."),
    ("amazon_in", "Amazon India Sellers", "Market & Reviews", "firecrawl", "https://www.amazon.in/s?k={q}", "D2C brands, pricing & product rankings."),
    ("flipkart", "Flipkart Catalog", "Market & Reviews", "firecrawl", "https://www.flipkart.com/search?q={q}", "Indian e-commerce product & seller intelligence."),
    ("shopify_detect", "Shopify Store Detector", "Market & Reviews", "playwright", "dom:cdn.shopify.com", "Identify D2C e-commerce brands powered by Shopify."),
    ("news_funding", "Latest News & Funding", "Market & Reviews", "firecrawl", "{q} funding OR hiring OR launch 2025 2026", "Recent announcements & growth signals."),
    ("competitor_matrix", "Competitor Matrix Builder", "Market & Reviews", "qwen", "llm:matrix", "Compare extracted companies side-by-side in Executive Report."),
    ("csv_exporter", "CSV Lead Exporter", "Integrations", "browser", "export:csv", "Download clean CRM-ready CSV of verified leads."),
    ("md_report_exporter", "Markdown Report Exporter", "Integrations", "browser", "export:md", "Generate structured executive briefing report."),
    ("gsheets_webhook", "Google Sheets Apps Script Push", "Integrations", "http", "webhook:gsheets", "Auto-append verified company rows into Google Sheets."),
    ("slack_discord_hook", "Slack / Discord Alerts", "Integrations", "http", "webhook:chat", "Post live mission summaries to team chat channels."),
]

TOOLS_CATALOG = [
    {
        "id": t[0],
        "name": t[1],
        "category": t[2],
        "mode": t[3],
        "url_template": t[4],
        "how_to": t[5],
    }
    for t in _RAW_TOOLS
]

def list_tools(category: str | None = None) -> list[dict]:
    if category and category != "All":
        return [t for t in TOOLS_CATALOG if t["category"] == category]
    return TOOLS_CATALOG

def match_portal_urls(goal: str) -> tuple[list[str], list[str]]:
    """
    Matches user goal keywords against our 108-tool knowledge base to generate
    direct portal URLs + explain the selected tool paths.
    """
    g = goal.lower()
    loc = "Ahmedabad"
    for city in ("ahmedabad", "bengaluru", "bangalore", "mumbai", "pune", "delhi", "hyderabad", "chennai", "noida", "gurgaon", "surat"):
        if city in g:
            loc = city.title()
            break
    loc_slug = loc.lower().replace(" ", "-")
    slug = "software" if "software" in g or "it" in g or "tech" in g or "hiring" in g else quote_plus(goal[:30])
    q_enc = quote_plus(goal[:80])

    selected_urls = []
    used_names = []

    def add_tool(tid: str, custom_q: str | None = None):
        for t in TOOLS_CATALOG:
            if t["id"] == tid and t["url_template"].startswith("http"):
                url = (
                    t["url_template"]
                    .replace("{q}", quote_plus(custom_q) if custom_q else q_enc)
                    .replace("{loc}", quote_plus(loc))
                    .replace("{loc_slug}", loc_slug)
                    .replace("{slug}", slug)
                )
                selected_urls.append(url)
                used_names.append(f"{t['name']} ({t['category']})")

    if any(w in g for w in ("hire", "hiring", "job", "intern", "career", "opening")):
        add_tool("naukri_jobs")
        add_tool("internshala")
        add_tool("wellfound")
        add_tool("ambitionbox")
        add_tool("glassdoor")
    if "linkedin" in g:
        add_tool("linkedin_jobs")
    if "naukri" in g:
        add_tool("naukri_jobs")
    if "internshala" in g:
        add_tool("internshala")
    if "wellfound" in g or "wefound" in g:
        add_tool("wellfound")
    if "map" in g or "local" in g or "near" in g:
        add_tool("gmaps_search", f"{goal}")
        add_tool("justdial")
    if any(w in g for w in ("saas", "startup", "product", "yc", "founder")):
        add_tool("yc_companies", loc)
        add_tool("producthunt", slug)
        add_tool("softwaresuggest", slug)
    if any(w in g for w in ("agency", "software compan", "it compan", "lead", "b2b")):
        add_tool("clutch")
        add_tool("goodfirms")
        add_tool("techbehemoths")

    return list(dict.fromkeys(selected_urls)), list(dict.fromkeys(used_names))