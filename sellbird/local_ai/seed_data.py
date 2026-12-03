"""Realistic multi-product local demo dataset (100% offline-ready).

Clearly labeled as sample/seed data so evaluators and demos can immediately
exercise all 8 mandatory offline local-AI workflows across 2 distinct products,
6 prospects with rich locally stored web snapshots, and 6 sample reply threads.
"""

from __future__ import annotations

from typing import Any

from sellbird.local_ai.repository import LocalSalesRepository

SEED_BUSINESS = {
    "id": "biz_novastack",
    "company_name": "NovaStack Systems",
    "website": "https://novastack.example",
    "raw_documents": [
        {
            "title": "Company Overview & Positioning",
            "content": (
                "NovaStack Systems is a B2B engineering software company based in Bengaluru and Austin. "
                "We help fast-growing SaaS, fintech, and healthcare technology teams ship software faster "
                "without breaking security or compliance. Founded in 2023 by former cloud infrastructure leads, "
                "NovaStack serves 45+ mid-market engineering organizations across North America, Europe, and India. "
                "Our two flagship products address distinct buyer groups: FlowPilot CI (DevOps & release automation "
                "for engineering leaders) and ShieldGrid Compliance (continuous SOC 2 / ISO 27001 / HIPAA cloud "
                "evidence automation for security & compliance teams)."
            ),
        },
        {
            "title": "Customer Proof Points & Brand Voice",
            "content": (
                "Verified customer outcomes: FinLedger cut CI/CD release failure rates by 62% and reduced average "
                "deployment time from 48 minutes to 7 minutes with FlowPilot CI. MedBridge Health passed its first "
                "SOC 2 Type II + HIPAA audit in 5 weeks instead of 6 months using ShieldGrid Compliance, saving "
                "~320 engineering hours of manual screenshot gathering. Brand voice: direct, technical, empathetic, "
                "evidence-first — never hype-heavy or pushy."
            ),
        },
    ],
}

SEED_PRODUCTS = [
    {
        "id": "prod_flowpilot",
        "business_profile_id": "biz_novastack",
        "name": "FlowPilot CI",
        "tagline": "Zero-flake CI/CD & release automation for scaling engineering teams",
        "description": (
            "FlowPilot CI replaces brittle Jenkins/GitHub Actions pipelines with self-healing build caching, "
            "automated canary rollbacks, and Kubernetes preview environments. Cuts release cycle times by up to 70% "
            "without requiring a dedicated 10-person DevOps team."
        ),
        "pricing": "$1,200/month team tier; $3,500/month growth tier",
        "key_benefits": [
            "Cuts CI/CD build & deploy latency by 60-75%",
            "Automated canary rollbacks prevent Friday production outages",
            "Spin up ephemeral Kubernetes PR preview environments in 90 seconds",
            "Drop-in GitHub/GitLab migration in under 1 week",
        ],
        "differentiators": [
            "Self-hosted runner option for strict data residency",
            "No per-minute cloud build surcharges",
        ],
        "offer_entry": "a free 48-hour CI/CD pipeline bottleneck audit with a concrete build-time reduction plan",
    },
    {
        "id": "prod_shieldgrid",
        "business_profile_id": "biz_novastack",
        "name": "ShieldGrid Compliance",
        "tagline": "Continuous SOC 2, ISO 27001 & HIPAA cloud evidence automation",
        "description": (
            "ShieldGrid Compliance connects to AWS, GCP, Azure, GitHub, and Okta to continuously collect audit "
            "evidence, detect configuration drift in real time, and generate auditor-ready SOC 2 Type II, "
            "ISO 27001, and HIPAA control packages — eliminating manual spreadsheet chases before enterprise deals."
        ),
        "pricing": "$1,800/month growth compliance; $4,200/month enterprise multi-framework",
        "key_benefits": [
            "Cuts SOC 2 / HIPAA audit prep time from 6 months to 5 weeks",
            "Continuous cloud drift alerts across AWS, GCP, and Kubernetes",
            "Automated trust center & security questionnaire autofill to unblock enterprise sales",
            "Saves 300+ engineering hours per audit cycle",
        ],
        "differentiators": [
            "Real-time IaC (Terraform) policy checks before merge",
            "Built-in HIPAA + SOC 2 + ISO 27001 cross-mapping",
        ],
        "offer_entry": "a complimentary 15-minute SOC 2 / HIPAA cloud readiness gap scorecard for your AWS/GCP stack",
    },
]

