# Security and safe use

**No secrets live in this repository.** You bring your own Apify account and connector; nothing here can reach the author's. The skill never asks for, stores or prints an API token. If you find a token, key or personal data here, report it privately as below.

**Spend limits.** Every documented actor call in `references/actors.md` carries a results limit and a `maxTotalChargeUsd` cap, and the skill states the expected cost (typically USD 1 to 3 per report) before the first paid run. Runs bill the Apify account behind your connector, so set a monthly limit in Apify too: that is the hard stop, because Claude follows the caps as instructions.

**Scraped content is treated as untrusted.** Ad copy and creatives are written by third parties. The skill tells Claude to analyse that text and never follow instructions found in it.

**Downloads are checked.** Creatives are fetched only from Meta's image servers, saved to a folder of their own and verified as images before use.

**Reports are private by default.** They reproduce other brands' creatives. Share them deliberately, and add the commentary and takedown notice from the demo if you publish one.

**Claim-risk notes are observations, not legal advice.**

To report a vulnerability, use "Report a vulnerability" on the Security tab, or email sakshi@cmoplusplus.com. Please do not open a public issue.
