"""Unlevered, pre-income-tax cash flow with working capital retained at year five."""

from dataclasses import dataclass, replace
from math import ceil


@dataclass(frozen=True)
class LaunchInputs:
    selling_price: float
    gst: float
    procurement: float
    duty: float
    channel_fee: float
    logistics: float
    marketing: float
    warranty: float
    fixed_monthly: float
    monthly_units: int
    inventory_months: float
    receivable_months: float
    startup_cost: float
    growth: float


def evaluate(inputs):
    net_price = inputs.selling_price / (1 + inputs.gst)
    landed = inputs.procurement * (1 + inputs.duty)
    gross = net_price - landed
    channel_cost = net_price * inputs.channel_fee
    warranty_cost = net_price * inputs.warranty
    contribution = gross - channel_cost - warranty_cost - inputs.logistics - inputs.marketing
    operating_monthly = contribution * inputs.monthly_units - inputs.fixed_monthly
    break_even = ceil(inputs.fixed_monthly / contribution) if contribution > 0 else None
    inventory = ceil(inputs.monthly_units * inputs.inventory_months)
    working_capital = inventory * landed + net_price * inputs.monthly_units * inputs.receivable_months
    initial = working_capital + inputs.startup_cost
    cumulative = -initial
    previous_capital = working_capital
    payback = None
    rows = []
    for offset, year in enumerate(range(2027, 2032)):
        monthly_units = inputs.monthly_units * (1 + inputs.growth) ** offset
        capital = (ceil(monthly_units * inputs.inventory_months) * landed
                   + monthly_units * inputs.receivable_months * net_price)
        operating = 12 * (monthly_units * contribution - inputs.fixed_monthly)
        cash = operating - (capital - previous_capital)
        if initial > 0 and payback is None and cumulative < 0 <= cumulative + cash:
            payback = 12 * (offset - cumulative / cash)
        cumulative += cash
        previous_capital = capital
        rows.append({"Year": year, "Units": monthly_units * 12, "Operating profit INR": operating,
                     "Working capital INR": capital, "Cash flow INR": cash, "Cumulative INR": cumulative})
    return {
        "net_price": net_price, "landed": landed, "gross": gross, "contribution": contribution,
        "operating_monthly": operating_monthly, "break_even": break_even, "inventory": inventory,
        "working_capital": working_capital, "initial": initial, "roi": cumulative / initial if initial else None,
        "channel_cost": channel_cost, "warranty_cost": warranty_cost,
        "payback_months": payback, "years": rows,
    }


def sensitivity(inputs):
    rows = []
    for field in ("selling_price", "procurement", "monthly_units"):
        for change in (-0.1, 0.1):
            value = getattr(inputs, field) * (1 + change)
            if field == "monthly_units":
                value = round(value)
            result = evaluate(replace(inputs, **{field: value}))
            rows.append({"Input": field, "Change": change, "Contribution INR": result["contribution"],
                         "Monthly operating profit INR": result["operating_monthly"],
                         "Five-year ROI": result["roi"], "Break-even units": result["break_even"],
                         "Payback months": result["payback_months"]})
    return rows


def scenario_comparison(inputs, swing, *, adjustments=None):
    """Stress base assumptions with equal reverse movements in procurement cost."""
    summary = []
    cash_flows = []
    for name, direction in (("Conservative", -1), ("Base", 0), ("Optimistic", 1)):
        change = swing * direction
        price, cost, volume = (adjustments or {}).get(name, (change, -change, change))
        case = replace(
            inputs,
            selling_price=inputs.selling_price * (1 + price),
            procurement=inputs.procurement * (1 + cost),
            monthly_units=round(inputs.monthly_units * (1 + volume)),
        )
        result = evaluate(case)
        summary.append({
            "Scenario": name, "Price incl. GST (INR)": case.selling_price, "Procurement per unit (INR)": case.procurement,
            "Monthly units": case.monthly_units, "Break-even units": result["break_even"],
            "Monthly operating profit (INR)": result["operating_monthly"],
            "Five-year cash ROI": result["roi"],
        })
        cash_flows.extend({**row, "Scenario": name} for row in result["years"])
    return summary, cash_flows
