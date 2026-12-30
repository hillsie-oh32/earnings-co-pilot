# 📊 Earnings Copilot

**An AI-assisted equity research tool that turns a company's official filings into an analyst-style briefing pack in about three minutes.**

Type a company name or ticker. The tool downloads the company's financial data and filings from official sources (the SEC for US-listed companies, and machine-readable annual reports for companies listed in London and Europe), calculates the key figures and runs an accounting red-flag scan in Python, then has Claude (Anthropic's AI model) read the actual documents and write a six-part briefing pack.

**[▶ Live demo: earnings-copilot.co.uk](https://earnings-copilot.co.uk)** · **[Example report: Apple](examples/AAPL_2026-11-10.md)** · **[Example report: HSBC](examples/HSBC_2026-11-10.md)**

---

## What it produces

**Instantly (no AI, free):**
- Headline figures for the last 12 months (or latest financial year) vs the year before
- Charts of revenue, margins and free cash flow
- An **accounting red-flag scan**: receivables vs revenue, cash conversion, inventory build-up, gross margin trend, cash runway, leverage, goodwill vs equity, and the **Beneish M-Score** for earnings manipulation
- A check of the company's filing history for auditor changes, restatements and late filings
- **Market & dividends:** share price performance against the S&P 500, valuation (P/E, forward P/E, price-to-book, EV/EBITDA), dividend yield and history, dividends and buybacks from the cash flow statement, a dividend-cover check, and **analysts' consensus** (Strong Buy to Strong Sell, with price targets) as reported by Yahoo Finance
- **Peer comparison ("comps"):** peers suggested automatically (same SEC industry code, similar size; editable), compared on growth, margins, leverage, valuation and red flags (or bank measures for banks), with the peer median and a plain-English summary of where the company stands
- **DCF valuation:** an interactive discounted cash flow model (growth, free cash flow margin, long-term growth and discount rate as sliders, starting from the company's own figures and a CAPM-based WACC), with **bear, base and bull cases**, a **reverse DCF** showing the growth the share price implies and a sensitivity table. Cash flow is unlevered (after-tax interest added back, share-based pay and rent deducted), and the risk-free rate is the current government bond yield for the company's currency. US, UK and European non-financial companies; clearly labelled as illustrative
- **Insider trading:** directors' and executives' own buys and sales of the company's shares, separating open-market trades from routine pay items (awards, option exercises, share plans, sales to cover tax):
  - **US:** SEC Form 4 filings, flagging sales pre-arranged under 10b5-1 plans
  - **UK:** "Director/PDMR Shareholding" notices from the FCA's National Storage Mechanism, read from the standard notification table that UK market abuse rules require (each company fills it in slightly differently, so the reader was tested against 11 companies' notices and checked against the originals)
  - **France:** directors' declarations published by the AMF (in French and English)
- **Results vs expectations:** for the last 8 quarters, reported earnings per share against analysts' estimates (beat or miss), the share price reaction on results day, and the next results date

**AI briefing pack (about 3 minutes, $0.60–1.20 of API credit).** On the live site, visitors can run it with their own Claude API key. The key is used for that one report only and never stored, and their reports stay private to them.
1. **Results summary:** what actually moved, including one-offs that flatter the headline
2. **Management tone:** how the language changed between the last two results announcements
3. **Red flags explained:** the reason behind each flag, from the notes to the accounts
4. **Analyst Q&A prep:** the 8 questions analysts are most likely to ask, with draft answers from the company's own disclosures (what an investor relations team prepares before results day)
5. **Company brief:** business model, segments, strategy and risks
6. **Interview questions:** five questions grounded in the latest results

## Coverage

| | Data | Example companies |
|---|---|---|
| **US companies** | Quarterly | Apple, Microsoft, Nvidia, Kraft Heinz, Costco |
| **Banks** (US and foreign) | Bank-specific view | JPMorgan, Bank of America, HSBC, Barclays, MUFG |
| **UK, US-listed** (SEC) | Annual (IFRS) | BP, Shell, Unilever, AstraZeneca, GSK, Diageo |
| **UK, London-only** (ESEF) | Annual (IFRS) | Tesco, Rolls-Royce, Lloyds, BT, Next, Marks & Spencer |
| **Europe, US-listed** (SEC) | Annual (IFRS) | ASML, SAP, Novo Nordisk, Novartis, TotalEnergies, UBS |
| **Europe, home-listed** (ESEF) | Annual (IFRS) | Airbus, LVMH, BNP Paribas, Inditex |
| **Japan** | Annual | Toyota, Sony, Honda, Mizuho |
| **China** | Annual (US GAAP) | Alibaba, JD.com, PDD, Baidu, NIO |

Figures are shown in each company's own currency. Company names work as well as tickers ("jp morgan" → JPM, "brk.b" → BRK-B, "tesco" → TSCO.L).

**UK and European companies without a US listing** come from their annual reports in ESEF format, which every company on a UK or EU regulated market has had to publish since 2021: the report is a web page with every figure tagged in XBRL, the same machine-readable standard the SEC uses. The tool gets them from the free [filings.xbrl.org](https://filings.xbrl.org) database, converts them into the SEC's layout so the same calculations apply, and finds the share price on the home exchange (London prices converted from pence to pounds, compared with the FTSE 100 or STOXX Europe 600).

**Banks get a different view**, because the usual measures don't apply to a business that lends out its customers' deposits. They are judged on efficiency ratio, return on equity, cost of risk (loan losses as a share of loans), loan-to-deposit ratio, deposit trend and equity cushion. The AI report adds capital ratios (CET1), net interest margin, credit quality and liquidity, read from the filings.

## How it works

```
                 ┌──────────────────────────┐
  "Apple" ─────► │ data/sec.py              │  SEC XBRL data: every figure from
                 │ resolve name, download    │  official filings, US GAAP or IFRS,
                 │ figures, any currency     │  quarterly or annual
                 └────────────┬─────────────┘
                              ▼
                 ┌──────────────────────────┐
                 │ analysis/metrics.py       │  Margins, growth, free cash flow,
                 │ analysis/red_flags.py     │  net debt, bank ratios, red flags.
                 │ (pure Python maths)       │  No AI involved.
                 └────────────┬─────────────┘
                              ▼
                 ┌──────────────────────────┐
                 │ data/filings.py           │  Earnings releases, 10-Q/10-K,
                 │                           │  or 6-K results + 20-F for foreign
                 └────────────┬─────────────┘  companies
                              ▼
                 ┌──────────────────────────┐
                 │ analysis/ai.py (Claude)   │  Reads the documents + calculated
                 │                           │  numbers, writes the briefing pack
                 └────────────┬─────────────┘
                              ▼
                   app.py (Streamlit website)
```

### Key design decisions

- **Code does the maths; the AI does the reading.** AI models are good at reading and explaining but can get numbers wrong. Every figure is calculated in Python from official data, and the AI is told to use only figures from those numbers or the documents, to cite its source, and to label any figure it works out itself.
- **Every output was checked against the filings.** I spot-checked the AI's claims in each report against the source documents (e.g. 10 of 10 for Kraft Heinz). When the HSBC report presented its own calculation (a 47.4% cost efficiency ratio) as HSBC's reported figure (46%), I changed the instructions to prevent it.
- **Honest about gaps.** If a figure isn't in the data, the tool shows "n/a" rather than guessing. It warns when the SEC's data is out of date, and when a long foreign annual report had to be cut to fit (and the AI says which parts it didn't read).
- **Stress-tested.** Run against 73 companies and inputs across six regions. This found, among other things, a bug that silently showed years-old data for some companies, which was more dangerous than a crash because the output looked believable.

## Limitations

- **Foreign companies show annual figures only.** They file structured data with the SEC once a year. The AI still reads their latest quarterly results announcements.
- **UK and European coverage depends on filings.xbrl.org.** It's good for UK and French companies, patchy elsewhere, and German companies (e.g. Siemens, Adidas) are missing; it can also lag a few months behind publication. For these companies, the AI reads the annual report only (half-year results aren't in a free database), and peers are typed in rather than suggested.
- **Insider dealings outside the US** cover UK-listed companies (FCA) and Paris-listed companies (AMF) only; other European regulators each publish in their own format. Companies registered outside France but listed in Paris (e.g. Airbus, which is Dutch) declare to their home regulator. UK and French notices don't record pre-planned sales the way US 10b5-1 filings do.
- **Companies listed only outside the US, UK and EU** (e.g. Nestlé in Switzerland, Tokyo-only shares) aren't covered. Japan would need EDINET.
- **Some banks' figures are incomplete** in the SEC data (e.g. Deutsche Bank, Santander), so some bank checks show "n/a". Regulatory capital ratios come from the AI reading the filings, not from the structured data.
- **Red flags are prompts to look closer, not verdicts.** The Beneish M-Score, for example, flags fast-growing companies like Nvidia (score −0.40) even without manipulation, because the model was built on slower-growing firms.
- **Share price data comes from Yahoo Finance,** an unofficial source that can be delayed or briefly unavailable; the rest of the tool works without it. For foreign companies it shows the US-listed share (ADR), so ratios that mix ADR and home-market figures are left out. Analyst ratings are third-party views, and coverage of foreign companies on Yahoo is thin.
- **Not investment advice.** This is a research and learning tool.

## Running it yourself

You'll need Python 3.11+ and a Claude API key from [console.anthropic.com](https://console.anthropic.com) (only for the AI reports).

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your API key and email address. Then:

```bash
python -m streamlit run app.py
```

It opens at http://localhost:8501. There's also a command-line version: `python week3.py AAPL`.

## Project structure

```
app.py                 The website (Streamlit)
config.py              Settings, read from .env
data/sec.py            Financial figures from the SEC; name → ticker matching
data/esef.py           UK and European annual reports (ESEF, via filings.xbrl.org)
data/filings.py        Filing text: earnings releases, 10-K/10-Q, 6-K, 20-F
data/market.py         Share prices, valuation, dividends and analyst ratings (Yahoo Finance)
data/rates.py          Government bond yields by currency (FRED), for the DCF
data/peers.py          Suggests peer companies (same industry, similar size)
data/insiders.py       Insider trades from SEC Form 4 filings
data/uk_insiders.py    UK directors' dealings (PDMR notices, FCA National Storage Mechanism)
data/fr_insiders.py    French directors' declarations (AMF)
data/industries.json   SEC industry codes of the ~1,500 largest companies
analysis/peers.py      The peer comparison table and summary
analysis/dcf.py        The DCF model, bear/base/bull cases, reverse DCF and sensitivity table
build_industry_list.py Rebuilds industries.json (run occasionally)
analysis/metrics.py    Margins, growth, cash flow, bank ratios
analysis/red_flags.py  Accounting red flags and bank checks
analysis/ai.py         The instructions to Claude and the API call
analysis/report.py     Ties it all together
examples/              Finished example reports
week1.py ... week3.py  The build stages, kept as simple command-line scripts
```

## Built with

Python · pandas · Streamlit · Altair · SEC EDGAR APIs · Claude API (Anthropic)

---

*Built by a second-year Accounting & Finance student, with AI-assisted development (Claude Code). Every design choice, test and fix in this project is explained in the code comments.*
