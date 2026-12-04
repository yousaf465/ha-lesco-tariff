"""LESCO tariff constants and published base prices."""
DOMAIN = "lesco_tariff"
SOURCE = "https://nepra.org.pk/tariff/Tariff/Notifications/2026/02%20Feb/S.R.O.%20279%281%292026%20dated%2012-02-2026.pdf"
SCHEDULE_DATE = "2026-02-12"
PROFILES = {
    "a1_tou": ("A-1 Residential TOU", 46.85, 34.53),
    "a1_lifeline_50": ("A-1 Lifeline 0–50 kWh", 3.95, None),
    "a1_lifeline_100": ("A-1 Lifeline 51–100 kWh", 7.74, None),
    "a1_protected_100": ("A-1 Protected 0–100 kWh", 10.54, None),
    "a1_protected_200": ("A-1 Protected 101–200 kWh", 13.01, None),
    "a1_unprotected_100": ("A-1 Unprotected 0–100 kWh", 22.44, None),
    "a1_unprotected_200": ("A-1 Unprotected 101–200 kWh", 28.91, None),
    "a1_unprotected_300": ("A-1 Unprotected 201–300 kWh", 33.10, None),
    "a1_unprotected_400": ("A-1 Unprotected 301–400 kWh", 36.46, None),
    "a1_unprotected_500": ("A-1 Unprotected 401–500 kWh", 38.95, None),
    "a1_unprotected_600": ("A-1 Unprotected 501–600 kWh", 40.22, None),
    "a1_unprotected_700": ("A-1 Unprotected 601–700 kWh", 41.85, None),
    "a1_unprotected_above_700": ("A-1 Unprotected above 700 kWh", 47.20, None),
    "a1_prepaid": ("A-1 Residential prepaid", 42.12, None),
    "a2_small": ("A-2 Commercial below 5 kW", 37.44, None),
    "a2_large": ("A-2 Commercial non-TOU 5 kW and above", 39.76, None),
    "a2_tou": ("A-2 Commercial TOU", 43.82, 35.15),
    "a2_ev": ("A-2 EV charging station", 23.57, None),
    "a2_prepaid": ("A-2 Commercial prepaid", 42.38, None),
    "a3": ("A-3 General services", 42.48, None),
    "b1_flat": ("B-1 Industrial flat", 26.23, None),
    "b1_tou": ("B-1 Industrial TOU", 35.74, 25.48),
    "b2_flat": ("B-2 Industrial flat", 26.16, None),
    "b2_tou": ("B-2 Industrial TOU", 35.68, 22.83),
    "b3_tou": ("B-3 Industrial TOU", 35.68, 23.67),
    "b4_tou": ("B-4 Industrial TOU", 35.68, 23.38),
    "b_prepaid": ("Industrial prepaid", 35.72, None),
    "c1_small": ("C-1 Bulk supply below 5 kW", 43.39, None),
    "c1_flat": ("C-1 Bulk supply flat", 40.63, None),
    "c2_flat": ("C-2 Bulk supply flat", 40.57, None),
    "c3_flat": ("C-3 Bulk supply flat", 40.77, None),
    "c1_tou": ("C-1 Bulk supply TOU", 46.31, 37.54),
    "c2_tou": ("C-2 Bulk supply TOU", 46.31, 36.03),
    "c3_tou": ("C-3 Bulk supply TOU", 46.31, 35.76),
    "c_prepaid": ("Bulk supply prepaid", 44.87, None),
    "d1_flat": ("D-1 SCARP flat", 39.87, None),
    "d2_flat": ("D-2 Agriculture flat", 28.90, None),
    "d1_tou": ("D-1 SCARP TOU", 42.79, 34.71),
    "d2_tou": ("D-2 Agriculture TOU", 29.54, 28.69),
    "d_prepaid": ("Agriculture prepaid", 33.15, None),
    "e1_residential": ("E-1 Temporary residential", 52.89, None),
    "e1_commercial": ("E-1 Temporary commercial", 53.44, None),
    "e2_industrial": ("E-2 Temporary industrial", 42.25, None),
    "g": ("G Public lighting", 42.91, None),
    "h": ("H Industrial residential colonies", 42.10, None),
    "custom_flat": ("Custom flat rate (manual)", 0.0, None),
    "custom_tou": ("Custom TOU rates (manual)", 0.0, 0.0),
}

# Seasonal industrial energy rates are 125% of the corresponding B tariff.
# Fixed-charge multiplier is independently configurable in the billing options.
PROFILES["a3_prepaid"] = ("A-3 General services prepaid", 42.48, None)
for key, (label, high, low) in tuple(PROFILES.items()):
    if key.startswith("b") and key != "b_prepaid":
        PROFILES["f_" + key] = ("F Seasonal " + label, round(high * 1.25, 4),
                                  round(low * 1.25, 4) if low is not None else None)
