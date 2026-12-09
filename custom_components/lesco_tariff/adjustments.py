"""Dated, verified NEPRA fuel adjustments, independent of live LESCO scraping."""
from datetime import date

FFCA_SOURCE = "https://nepra.org.pk/tariff/Tariff/Notifications/2026/12%20Dec/SRO2353%28I%292026%20FFCA%20XWDISCOs%20Oct-2026%20to%20Dec-2026%20Dated%2008-12-2026.PDF"
FFCA_SRO = "2353(I)/2026"
FFCA_START = date(2026, 12, 1)
FFCA_END = date(2027, 3, 1)  # exclusive; February 2027 is last billing month
FFCA_RATE = 2.86


def fuel_adjustment(billing_date, exempt=False):
    """Return (control period active, applicable FFCA rate).

    SRO 2353(I)/2026, 8 December 2026, paragraph 33(i)-(iii):
    use units billed in the applicable month and suppress ordinary FCA.
    No category-specific exemption is enumerated in that order. Consumer
    exemptions/court orders must be verified on the bill and can be overridden.
    """
    active = FFCA_START <= billing_date < FFCA_END
    return active, FFCA_RATE if active and not exempt else 0.0
