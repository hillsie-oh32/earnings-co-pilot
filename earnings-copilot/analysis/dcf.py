"""
A simple discounted cash flow (DCF) valuation, for learning and discussion.

A DCF says a business is worth the cash it will generate in future, with
later cash worth less than cash today ("discounting"). The steps:

1. Project free cash flow (FCF) for 5 years: revenue grows at a chosen rate,
   and a chosen share of revenue becomes free cash flow (the FCF margin).
   This is cash flow before interest ("unlevered"), because the discount
   rate and net debt already account for the cost of borrowing.
2. Add a "terminal value" for all the years after year 5, assuming the cash
   flow then grows at a steady long-term rate forever.
3. Discount everything back to today at the discount rate (the return
   investors require for the risk), giving the enterprise value.
4. Subtract net debt to get the value of the shares, and divide by the
   number of shares.

The result depends heavily on the assumptions, which is why the page shows
what the current share price implies (a "reverse DCF") and how the value
changes with different assumptions (the bear, base and bull cases and the
sensitivity table). It is an illustrative model, not a recommendation.
"""

import pandas as pd

YEARS = 5
EQUITY_PREMIUM = 0.05    # extra return investors expect from shares (assumption)
DEBT_SPREAD = 0.015      # a company's borrowing cost above the risk-free rate (assumption)

# Main corporate tax rates, used if a company's own rate can't be worked out.
TAX_RATES = {"USD": 0.21, "GBP": 0.25}
OTHER_TAX_RATE = 0.25    # roughly typical for Europe

# Bear and bull cases: how far each assumption moves from the base case.
CASE_GROWTH = 0.03       # 3 percentage points of growth a year
CASE_MARGIN = 0.15       # 15% of the margin itself (e.g. 20% -> 17% or 23%)
CASE_RATE = 0.005        # half a percentage point on the discount rate


def _clip(x, low, high):
    return max(low, min(high, x))


def _figure(n, item):
    """
    A cash flow item for the last twelve months. If it's missing there, use
    the latest full year's: some US companies give details like share-based
    pay only in their annual report. None if not reported at all.
    """
    value = n["now"].get(item)
    if pd.notna(value):
        return float(value)
    yearly = n["annual"][item].dropna()
    if len(yearly) and (n["quarters"].index[-1] - yearly.index[-1]).days < 460:
        return float(yearly.iloc[-1])
    return None


def tax_rate(n):
    """
    The company's own tax rate: tax as a share of pre-tax profit over the
    last three years together, which smooths out one-off items. Kept between
    15% and 30%. Returns (rate, where it came from).
    """
    years = n["annual"][["Tax charge", "Pre-tax profit"]].dropna().tail(3)
    profit = years["Pre-tax profit"].sum()
    if len(years) and profit > 0 and years["Tax charge"].sum() > 0:
        own = years["Tax charge"].sum() / profit
        period = "last year" if len(years) == 1 else f"last {len(years)} years"
        rate = _clip(own, 0.15, 0.30)
        limited = "" if rate == own else f", limited from {own:.0%}"
        return rate, f"the company's own rate over its {period}{limited}"
    return TAX_RATES.get(n["currency"], OTHER_TAX_RATE), "a standard corporate tax rate"