SEED_PROSPECTS = [
    {
        "id": "prosp_meridian",
        "company_name": "Meridian Pay",
        "domain": "meridianpay.example",
        "website": "https://meridianpay.example",
        "industry": "FinTech / Payments",
        "company_size": "140 employees (Series B)",
        "location": "Austin, TX",
        "contact_name": "Priya Nair",
        "contact_title": "VP of Engineering",
        "contact_email": "priya.nair@meridianpay.example",
        "source": "seed_local_snapshot",
        "notes": "Closed $28M Series B four months ago; scaling payment settlement microservices.",
        "documents": [
            {
                "id": "doc_meridian_web",
                "title": "Meridian Pay Engineering Blog & Careers Snapshot",
                "source_url": "https://meridianpay.example/careers",
                "collector_type": "local_stored_snapshot",
                "raw_text": (
                    "Meridian Pay powers instant B2B invoice settlement for 1,200+ North American wholesalers. "
                    "Following our $28M Series B, our engineering team grew from 22 to 58 engineers in 9 months. "
                    "Careers page currently lists 4 open DevOps / Release Engineer roles and 1 Staff Platform Engineer. "
                    "Recent engineering blog post: 'Why our 42-minute monorepo CI pipeline is our #1 developer productivity "
                    "bottleneck — our Jenkins cluster frequently queues builds during afternoon deploys and two recent "
                    "payment API rollouts required manual rollbacks.' Stack: Go, TypeScript, Kubernetes on AWS EKS, Terraform, GitHub."
                ),
                "extracted_facts": [
                    "Raised $28M Series B; engineering team more than doubled to 58 engineers.",
                    "Hiring 4 DevOps/Release Engineers and 1 Staff Platform Engineer.",
                    "Engineering blog explicitly cites 42-minute Jenkins CI queues and manual rollback incidents.",
                    "Runs AWS EKS, Kubernetes, Terraform, and GitHub.",
                ],
            }
        ],
    },
    {
        "id": "prosp_carepulse",
        "company_name": "CarePulse Diagnostics",
        "domain": "carepulse.example",
        "website": "https://carepulse.example",
        "industry": "HealthTech / Digital Health",
        "company_size": "95 employees (Series A)",
        "location": "Boston, MA",
        "contact_name": "Dr. Marcus Vance",
        "contact_title": "Chief Information Security Officer (CISO)",
        "contact_email": "m.vance@carepulse.example",
        "source": "seed_local_snapshot",
        "notes": "Expanding from outpatient clinics into major US hospital networks requiring HIPAA & SOC 2 Type II.",
        "documents": [
            {
                "id": "doc_carepulse_web",
                "title": "CarePulse Security Page & Press Release Snapshot",
                "source_url": "https://carepulse.example/security",
                "collector_type": "local_stored_snapshot",
                "raw_text": (
                    "CarePulse Diagnostics provides AI-assisted pathology workflow software for outpatient labs. "
                    "Press release: CarePulse announced pilot agreements with 3 major regional hospital systems, "
                    "contingent on completing SOC 2 Type II and HIPAA security attestation by Q3. "
                    "Careers page lists 'Compliance & Security Operations Manager (First Hire)' noting that "
                    "security questionnaires and AWS audit evidence are currently tracked manually in spreadsheets "
                    "by product engineers. Cloud footprint: AWS, Okta, GitHub, PostgreSQL."
                ),
                "extracted_facts": [
                    "Hospital pilots contingent on SOC 2 Type II + HIPAA attestation by Q3.",
                    "Hiring first Compliance & Security Operations Manager.",
                    "Audit evidence and enterprise security questionnaires currently tracked manually in spreadsheets.",
                    "Uses AWS, Okta, and GitHub.",
                ],
            }
        ],
    },
    {
        "id": "prosp_kestrel",
        "company_name": "Kestrel Cloud Analytics",
        "domain": "kestrelanalytics.example",
        "website": "https://kestrelanalytics.example",
        "industry": "B2B SaaS / Data Infrastructure",
        "company_size": "210 employees (Series B)",
        "location": "London, UK",
        "contact_name": "Hannah Lindqvist",
        "contact_title": "Head of Platform & Security",
        "contact_email": "hannah@kestrelanalytics.example",
        "source": "seed_local_snapshot",
        "notes": "Dual-need prospect: expanding to EU enterprise banks (ISO 27001/SOC 2) while migrating 18 microservices.",
        "documents": [
            {
                "id": "doc_kestrel_web",
                "title": "Kestrel Tech Stack & Hiring Snapshot",
                "source_url": "https://kestrelanalytics.example/about",
                "collector_type": "local_stored_snapshot",
                "raw_text": (
                    "Kestrel Cloud Analytics delivers real-time supply-chain telemetry for European logistics enterprises. "
                    "Public job listings include Senior Site Reliability Engineer (Kubernetes + GitLab CI) and "
                    "Enterprise Compliance Lead (ISO 27001 & SOC 2). Their public changelog notes 18 microservices "
                    "deployed across GCP and AWS, and mentions recent customer delays caused by 6-week enterprise "
                    "security reviews and flaky staging environments slowing QA sign-offs."
                ),
                "extracted_facts": [
                    "Hiring Senior SRE (Kubernetes/GitLab CI) and Enterprise Compliance Lead (ISO 27001/SOC 2).",
                    "Runs 18 microservices across GCP and AWS.",
                    "Experiencing 6-week enterprise security review delays and flaky staging environments.",
                ],
            }
        ],
    },
    {
        "id": "prosp_verve",
        "company_name": "Verve Commerce",
        "domain": "vervecommerce.example",
        "website": "https://vervecommerce.example",
        "industry": "E-Commerce SaaS",
        "company_size": "65 employees (Series A)",
        "location": "Toronto, Canada",
        "contact_name": "Daniel Okafor",
        "contact_title": "CTO",
        "contact_email": "daniel@vervecommerce.example",
        "source": "seed_local_snapshot",
        "notes": "High deploy frequency before holiday retail season.",
        "documents": [
            {
                "id": "doc_verve_web",
                "title": "Verve Commerce Engineering Notes",
                "source_url": "https://vervecommerce.example/engineering",
                "collector_type": "local_stored_snapshot",
                "raw_text": (
                    "Verve Commerce builds headless checkout plugins for mid-market Shopify Plus brands. "
                    "Their CTO posted on their tech blog about hitting $18k/month in GitHub Actions build runner bills "
                    "and waiting 25 minutes per PR check with no isolated preview environments for QA designers. "
                    "Currently no regulated healthcare/banking clients; basic PCI handled via Stripe."
                ),
                "extracted_facts": [
                    "CTO publicly noted $18k/month GitHub Actions runner bills.",
                    "25-minute PR checks with no isolated preview environments for QA.",
                    "Not pursuing HIPAA or ISO 27001; payments offloaded to Stripe.",
                ],
            }
        ],
    },
    {
        "id": "prosp_vaultline",
        "company_name": "VaultLine Treasury",
        "domain": "vaultline.example",
        "website": "https://vaultline.example",
        "industry": "FinTech / Enterprise Treasury",
        "company_size": "180 employees (Series B)",
        "location": "New York, NY",
        "contact_name": "Elena Rostova",
        "contact_title": "VP of Security & Compliance",
        "contact_email": "erostova@vaultline.example",
        "source": "seed_local_snapshot",
        "notes": "Strict enterprise banking procurement cycles.",
        "documents": [
            {
                "id": "doc_vaultline_web",
                "title": "VaultLine Trust & Careers Snapshot",
                "source_url": "https://vaultline.example/trust",
                "collector_type": "local_stored_snapshot",
                "raw_text": (
                    "VaultLine Treasury automates multi-currency cash management for CFO teams. "
                    "Trust page shows SOC 2 Type I completed last year, with SOC 2 Type II and ISO 27001 listed as "
                    "'In Progress'. Open roles include Cloud Security Engineer (Terraform drift detection, AWS IAM) "
                    "and GRC Analyst. Engineering CI/CD is already mature on Buildkite with a dedicated 8-person Infra team."
                ),
                "extracted_facts": [
                    "Upgrading from SOC 2 Type I to SOC 2 Type II and ISO 27001.",
                    "Hiring Cloud Security Engineer for Terraform drift detection and AWS IAM.",
                    "Already has a mature 8-person Infrastructure team running Buildkite.",
                ],
            }
        ],
    },
    {
        "id": "prosp_oakridge",
        "company_name": "Oakridge Local Bakery Group",
        "domain": "oakridgebakery.example",
        "website": "https://oakridgebakery.example",
        "industry": "Local Retail / Food & Beverage",
        "company_size": "14 employees (Bootstrapped)",
        "location": "Portland, OR",
        "contact_name": "Samira Patel",
        "contact_title": "Owner & Operations Manager",
        "contact_email": "samira@oakridgebakery.example",
        "source": "seed_local_snapshot",
        "notes": "Intentionally out-of-ICP control prospect to demonstrate accurate low scoring & prioritisation.",
        "documents": [
            {
                "id": "doc_oakridge_web",
                "title": "Oakridge Bakery Homepage Snapshot",
                "source_url": "https://oakridgebakery.example",
                "collector_type": "local_stored_snapshot",
                "raw_text": (
                    "Oakridge Local Bakery Group operates 2 neighborhood artisan sourdough bakeries in Portland. "
                    "Uses Square POS and a static Squarespace website for catering inquiries. No in-house software "
                    "engineering team, no cloud infrastructure, and no enterprise compliance requirements."
                ),
                "extracted_facts": [
                    "14-person local retail bakery using Squarespace and Square POS.",
                    "No software engineering team, cloud workloads, or compliance audits.",
                ],
            }
        ],
    },
]

