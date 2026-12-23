# Security and safe use

**No secrets live in this repository.** You bring your own Apify account and connector; nothing here can reach the author's. The skill never asks for, stores or prints an API token. If you find a token, key or personal data here, report it privately as below.

**Spending.** You confirm one total for each report. `scripts/budget.py` records every run against it, discovery included, and refuses runs that would pass it; each run also carries Apify's `maxTotalChargeUsd` cap. The record only works if Claude follows the skill, so set a usage limit in your Apify account too: that is the hard stop.

**Report pages.** Reports are built by `scripts/build_report.py`, not written by the model. Every value is type-checked and HTML-escaped, links are built from validated ad IDs or must be `https` or `mailto`, the page contains no JavaScript, and its content security policy blocks scripts, forms, frames and images from other sites.

**Scraped content is treated as untrusted.** Ad copy and creatives are written by third parties. The skill tells Claude to analyse that text and never follow instructions found in it. That is an instruction to a model, not a guarantee: review what Claude proposes before approving it.

**Downloads are checked.** `scripts/fetch_images.py` fetches only over `https` from Meta's and LinkedIn's image servers, checks redirects, limits size and accepts only real JPEG, PNG or WebP files.

**Privacy.** The default output is a file on your own computer. A report is published only if you ask, as a new page, and Claude is told to call it private only after checking the sharing setting. If it cannot check, it says so.

**Claim-risk notes are observations, not legal advice.**

To report a vulnerability, use "Report a vulnerability" on the Security tab, or email sakshi@cmoplusplus.com. Please do not open a public issue.