def unlevered_cash_flow(n, tax, cost_of_debt):
    """
    Free cash flow to everyone who funds the business, lenders as well as
    shareholders ("unlevered").

    The DCF discounts at the WACC, which already includes the cost of debt,
    and then subtracts the debt itself. Reported free cash flow is after
    interest, so using it would charge the company for its debt twice.
    Interest is therefore added back, less the tax it saves.

    Returns (steps, total): the steps are (label, amount) pairs from operating
    cash flow to the total. The total is None if cash flow isn't reported.
    """
    now = n["now"]
    if pd.isna(now["Operating cash flow"]) or pd.isna(now["Capex"]):
        return [], None
    steps = [("Operating cash flow", now["Operating cash flow"]),
             ("Capital spending", -now["Capex"])]

    cost, earned = _figure(n, "Interest cost"), _figure(n, "Interest earned") or 0
    rent, rent_interest = _figure(n, "Lease payments") or 0, _figure(n, "Lease interest")
    debt_known = pd.notna(now["Net debt"])
    if cost is not None and debt_known:
        # Under IFRS, interest paid includes the interest part of rent. Rent is
        # a running cost, so that part stays deducted. If it isn't disclosed,
        # add back no more than a normal rate on the company's actual debt.
        if rent and rent_interest is not None:
            cost = max(cost - rent_interest, 0)
        elif rent:
            cost = min(cost, now["Total debt"] * cost_of_debt)
        # Interest earned comes out too: the cash it's earned on is already
        # counted in net debt.
        steps.append(("Net interest, after tax", (cost - earned) * (1 - tax)))
    elif not debt_known:
        # The model can't subtract debt it can't see, so leave interest as a
        # cost: adding it back would ignore the debt altogether.
        pass
    elif n["standard"] == "us-gaap" and now["Net debt"] > 0:
        # A few US companies (e.g. Apple) no longer show interest separately.
        steps.append(("Net interest, after tax (estimated from net debt)",
                      now["Net debt"] * cost_of_debt * (1 - tax)))
    elif earned:
        steps.append(("Interest earned, after tax", -earned * (1 - tax)))

    # Rent the company reports under financing. Its interest part is only
    # missing from operating cash flow if interest is under financing too.
    if _figure(n, "Interest in financing") is not None:
        rent += rent_interest or 0
    if rent:
        steps.append(("Lease payments (rent)", -rent))
    share_pay = _figure(n, "Share-based pay")
    if share_pay:
        steps.append(("Share-based pay", -share_pay))
    return steps, sum(amount for _, amount in steps)


def default_assumptions(n, market, risk_free):
    """
    Starting assumptions, taken from the company's recent figures. These are
    a reasonable place to start, not a forecast: the user adjusts them.
    `risk_free` is the government bond yield for the accounts' currency.
    Returns None if the company's cash flow isn't available.
    """
    now, ago = n["now"], n["ago"]
    revenue = now["Revenue"]
    growth = now["Revenue"] / ago["Revenue"] - 1 if pd.notna(ago["Revenue"]) and ago["Revenue"] else 0.05
    tax, tax_source = tax_rate(n)
    cost_of_debt = risk_free + DEBT_SPREAD
    steps, fcf = unlevered_cash_flow(n, tax, cost_of_debt)
    if fcf is None:
        return None
    margin = fcf / revenue

    # Discount rate: the weighted average cost of capital (WACC). Shares cost
    # the risk-free rate plus beta x the equity risk premium (CAPM); debt
    # costs a little more than the risk-free rate, less tax relief.
    # Yahoo's beta can be implausibly low (e.g. 0.1), which would make the
    # shares look almost risk-free, so keep it within a sensible range.
    beta = _clip((market or {}).get("beta") or 1.0, 0.8, 2.0)
    cost_of_equity = risk_free + beta * EQUITY_PREMIUM
    equity_value = (market or {}).get("market_cap")
    debt = now["Total debt"] if pd.notna(now["Total debt"]) else 0.0
    weight_debt = debt / (debt + equity_value) if equity_value else 0.0
    wacc = (1 - weight_debt) * cost_of_equity + weight_debt * cost_of_debt * (1 - tax)

    return {
        "revenue": revenue,
        "growth": round(_clip(growth, -0.05, 0.25), 3),
        "margin": round(_clip(margin, -0.10, 0.50), 3),
        # Long-term growth around inflation; less for a shrinking business.
        "terminal_growth": 0.01 if growth < 0 else 0.025,
        "discount_rate": round(_clip(wacc, 0.06, 0.15), 4),
        "beta": beta, "cost_of_equity": cost_of_equity, "cost_of_debt": cost_of_debt,
        "weight_debt": weight_debt, "tax": tax, "tax_source": tax_source,
        "cash_flow_steps": steps, "cash_flow": fcf,
        # If debt isn't reported, count only the cash (or nothing if that's
        # missing too).
        "net_debt": (now["Net debt"] if pd.notna(now["Net debt"])
                     else -now["Cash"] if pd.notna(now["Cash"]) else 0.0),
        "debt_known": bool(pd.notna(now["Net debt"])),
        "shares": _shares(n, market),
    }