SEED_CONVERSATIONS = [
    {
        "id": "conv_meridian_interested",
        "product_id": "prod_flowpilot",
        "prospect_id": "prosp_meridian",
        "prospect_name": "Priya Nair",
        "prospect_company": "Meridian Pay",
        "subject": "42-min Jenkins queues at Meridian Pay",
        "messages": [
            {
                "sender": "harvey",
                "content": (
                    "Hi Priya — saw your engineering post on the 42-minute Jenkins monorepo queues and "
                    "the 4 open DevOps roles after your Series B. We helped FinLedger cut build latency "
                    "from 48m to 7m with self-healing caching and automated canary rollbacks. Open to a "
                    "free 48-hour pipeline bottleneck audit?"
                ),
            },
            {
                "sender": "prospect",
                "content": (
                    "Hi, timely note — our afternoon deploy queues actually delayed a settlement patch "
                    "yesterday. I'd definitely like to see what a 48-hour audit covers. Are you free "
                    "Thursday at 2pm CT? I'll loop in our Staff Platform lead too."
                ),
            },
        ],
    },
    {
        "id": "conv_verve_pricing",
        "product_id": "prod_flowpilot",
        "prospect_id": "prosp_verve",
        "prospect_name": "Daniel Okafor",
        "prospect_company": "Verve Commerce",
        "subject": "Cutting your $18k/mo GitHub Actions bill",
        "messages": [
            {
                "sender": "harvey",
                "content": (
                    "Hi Daniel — read your write-up on hitting $18k/mo on GitHub Actions runners and "
                    "25-minute PR checks. FlowPilot CI runs flat-rate self-hosted runners with ephemeral "
                    "QA previews. Worth sharing a quick cost comparison?"
                ),
            },
            {
                "sender": "prospect",
                "content": (
                    "Potentially yes, if the numbers actually beat what we pay today. Can you send over "
                    "your exact pricing for 35 active developers and whether runner minutes are truly unlimited?"
                ),
            },
        ],
    },
    {
        "id": "conv_carepulse_objection",
        "product_id": "prod_shieldgrid",
        "prospect_id": "prosp_carepulse",
        "prospect_name": "Dr. Marcus Vance",
        "prospect_company": "CarePulse Diagnostics",
        "subject": "SOC 2 Type II + HIPAA before your Q3 hospital pilots",
        "messages": [
            {
                "sender": "harvey",
                "content": (
                    "Hi Dr. Vance — congrats on the 3 regional hospital pilots. Saw you're hiring your "
                    "first Compliance Manager while tracking AWS audit evidence in spreadsheets. "
                    "ShieldGrid automates continuous HIPAA + SOC 2 evidence in ~5 weeks. Interested in a "
                    "free 15-minute AWS readiness gap scorecard?"
                ),
            },
            {
                "sender": "prospect",
                "content": (
                    "We're already talking to Vanta and our hospital security reviewers are very strict "
                    "about third-party tools having write access to our AWS production accounts. How does "
                    "ShieldGrid handle read-only IAM and PHI boundaries?"
                ),
            },
        ],
    },
    {
        "id": "conv_vaultline_wrong_person",
        "product_id": "prod_shieldgrid",
        "prospect_id": "prosp_vaultline",
        "prospect_name": "Elena Rostova",
        "prospect_company": "VaultLine Treasury",
        "subject": "Terraform drift & SOC 2 Type II prep",
        "messages": [
            {
                "sender": "harvey",
                "content": (
                    "Hi Elena — noticed VaultLine is moving from SOC 2 Type I to Type II + ISO 27001 "
                    "and hiring for Terraform drift detection. Happy to share a quick readiness scorecard."
                ),
            },
            {
                "sender": "prospect",
                "content": (
                    "Thanks for reaching out — I've actually transitioned to leading Product Security. "
                    "Our new Head of GRC, David Chen (dchen@vaultline.example), owns the SOC 2 Type II "
                    "and ISO 27001 tooling evaluation. Best to reach out to him directly."
                ),
            },
        ],
    },
    {
        "id": "conv_kestrel_ooo",
        "product_id": "prod_flowpilot",
        "prospect_id": "prosp_kestrel",
        "prospect_name": "Hannah Lindqvist",
        "prospect_company": "Kestrel Cloud Analytics",
        "subject": "Stabilizing Kestrel staging environments",
        "messages": [
            {
                "sender": "harvey",
                "content": (
                    "Hi Hannah — saw your changelog note about flaky staging environments across your "
                    "18 microservices. Would a free CI/CD preview environment audit be useful?"
                ),
            },
            {
                "sender": "prospect",
                "content": (
                    "Automatic reply: I am currently out of office attending KubeCon Europe and will "
                    "have limited email access until May 18. For urgent platform incidents please contact "
                    "oncall@kestrelanalytics.example."
                ),
            },
        ],
    },
    {
        "id": "conv_oakridge_not_interested",
        "product_id": "prod_shieldgrid",
        "prospect_id": "prosp_oakridge",
        "prospect_name": "Samira Patel",
        "prospect_company": "Oakridge Local Bakery Group",
        "subject": "Cloud compliance automation",
        "messages": [
            {
                "sender": "harvey",
                "content": "Hi Samira — reaching out regarding automated cloud security compliance.",
            },
            {
                "sender": "prospect",
                "content": (
                    "We're a two-shop local bakery and don't use AWS or SOC 2. Not interested at all, "
                    "please remove me from your mailing list."
                ),
            },
        ],
    },
]


