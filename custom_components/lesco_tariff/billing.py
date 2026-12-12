"""Profile-specific billing estimates. Verify inputs against the official invoice."""
import math
from datetime import datetime
from zoneinfo import ZoneInfo
from .const import PROFILES
from .adjustments import fuel_adjustment

DEFAULTS = {
    "billing_enabled": False, "apply_reviewed_charges": True, "gst_pct": 18.0, "fc_per_kwh": -1.0,
    "fca_per_kwh": 0.0, "ffca_exempt": False, "qta_per_kwh": 0.0, "duty_pct": 0.0,
    "duty_per_kwh": 0.0, "fixed_per_kw": -1.0, "fixed_per_month": -1.0,
    "demand_basis": "auto", "minimum_bill": -1.0, "phase": "single",
    "sanctioned_kw": 0.0, "mdi_kw": 0.0, "peak_kwh": 0.0,
    "off_peak_kwh": 0.0, "fca_kwh": -1.0, "qta_kwh": -1.0,
    "non_atl": False, "income_tax_mode": "auto", "further_tax_pct": 0.0,
    "extra_tax_pct": 0.0, "retailer_tax_pct": 0.0,
    "prior_slab_rate": -1.0, "tv_fee": 0.0, "other_bill_amount": 0.0,
    "other_taxable_amount": 0.0, "income_tax_override": -1.0,
}
PRICE_FIELDS = ("estimated_current_rate", "estimated_peak_rate", "estimated_off_peak_rate",
                "estimated_flat_rate")
MONEY_FIELDS = ("estimated_energy_charge", "estimated_fc_charge", "estimated_fca_charge",
                "estimated_ffca_charge", "estimated_qta_charge", "estimated_fixed_charge", "estimated_duty",
                "estimated_gst", "estimated_income_tax", "estimated_other_charges",
                "estimated_further_tax", "estimated_extra_tax", "estimated_retailer_tax",
                "estimated_minimum_topup", "estimated_monthly_bill")
ALL_FIELDS = PRICE_FIELDS + MONEY_FIELDS + ("estimated_average_rate", "billable_kw", "billing_status", "ffca_rate")

# Per-consumer monthly fixed amount, PKR/kW, demand basis, minimum charge.
# February 2026 SRO 279 and uniform tariff guide; ambiguous demand bases
# (agriculture, temporary residential) are explicit estimates and overridable.
FIXED = {
    "a1_tou": (0,675,"half_mdi",0),
    "a1_lifeline_50": (0,0,"none",0),
    "a1_lifeline_100": (0,0,"none",0),
    "a1_protected_100": (0,200,"sanctioned",0),
    "a1_protected_200": (0,300,"sanctioned",0),
    "a1_prepaid": (0,675,"sanctioned",0),
    "a2_small": (1000,0,"none",0),
    "a2_large": (0,1250,"quarter_mdi",0),
    "a2_tou": (0,1250,"quarter_mdi",0),
    "a2_ev": (0,0,"none",0),
    "a2_prepaid": (0,1250,"quarter_mdi",0),
    "a3": (1000,0,"none",0), "a3_prepaid": (1000,0,"none",0),
    "b1_flat": (1000,0,"none",0), "b1_tou": (1000,0,"none",0),
    "b2_flat": (0,1250,"quarter_mdi",0), "b2_tou": (0,1250,"quarter_mdi",0),
    "b3_tou": (0,1250,"quarter_mdi",0), "b4_tou": (0,1250,"quarter_mdi",0),
    "b_prepaid": (0,1250,"quarter_mdi",0),
    "c1_small": (2000,0,"none",0),
    "c1_flat": (0,1250,"quarter_mdi",0), "c2_flat": (0,1250,"quarter_mdi",0),
    "c3_flat": (0,1250,"quarter_mdi",0), "c1_tou": (0,1250,"quarter_mdi",0),
    "c2_tou": (0,1250,"quarter_mdi",0), "c3_tou": (0,1250,"quarter_mdi",0),
    "c_prepaid": (0,1250,"quarter_mdi",0),
    "d1_flat": (0,0,"none",2000), "d2_flat": (0,400,"sanctioned",2000),
    "d1_tou": (0,400,"sanctioned",2000), "d2_tou": (0,400,"sanctioned",2000),
    "d_prepaid": (0,400,"sanctioned",2000),
    "e1_residential": (0,675,"sanctioned",0),
    "e1_commercial": (5000,0,"none",0), "e2_industrial": (5000,0,"none",0),
    "g": (2000,0,"none",0), "h": (2000,0,"none",0),
    "custom_flat": (0,0,"none",0), "custom_tou": (0,0,"none",0),
}
for slab, charge in zip(("100","200","300","400","500","600","700","above_700"),
                        (275,300,350,400,500,675,675,675), strict=True):
    FIXED["a1_unprotected_" + slab] = (0,charge,"sanctioned",0)