def _shares(n, market):
    """Shares in issue: market value / share price if available, else diluted shares."""
    if market and market.get("market_cap") and market.get("price"):
        return market["market_cap"] / market["price"]
    return n.get("diluted_shares")


def run_dcf(revenue, growth, margin, terminal_growth, discount_rate, net_debt, shares):
    """
    The DCF itself. Returns the projection table and the valuation, or None
    if the discount rate isn't above the long-term growth rate (the formula
    for the terminal value only works if it is).
    """
    if discount_rate <= terminal_growth:
        return None
    rows, sales = [], revenue
    for year in range(1, YEARS + 1):
        sales *= 1 + growth
        fcf = sales * margin
        factor = 1 / (1 + discount_rate) ** year
        rows.append({"Year": year, "Revenue": sales, "Free cash flow": fcf,
                     "Discount factor": factor, "Present value": fcf * factor})
    projection = pd.DataFrame(rows)

    final_fcf = projection["Free cash flow"].iloc[-1]
    terminal_value = final_fcf * (1 + terminal_growth) / (discount_rate - terminal_growth)
    terminal_pv = terminal_value / (1 + discount_rate) ** YEARS
    enterprise = projection["Present value"].sum() + terminal_pv
    equity = enterprise - net_debt
    return {
        "projection": projection,
        "pv_cash_flows": projection["Present value"].sum(),
        "terminal_value": terminal_value, "terminal_pv": terminal_pv,
        "terminal_share": terminal_pv / enterprise if enterprise > 0 else None,
        "enterprise_value": enterprise, "equity_value": equity,
        "per_share": equity / shares if shares else None,
    }


def implied_growth(price, revenue, margin, terminal_growth, discount_rate, net_debt, shares):
    """
    Reverse DCF: the yearly revenue growth (years 1-5) that, with the other
    assumptions, would make the model value equal today's share price. In
    other words, what the market price is "pricing in".
    """
    if not price or not shares:
        return None

    def gap(g):
        result = run_dcf(revenue, g, margin, terminal_growth, discount_rate, net_debt, shares)
        return result["per_share"] - price if result else None

    low, high = -0.30, 0.80
    if gap(low) is None or gap(low) > 0 or gap(high) < 0:
        return None  # no growth rate in a sensible range matches the price
    for _ in range(60):  # halve the range each time (bisection)
        mid = (low + high) / 2
        if gap(mid) < 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def sensitivity(revenue, growth, margin, terminal_growth, discount_rate, net_debt, shares):
    """
    Value per share for discount rates and long-term growth rates around the
    chosen ones: a standard way to show how much the answer depends on them.
    """
    rates = [discount_rate + d for d in (-0.01, -0.005, 0, 0.005, 0.01)]
    growths = [terminal_growth + d for d in (-0.01, -0.005, 0, 0.005, 0.01)]
    table = {}
    for g in growths:
        column = []
        for r in rates:
            result = run_dcf(revenue, growth, margin, g, r, net_debt, shares)
            column.append(result["per_share"] if result else None)
        table[f"{g:.1%}"] = column
    return pd.DataFrame(table, index=[f"{r:.1%}" for r in rates])


def scenarios(revenue, growth, margin, terminal_growth, discount_rate, net_debt, shares):
    """
    Bear, base and bull cases. The base case is the chosen assumptions; the
    others move growth, margin and the discount rate together, in the
    direction that hurts or helps. Long-term growth stays the same. None if
    the margin isn't positive: faster growth would then only mean bigger
    losses, so the cases wouldn't make sense.
    """
    if margin <= 0:
        return None
    rows = []
    for name, sign in (("Bear", -1), ("Base", 0), ("Bull", 1)):
        g = growth + sign * CASE_GROWTH
        m = margin + sign * CASE_MARGIN * abs(margin)
        r = discount_rate - sign * CASE_RATE
        result = run_dcf(revenue, g, m, terminal_growth, r, net_debt, shares)
        rows.append({"Case": name, "Growth": g, "Margin": m, "Discount rate": r,
                     "Enterprise value": result["enterprise_value"] if result else None,
                     "Per share": result["per_share"] if result else None})
    return pd.DataFrame(rows)
