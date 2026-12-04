# LESCO Electricity Tariff

<img src="custom_components/lesco_tariff/brand/icon.png" alt="LESCO Electricity Tariff integration icon" width="128">

Unofficial Home Assistant integration for Lahore Electric Supply Company tariff prices and seasonal peak hours. No credentials required; automatic checks use the official LESCO website, with offline fallback. Not affiliated with LESCO, NEPRA or Home Assistant.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=yousaf465&repository=ha-lesco-tariff&category=integration)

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

Bundled rates serve as the initial fallback. Version 1.1.x attempts live updates. Version 1.1.1 is the first catalog-targeted full release; the live website parser remains experimental. The tested bundled/cached fallback is the supported baseline. Minimum tested Home Assistant version: 2026.11.0. A review reminder turns on 2027-01-01, not a legal expiry. The original base-rate sensors exclude taxes, FCA, QTA and fixed charges. Optional residential TOU estimates are available from v1.2.0; net metering and exact invoice reconciliation are not supported. Optional manual per-kWh adjustment approximates known variable surcharges.

## Automatic updates (experimental)

At startup and every six hours, the integration attempts to fetch https://www.lesco.gov.pk/ElectricityTariffs. It accepts only explicitly dated, unambiguous HTML tariff tables with the selected category and clearly labelled PKR/kWh variable charge columns. The actual LESCO page was inaccessible during development, so its real HTML format is not verified; linked PDFs, redirects, complex tables and undated schedules are rejected rather than guessed. Rates older than the bundled or stored version, future-effective tariffs and conflicting same-date changes are rejected. This does not fetch peak-hour schedule changes.

On failure, the last successfully validated rate for the selected profile is retained in Home Assistant storage across restarts. If no valid cache exists, bundled rates are used. A persistent notification with a stable ID explains the fallback and is dismissed after recovery. Existing energy sensors remain available. Manual rate overrides take precedence and disable automatic checks. Automatic checks can also be disabled in integration options.

Additional entities: sensor.lesco_tariff_data_source (live/cached/bundled/manual), sensor.lesco_last_tariff_check, sensor.lesco_last_successful_tariff_update, sensor.lesco_tariff_effective_date, sensor.lesco_tariff_update_error, binary_sensor.lesco_using_stored_tariff. Entity IDs may vary. Last successful update is unavailable until the first valid live download.

## Residential TOU tax and bill estimates (v1.2.0)

Open Settings → Devices & services → LESCO → Configure. Enable residential TOU tax-inclusive estimates. This feature is deliberately limited to A-1 Residential TOU (e.g. A-1b(03)T); other profiles retain their original base-rate calculations. Existing current/base rate entities are unchanged.

Defaults: GST 18%, FC/DSS 3.23 PKR/kWh, fixed charge 675 PKR/kW/month, Punjab domestic duty and TV fee zero. Verify these against the applicable invoice. FCA and QTA default to zero (not entered) rather than a stale or proposed adjustment; enter the signed rates notified for your billing period. Enter FCA-eligible units separately when they relate to a previous billing cycle, or -1 to assume the same units. The legacy per-kWh adjustment must not duplicate FCA, QTA or FC.

For the Energy Dashboard use `sensor.lesco_estimated_current_rate_with_taxes` if you want estimated marginal electricity costs including GST and variable charges. It excludes fixed monthly charges, post-tax amounts and threshold-based income tax. Existing `sensor.lesco_current_rate` stays backward-compatible. The estimate spreads FCA across current units only for the marginal forecast; the monthly estimate can use the actual applicable FCA units.

For a monthly bill estimate enter sanctioned load, current/estimated MDI, peak and off-peak kWh manually. Billable demand = max(50% sanctioned load, MDI). GST is estimated on the energy, fixed, duty and variable adjustment subtotal; optional domestic non-ATL income tax is estimated as 7.5% of the pre-income-tax total if at least PKR 25,000. Other post-tax charges/credits can be entered separately. The total and average price sensors are estimates, not an official bill; no automatic meter readings, tax eligibility lookup, arrears, net metering, or automatic FCA/QTA retrieval. If sanctioned load is unknown (0), monthly totals are unavailable. Update the cycle inputs on each bill. Check separate tax treatment, exemptions and rounding on your actual invoice.

Additional sensors include estimated peak/off-peak/current rates with taxes, energy charge, FC, FCA, QTA, duty, GST, income tax, fixed monthly charge, other charges, estimated monthly bill, average cost per unit, and billable demand. Entity IDs depend on your installation.

References: [NEPRA LESCO tariff notifications](https://nepra.org.pk/tariff/Distribution%20LESCO.php), [FBR withholding tax rate cards](https://www.fbr.gov.pk/withholding-tax-rate-card/174298/174301), [FBR sales tax law](https://www.ipv6.fbr.gov.pk/categ/sales-tax-act/301), [National Assembly debt servicing surcharge response](https://www.na.gov.pk/uploads/documents/6afd50126e751_906.pdf), [Punjab energy laws](https://energy.punjab.gov.pk/governing_laws_and_policies). The calculation uses a simplified tax model; reconcile against your invoice.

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