for key in PROFILES:
    if key.startswith("f_"):
        per_month, per_kw, basis, minimum = FIXED[key[2:]]
        FIXED[key] = (per_month * 1.25, per_kw * 1.25, basis, minimum)

def values(settings):
    return {**DEFAULTS, **{k: settings[k] for k in DEFAULTS if k in settings}}

def validate_settings(settings):
    v = values(settings)
    for k, default in DEFAULTS.items():
        if isinstance(default, float):
            if not math.isfinite(v[k]):
                return False
            if default == -1.0 and -1 < v[k] < 0:
                return False
    return True

def income_tax(amount, mode, non_atl):
    amount = max(0, amount)
    if mode == "domestic":
        return amount * .075 if non_atl and amount >= 25000 else 0
    if mode in ("commercial", "industrial"):
        if amount <= 500:
            return 0
        if amount <= 20000:
            return amount * .10
        return 1950 + (amount - 20000) * (.12 if mode == "commercial" else .05)
    return 0

def tax_mode(profile):
    if profile.startswith("a1_") or profile == "e1_residential":
        return "domestic"
    if profile.startswith("a2_") or profile == "e1_commercial":
        return "commercial"
    if profile.startswith(("b","f_")) or profile == "e2_industrial":
        return "industrial"
    return "none"  # other connection classifications must be confirmed manually

