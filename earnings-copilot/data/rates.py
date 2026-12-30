"""
Long-term government bond yields: the "risk-free rate" in the DCF.

The rate should match the currency of the company's accounts, so a UK company
is measured against UK government bonds (gilts) and a US one against US
Treasuries. The figures come from FRED, the free database of the Federal
Reserve Bank of St. Louis. The US yield is daily; the others are monthly
averages from the OECD.
"""

from datetime import date, timedelta

import requests

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"

# Currency: (FRED series, description). Euro companies use German bonds, the
# usual benchmark for the euro area.
SERIES = {
    "USD": ("DGS10", "10-year US Treasury"),
    "GBP": ("IRLTLT01GBM156N", "10-year UK gilt"),
    "EUR": ("IRLTLT01DEM156N", "10-year German bond"),
    "SEK": ("IRLTLT01SEM156N", "10-year Swedish government bond"),
    "DKK": ("IRLTLT01DKM156N", "10-year Danish government bond"),
    "NOK": ("IRLTLT01NOM156N", "10-year Norwegian government bond"),
    "PLN": ("IRLTLT01PLM156N", "10-year Polish government bond"),
    "CZK": ("IRLTLT01CZM156N", "10-year Czech government bond"),
}

# Used only if FRED can't be reached. Checked on FRED on 30 December 2026.
FALLBACK = {"USD": 0.0504, "GBP": 0.0520, "EUR": 0.0330}
FALLBACK_DATE = "December 2026"


def risk_free_rate(currency):
    """
    The latest yield for a currency, as a dictionary: rate (0.05 = 5%), name,
    date in words, and whether it's live. A currency without its own series
    uses the US yield, and the name says so.
    """
    known = currency if currency in SERIES else "USD"
    series, name = SERIES[known]
    if known != currency:
        name += f" (no {currency} yield available)"
    try:
        start = (date.today() - timedelta(days=400)).isoformat()
        response = requests.get(FRED, params={"id": series, "cosd": start}, timeout=10)
        response.raise_for_status()
        # Rows are "2026-12-28,5.04"; days without a figure are left blank.
        rows = [line.split(",") for line in response.text.strip().splitlines()[1:]]
        day, value = [(r[0], float(r[1])) for r in rows
                      if len(r) == 2 and r[1].strip() not in ("", ".")][-1]
        when = date.fromisoformat(day)
        return {"rate": value / 100, "name": name, "live": True,
                "date": f"{when.day} {when:%B %Y}" if known == "USD" else f"{when:%B %Y}"}
    except (requests.RequestException, ValueError, IndexError):
        if known not in FALLBACK:
            known, name = "USD", f"{SERIES['USD'][1]} (no {currency} yield available)"
        return {"rate": FALLBACK[known], "name": name, "live": False, "date": FALLBACK_DATE}
