# LESCO Electricity Tariff

Unofficial Home Assistant integration for Lahore Electric Supply Company tariff prices and seasonal peak hours. No credentials or cloud service required. Not affiliated with LESCO, NEPRA or Home Assistant.

## Installation

Add `yousaf465/ha-lesco-tariff` as a custom Integration repository in Home Assistant Marketplace (where available) or HACS. Install, restart Home Assistant, then Settings → Devices & services → Add integration → LESCO Electricity Tariff.

Manual installation: copy `custom_components/lesco_tariff` into your Home Assistant configuration directory's `custom_components` folder. Restart and add the integration through the UI.

Select the exact tariff category printed on your bill. The default is A-1 residential TOU, not automatic eligibility determination. Rates may be changed through integration options. Non-TOU slab selection is manual; this is not an exact multi-slab bill calculator.

## Data and scope

Bundled base variable rates are from [NEPRA SRO 279(I)/2026, 12 February 2026](https://nepra.org.pk/tariff/Tariff/Notifications/2026/02%20Feb/S.R.O.%20279%281%292026%20dated%2012-02-2026.pdf), cross-checked with [IESCO's tariff guide](https://www.iesco.com.pk/tariff-guide). The [requested LESCO page](https://www.lesco.gov.pk/ElectricityTariffs) was inaccessible during preparation. Check your bill and current [NEPRA LESCO notifications](https://nepra.org.pk/tariff/Distribution%20LESCO.php).

Seasonal schedule (Asia/Karachi, peak start inclusive and end exclusive):

| Months | Peak hours |
|---|---|
| Dec–Feb | 17:00–21:00 |
| Mar–May | 18:00–22:00 |
| Jun–Aug | 19:00–23:00 |
| Sep–Nov | 18:00–22:00 |

Residential TOU: 46.85 peak / 34.53 off-peak PKR/kWh. 47 profiles include residential, commercial, industrial, bulk, agriculture, temporary, public lighting, industrial residential colonies and custom rates.

Rates are bundled snapshots, not live updates. A review reminder turns on 2027-01-01, not a legal expiry. No tax, FCA, QTA, fixed charges, net metering or full bill calculation is included. Optional manual per-kWh adjustment approximates known variable surcharges.

## Entities

Default IDs may vary; verify in your installation.

| Entity | Meaning |
|---|---|
| sensor.lesco_current_rate | Active price + adjustment (PKR/kWh) |
| sensor.lesco_base_rate | Active unadjusted variable charge |
| sensor.lesco_peak_rate | TOU peak base price |
| sensor.lesco_off_peak_rate | TOU off-peak base price |
| sensor.lesco_flat_rate | Selected flat base price |
| sensor.lesco_peak_period | Peak / off_peak |
| sensor.lesco_active_tariff | Peak / off_peak / flat |
| sensor.lesco_peak_start | Today's peak start |
| sensor.lesco_peak_end | Today's peak end |
| sensor.lesco_next_peak_schedule_change | Next start or end |
| sensor.lesco_tariff_profile | Selected category |
| binary_sensor.lesco_peak_hours | On in peak window |
| binary_sensor.lesco_tariff_review_due | Tariff review reminder |

## Energy dashboard

Set Home Assistant currency to PKR. Under Settings → Dashboards → Energy → Grid consumption, add an imported-energy sensor in kWh and select the option to use an entity with the current price. Select the LESCO Current rate sensor. This estimates variable energy cost only. Requires a separate compatible energy meter.

## Automation

Use binary_sensor.lesco_peak_hours as a state trigger for nonessential loads. Do not use for medical, safety-critical or essential equipment.

## Development

Run `python -m unittest discover -s tests -v` and `python -m compileall -q custom_components`. Home Assistant runtime testing and catalog approval are still required.

License: Apache-2.0.