def estimate(settings, high, low, is_peak, billing_date=None, rules=None):
    data = dict.fromkeys(ALL_FIELDS)
    v = values(settings)
    rules = (rules or {}) if v["apply_reviewed_charges"] else {}
    # Explicit monthly inputs and non-default user overrides remain intact.
    for key in ("gst_pct","duty_pct","duty_per_kwh","fc_per_kwh","fixed_per_kw",
                "fixed_per_month","minimum_bill","demand_basis","further_tax_pct","extra_tax_pct","retailer_tax_pct"):
        if key in rules and v[key] == DEFAULTS[key]:
            v[key] = rules[key]["value"]
    profile = settings["profile"]
    billing_date = billing_date or datetime.now(ZoneInfo("Asia/Karachi")).date()
    active, ffca_rate = fuel_adjustment(billing_date, v["ffca_exempt"])
    if "ffca" in rules:
        active, ffca_rate = True, 0.0 if v["ffca_exempt"] else rules["ffca"]["value"]
    data["ffca_rate"] = ffca_rate
    if "qta" in rules:
        v["qta_per_kwh"] = rules["qta"]["value"]
    # The notified FFCA replaces ordinary monthly FCA even when exempt.
    fca_rate = 0.0 if active else rules.get("fca", {}).get("value", v["fca_per_kwh"])
    if not v["billing_enabled"]:
        data["billing_status"] = "disabled"
        return data
    life = profile.startswith("a1_lifeline")
    prepaid = profile.endswith("_prepaid")
    # FC default is illustrative outside standard consumers; override from bill.
    fc_rate = v["fc_per_kwh"] if v["fc_per_kwh"] >= 0 else (0 if life or profile == "a2_ev" else 3.23)
    gst = v["gst_pct"] / 100
    duty = v["duty_pct"] / 100
    extra = (v["further_tax_pct"] + v["extra_tax_pct"]) / 100
    adjustment = settings.get("adjustment", 0.0)
    def marginal(base):
        taxable = (base + adjustment + base * duty + v["duty_per_kwh"] +
                   fc_rate + fca_rate + ffca_rate + v["qta_per_kwh"])
        return round(taxable + max(0, taxable) * (gst + extra), 4)
    data["estimated_current_rate"] = marginal(high if is_peak or low is None else low)
    if low is None:
        data["estimated_flat_rate"] = marginal(high)
    else:
        data.update(estimated_peak_rate=marginal(high), estimated_off_peak_rate=marginal(low))
    monthly, per_kw, basis, minimum = FIXED[profile]
    if life:
        minimum = 150 if v["phase"] == "three" else 75
    # Existing explicit 675 setting in v1.2 was residential-specific;
    # apply it only to the original TOU profile unless user changes it.
    per_kw = v["fixed_per_kw"] if v["fixed_per_kw"] >= 0 else per_kw
    monthly = v["fixed_per_month"] if v["fixed_per_month"] >= 0 else monthly
    basis = v["demand_basis"] if v["demand_basis"] != "auto" else basis
    minimum = v["minimum_bill"] if v["minimum_bill"] >= 0 else minimum
    if per_kw and v["sanctioned_kw"] <= 0 and basis != "mdi":
        data["billing_status"] = "sanctioned_load_required"
        return data
    if per_kw and basis == "none":
        data["billing_status"] = "select_demand_basis"
        return data
    peak, off = v["peak_kwh"], v["off_peak_kwh"]
    units = peak + off
    energy = units * high if low is None else peak * high + off * low
    # Selected residential slab is a billing-period category, not automatic eligibility.
    if profile.startswith(("a1_lifeline_", "a1_protected_", "a1_unprotected_")) and units:
        band = profile.rsplit("_", 1)[-1]
        lower = 700 if band == "700" and profile.endswith("above_700") else (
            50 if life and band == "100" else max(0, int(band) - 100))
        upper = float("inf") if profile.endswith("above_700") else int(band)
        if not lower < units <= upper:
            data["billing_status"] = "selected_slab_does_not_match_units"
            return data
    if profile == "a1_protected_200":
        previous = v["prior_slab_rate"]
        if previous < 0:
            if high != PROFILES[profile][1] or settings.get("override_rates"):
                data["billing_status"] = "previous_protected_slab_rate_required"
                return data
            previous = PROFILES["a1_protected_100"][1]
        energy = min(units,100) * previous + max(0,units-100) * high
    fc = units * fc_rate
    fca = (units if v["fca_kwh"] == -1 else v["fca_kwh"]) * fca_rate
    ffca = units * ffca_rate
    qta = (units if v["qta_kwh"] == -1 else v["qta_kwh"]) * v["qta_per_kwh"]
    load, mdi = v["sanctioned_kw"], v["mdi_kw"]
    billable = {"none":0, "sanctioned":load, "half_mdi":max(load/2,mdi),
                "quarter_mdi":max(load/4,mdi), "mdi":mdi}[basis]
    fixed = monthly + billable * per_kw
    topup = max(0, minimum - (energy + fixed))
    ed = energy * duty + units * v["duty_per_kwh"]
    taxable = energy + units * adjustment + fc + fca + ffca + qta + fixed + ed + topup + v["other_taxable_amount"]
    sales_tax = max(0,taxable) * gst
    further = max(0,taxable) * v["further_tax_pct"] / 100
    extra_tax = max(0,taxable) * v["extra_tax_pct"] / 100
    other = v["tv_fee"] + v["other_bill_amount"]
    pre_retail = taxable + sales_tax + further + extra_tax + other
    retailer = max(0,pre_retail) * v["retailer_tax_pct"] / 100
    before_income_tax = pre_retail + retailer
    mode = tax_mode(profile) if v["income_tax_mode"] == "auto" else v["income_tax_mode"]
    it = v["income_tax_override"] if v["income_tax_override"] >= 0 else income_tax(before_income_tax,mode,v["non_atl"])
    total = before_income_tax + it
    data.update(estimated_energy_charge=round(energy,2), estimated_fc_charge=round(fc,2),
                estimated_fca_charge=round(fca,2), estimated_ffca_charge=round(ffca,2), estimated_qta_charge=round(qta,2),
                estimated_fixed_charge=round(fixed,2), estimated_minimum_topup=round(topup,2),
                estimated_duty=round(ed,2), estimated_gst=round(sales_tax,2),
                estimated_further_tax=round(further,2), estimated_extra_tax=round(extra_tax,2),
                estimated_retailer_tax=round(retailer,2), estimated_income_tax=round(it,2),
                estimated_other_charges=round(other + units*adjustment + v["other_taxable_amount"],2),
                estimated_monthly_bill=round(total,2), billable_kw=round(billable,3),
                estimated_average_rate=round(total/units,4) if units else None,
                billing_status="estimate_check_exemptions" if life or prepaid or profile.startswith(("d","custom","f_")) else "estimate")
    return data
