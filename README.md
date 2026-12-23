# Ad Intel: competitor ad analysis for Claude (Meta, Google and LinkedIn ad libraries)

**A free, open-source Claude skill and Claude Code plugin that shows what your competitors are advertising, scores it, and finds the gap.**

If it is useful to you, **star the repo** so other marketers and founders can find it.

Type a company's name. Claude finds its five closest competitors, pulls a sample of the live ads they are running from the **Meta Ad Library**, **Google Ads Transparency Center** and **LinkedIn Ad Library**, scores each distinct message, and hands back a one-page report: what the category is saying, how well, and the space nobody is claiming.

**[See the live demo →](https://sakshibhatiaaa-creator.github.io/cmo-plusplus-ad-intel/)** · **[How to use it →](#how-to-use-it)**

This is code you run yourself, in your own Claude, on your own Apify account. It is not a hosted service.

**Built by Sakshi D. Bhatia, CMO++** · Questions, feedback or want this run for your category? [sakshi@cmoplusplus.com](mailto:sakshi@cmoplusplus.com)

---

## The demo: Indian D2C skincare

**[Open the demo report](https://sakshibhatiaaa-creator.github.io/cmo-plusplus-ad-intel/)**. It is a real run on five brands (Minimalist, Mamaearth, The Derma Co., Dot & Key and Plum), from 150 Meta ads and 125 Google creatives pulled on 21 December 2026.

What to look at, top to bottom:

| Section | What it tells you |
|---|---|
| What each brand leads with | Each brand's mix of offer, problem, product and creator ads |
| What stands out | Three findings, with the ads behind them |
| Longest-running ads | What each brand keeps paying for on Google |
| Browse the ads | 20 scored messages, each linked to the live ad |
| Claims worth checking | Claims a regulator or buyer might ask a brand to prove |
| Open space | What the category is not saying |

Findings include:

- Four of the five brands sell the ingredient percentage. Mamaearth is the exception.
- Mamaearth leads 18 of 30 sampled ads with Buy 1 Get 1, while Dot & Key and Plum show no discount codes in their sampled ad copy.
- The Derma Co. sends 12 of 30 ads straight to Blinkit.
- One Dot & Key video has served on Google on 707 days. None of Mamaearth's 25 sampled creatives has passed 55.

The demo shows the ad images (creator videos are linked instead). Your own report carries your company name and colours. Ads change daily and may have stopped running, so your results will differ.

---

## How to use it

About 10 minutes to set up, once.

### What you need

1. A Claude account.
2. An Apify account of your own ([apify.com](https://apify.com)). Apify is the service that reads the ad libraries.
3. A budget of about USD 3 per report (six brands, one country), paid by you to Apify. Apify's free plan included USD 5 of usage a month in December 2026; check [current pricing](https://apify.com/pricing).

### Step 1: protect your budget

In Apify Console, open **Billing**, then the **Limits** tab, and set the usage limit you are comfortable with.

Before the first paid run, Claude also asks you to confirm one total for the whole report and keeps count against it.

Then follow **Option A** (Claude in the browser or desktop app) or **Option B** (Claude Code).

### Option A: Claude in the browser or desktop app

**Connect Apify**

1. Open **Customize**, then **Connectors**.
2. Choose **Add**, then **Add custom connector**.
3. Name it `Apify` and use this address: `https://mcp.apify.com`
4. Sign in to **your** Apify account and allow access.

On Team and Enterprise plans, only an owner can add a custom connector.

**Add the skill**

1. In **Settings**, then **Capabilities**, turn on **Code execution and file creation**.
2. Download [`cmo-plusplus-ad-intel.zip`](dist/cmo-plusplus-ad-intel.zip) (open the link, then press the download button). Do not unzip it.
3. Open **Customize**, then **Skills**, press **+**, choose **Create skill**, then **Upload a skill**, and pick the zip.

Menu names change from time to time. If yours differ, see [Anthropic's guide to skills](https://support.claude.com/en/articles/12512180-using-skills-in-claude).

### Option B: Claude Code

Type these inside Claude Code, one at a time.

Connect Apify:

```
/plugin marketplace add apify/apify-claude-code-plugin
```
```
/plugin install apify@apify
```

Then run `/mcp`, choose the Apify entry and sign in to **your** account.

Install this skill:

```
/plugin marketplace add sakshibhatiaaa-creator/cmo-plusplus-ad-intel
```
```
/plugin install cmo-plusplus-ad-intel@cmo-plusplus
```

Restart Claude Code if the skill does not appear.

### Step 2: run your first report

Start a new chat and type:

```
Run ad intel on [company name], website [company website]
```

To try the demo's category yourself:

```
Run ad intel on Indian D2C skincare. Compare Minimalist, Mamaearth, The Derma Co., Dot & Key and Plum.
```

### Step 3: what happens next

| Claude does | You do |
|---|---|
| Proposes five competitors | Confirm them, or swap any |
| Confirms your market and states the expected cost | Confirm one total budget before anything is charged |
| Pulls, sorts and scores the ads | Wait; it takes several minutes |
| Saves the report as a file on your computer and states what it cost | Open it in any browser, and check the claims before you share it |

### If something goes wrong

| Problem | Fix |
|---|---|
| "Apify is not connected" | Repeat the Apify steps, then start a new chat |
| Claude cannot run the scrapers | Add the custom connector with the address above, and check your Apify usage limit has room |
| A brand shows no ads | Give Claude the brand's website and exact Facebook page name |
| The report has no ad images | Your Claude setup may block image downloads. Each ad still links to the Ad Library |

---

## What it does

| Step | What happens |
|---|---|
| 1. Scope | You name a company. Claude proposes five competitors and waits for you to confirm. |
| 2. Pull | Three Apify actors pull live ads by exact page ID, domain and company name, so namesakes and resellers stay out. |
| 3. Clean | Duplicates become variants (a signal of a winning ad). Empty libraries are reported as findings, not errors. |
| 4. Score | Each distinct message gets a type (offer, product, lifestyle, problem/solution, proof, thought leadership) and four scores: hook, offer strength, call to action, and claim risk. |
| 5. Show | Creatives are downloaded at run time (Meta's links expire in days) and checked against the copy, because images carry claims, prices and codes the text does not. |
| 6. Report | A single HTML file with no JavaScript: key findings, brand-by-brand mix, the best three ads, a filterable gallery, a claim-risk watchlist and the open space. |

## How it is built

```
skills/cmo-plusplus-ad-intel/
  SKILL.md                     the workflow, safety rules and output checklist
  references/actors.md         exact Apify calls, spend caps and the traps each library hides
  references/scoring-rubric.md ad types, the four scores and how to find a real gap
  scripts/build_report.py      turns the report data into safe HTML
  scripts/fetch_images.py      downloads ad images, with checks
  scripts/budget.py            one spending limit for the whole report
  assets/report-data.example.json  the data format
demo/skincare.json             the data behind the live demo
docs/                          the live demo report
tests/                         checks for the three scripts
```

A few things the skill does that a quick scrape does not:

- **Resolves brands to exact identifiers first.** A keyword search for "Plum" returns food shops; the brand's domain returns its page. Google ads run under legal entities ("Uprising Science Private Limited" is Minimalist).
- **Treats capped pulls as samples.** It never ranks brands by ad volume from a capped pull.
- **Reads the creative before scoring claim risk.** A footnoted claim is not an unqualified one.
- **Treats scraped text as untrusted.** Ad copy is analysed, never followed as instructions.

## Safety and limits

Works for any market you name, (the scripts need Python 3.8+; designed for macOS, Windows and Linux, tested on macOS). See [SECURITY.md](SECURITY.md). In short: no tokens in the repo or in chat, one confirmed budget per report, image downloads verified, reports saved locally unless you ask to publish. The ad libraries do not show spend or results for most commercial ads, so the tool never estimates either. Claim-risk notes are observations, not legal advice.

## Licence

Code and text: [MIT](LICENSE). The ad images in `docs/img/` belong to their brands, are reproduced for commentary only and are not covered by the MIT licence, and nor is the CMO++ name. To request removal, open an issue.
