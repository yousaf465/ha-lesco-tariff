"""Residential A-1 TOU billing estimates; no claim of exact statutory invoice."""
import math

# Published residential TOU fixed charge and commonly applicable taxes.
# FCA and QTA vary by notified billing month; zero means not entered.
DEFAULTS = {
    "billing_enabled": False,
    "gst_pct": 18.0,
    "fc_per_kwh": 3.23,
    "fca_per_kwh": 0.0,
    "qta_per_kwh": 0.0,
    "duty_pct": 0.0,
    "fixed_per_kw": 675.0,
    "sanctioned_kw": 0.0,
    "mdi_kw": 0.0,
    "peak_kwh": 0.0,
    "off_peak_kwh": 0.0,
    "fca_kwh": -1.0,
    "non_atl": False,
    "tv_fee": 0.0,
    "other_bill_amount": 0.0,
}
PRICE_FIELDS = ("estimated_current_rate", "estimated_peak_rate", "estimated_off_peak_rate")
MONEY_FIELDS = ("estimated_energy_charge", "estimated_fc_charge", "estimated_fca_charge",
                "estimated_qta_charge", "estimated_fixed_charge", "estimated_duty",
                "estimated_gst", "estimated_income_tax", "estimated_other_charges",
                "estimated_monthly_bill")
ALL_FIELDS = PRICE_FIELDS + MONEY_FIELDS + ("estimated_average_rate", "billable_kw")


def values(settings):
    return {**DEFAULTS, **{k: settings[k] for k in DEFAULTS if k in settings}}


def validate_settings(settings):
    v = values(settings)
    return all(math.isfinite(v[k]) for k in DEFAULTS if k not in ("billing_enabled", "non_atl"))


def estimate(settings, high, low, is_peak):
    """Return separate marginal price and manually parameterized bill forecast.

    Model: GST applies to energy, FC, FCA, QTA, fixed charge and duty.
    Other charges/credits are treated as post-tax amounts. Non-ATL tax uses
    estimated pre-income-tax bill threshold. FCA units can be from a prior period.
    No tax defaults are imposed on other tariff categories.
    """
    data = dict.fromkeys(ALL_FIELDS)
    v = values(settings)
    if settings["profile"] != "a1_tou" or not v["billing_enabled"]:
        return data
    gst = v["gst_pct"] / 100
    duty = v["duty_pct"] / 100
    adjustment = settings.get("adjustment", 0.0)
    def marginal(base):
        return round((base + adjustment + base * duty + v["fc_per_kwh"]
                      + v["fca_per_kwh"] + v["qta_per_kwh"]) * (1 + gst), 4)
    data.update(estimated_peak_rate=marginal(high), estimated_off_peak_rate=marginal(low),
                estimated_current_rate=marginal(high if is_peak else low))
    # Unknown sanctioned load: do not present an incomplete bill as a total.
    if v["sanctioned_kw"] <= 0:
        return data
    peak, off = v["peak_kwh"], v["off_peak_kwh"]
    units = peak + off
    energy = peak * high + off * low
    fc = units * v["fc_per_kwh"]
    fca = (units if v["fca_kwh"] == -1 else v["fca_kwh"]) * v["fca_per_kwh"]
    qta = units * v["qta_per_kwh"]
    billable = max(v["sanctioned_kw"] / 2, v["mdi_kw"])
    fixed = billable * v["fixed_per_kw"]
    ed = energy * duty
    taxable = energy + units * adjustment + fc + fca + qta + fixed + ed
    sales_tax = max(0.0, taxable) * gst
    other = v["tv_fee"] + v["other_bill_amount"]
    before_income_tax = taxable + sales_tax + other
    income_tax = before_income_tax * 0.075 if v["non_atl"] and before_income_tax >= 25000 else 0.0
    total = before_income_tax + income_tax
    data.update(estimated_energy_charge=round(energy, 2), estimated_fc_charge=round(fc, 2),
                estimated_fca_charge=round(fca, 2), estimated_qta_charge=round(qta, 2),
                estimated_fixed_charge=round(fixed, 2), estimated_duty=round(ed, 2),
                estimated_gst=round(sales_tax, 2), estimated_income_tax=round(income_tax, 2),
                estimated_other_charges=round(other + units * adjustment, 2),
                estimated_monthly_bill=round(total, 2), billable_kw=round(billable, 3),
                estimated_average_rate=round(total / units, 4) if units else None)
    return data