async def load_seed_dataset(repo: LocalSalesRepository) -> dict[str, Any]:
    """Idempotently load the realistic local demo dataset into SQLite."""
    await repo.init()

    biz = await repo.upsert_business_profile(
        profile_id=SEED_BUSINESS["id"],
        company_name=SEED_BUSINESS["company_name"],
        website=SEED_BUSINESS["website"],
        raw_documents=SEED_BUSINESS["raw_documents"],
    )

    products = []
    for p in SEED_PRODUCTS:
        products.append(
            await repo.upsert_product(
                product_id=p["id"],
                business_profile_id=biz["id"],
                name=p["name"],
                tagline=p["tagline"],
                description=p["description"],
                pricing=p["pricing"],
                key_benefits=p["key_benefits"],
                differentiators=p["differentiators"],
                offer_entry=p["offer_entry"],
            )
        )

    prospects = []
    doc_count = 0
    for pr in SEED_PROSPECTS:
        rec = await repo.upsert_prospect(
            prospect_id=pr["id"],
            company_name=pr["company_name"],
            domain=pr["domain"],
            website=pr["website"],
            industry=pr["industry"],
            company_size=pr["company_size"],
            location=pr["location"],
            contact_name=pr["contact_name"],
            contact_title=pr["contact_title"],
            contact_email=pr["contact_email"],
            source=pr["source"],
            notes=pr["notes"],
        )
        for doc in pr["documents"]:
            await repo.add_prospect_document(
                doc_id=doc["id"],
                prospect_id=rec["id"],
                title=doc["title"],
                source_url=doc["source_url"],
                collector_type=doc["collector_type"],
                raw_text=doc["raw_text"],
                extracted_facts=doc["extracted_facts"],
            )
            doc_count += 1
        prospects.append(rec)

    convs = []
    for c in SEED_CONVERSATIONS:
        convs.append(
            await repo.upsert_conversation(
                conversation_id=c["id"],
                product_id=c["product_id"],
                prospect_id=c["prospect_id"],
                prospect_name=c["prospect_name"],
                prospect_company=c["prospect_company"],
                subject=c["subject"],
                messages=c["messages"],
            )
        )

    return {
        "business_profile_id": biz["id"],
        "products_loaded": len(products),
        "prospects_loaded": len(prospects),
        "documents_loaded": doc_count,
        "conversations_loaded": len(convs),
        "is_seed_data": True,
    }
