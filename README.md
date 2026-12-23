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

Bundled rates serve as the initial fallback. The integration checks for live tariff updates daily and retains validated cached rates when sources are unavailable. HTML and reviewed JSON feed parsing and validation run outside the Home Assistant event loop. The live LESCO website parser remains experimental; bundled and cached rates provide the supported fallback. Minimum tested Home Assistant version: 2026.11.0. A review reminder turns on 2027-01-01, not a legal expiry. The original base-rate sensors exclude taxes, FCA, QTA and fixed charges. Optional all-profile billing estimates are available; net metering and exact invoice reconciliation are not supported. Optional manual per-kWh adjustment approximates known variable surcharges.

## Automatic updates (experimental)

On first setup, then no more than once every 24 hours (whether a request succeeds or fails), the integration attempts to fetch https://www.lesco.gov.pk/ElectricityTariffs. It accepts only explicitly dated, unambiguous HTML tariff tables with the selected category and clearly labelled PKR/kWh variable charge columns. The actual LESCO page was inaccessible during development, so its real HTML format is not verified; linked PDFs, redirects, complex tables and undated schedules are rejected rather than guessed. Rates older than the bundled or stored version, future-effective tariffs and conflicting same-date changes are rejected. Direct HTML parsing only updates base rates. Reviewed data can update peak hours and other supported charges.

The last attempt time is saved before making the HTTP request and persists across reloads and restarts, including failures. An hourly local due-time check makes no HTTP requests before the 24-hour interval expires. If Home Assistant is offline when due, the next startup checks if an attempt is overdue. Existing successful fetch timestamps are migrated; historical failed attempts from older versions were not saved. The Next tariff check sensor shows the earliest due time. On failure, the last successfully validated rate for the selected profile is retained in Home Assistant storage across restarts. If no valid cache exists, bundled rates are used. A persistent notification with a stable ID explains the fallback and is dismissed after recovery. Existing energy sensors remain available. Manual rate overrides take precedence and disable automatic checks. Automatic checks can also be disabled in integration options.

Additional entities: sensor.lesco_tariff_data_source (live/cached/bundled/manual), sensor.lesco_last_tariff_check, sensor.lesco_last_successful_tariff_update, sensor.lesco_tariff_effective_date, sensor.lesco_tariff_update_error, binary_sensor.lesco_using_stored_tariff. Entity IDs may vary. Last successful update is unavailable until the first valid live download.

### Daily NEPRA monitoring and reviewed tariff data

Every 24 hours (including failed attempts), the integration checks the official NEPRA LESCO notification index, LESCO tariff HTML and the repository-maintained data/tariff_updates.json feed. New PDF links on the NEPRA index generate a review notification after the initial baseline; the integration does not interpret arbitrary PDF legal tables or scan documents for amounts. Link monitoring cannot detect a changed PDF at the same URL. Sources may be inaccessible. A source failure preserves the last validated data and reports a diagnostic/notification; other sources are checked independently. Automatic update must be enabled; manual base-rate overrides disable remote updates.

The reviewed feed is data-only, HTTPS from this repository, not an official government endpoint. Maintainers must inspect the gazetted official order before adding records. Schema 1 uses strictly increasing revision, publication date and records with kind, explicit profile IDs, inclusive start, exclusive end (null for permanent non-adjustment records), value, HTTPS official source and order identifier. Supported kinds: base (high/low), peak_hours (12 pairs of integer start/end hours), ffca/fca/qta (dated signed rates), fixed_per_kw, fixed_per_month, minimum_bill, demand_basis, fc_per_kwh, gst_pct, duty_pct, duty_per_kwh, further_tax_pct, extra_tax_pct and retailer_tax_pct. No overlapping periods for a kind/profile, no unknown fields or executable code, no stale or same-revision conflicting content. Future records activate at Pakistan midnight. Explicit non-default charge settings override reviewed defaults; reviewed FCA/QTA take precedence while active unless Apply reviewed official charge updates is off. FCA/QTA eligible units remain manual (default assumes current units); FFCA suppresses ordinary FCA. Changes to tax formulas, new tariff structures, exceptions, or unsupported PDFs require a reviewed code release. Feed schema validation is not proof that an official source supports a value: maintainers must verify provenance. Do not remove still-applicable records in future revisions. Data-only updates do not require reinstalling the integration.

Diagnostics: Reviewed tariff data revision, NEPRA check status, Reviewed tariff feed status; source links appear in estimated sensor attributes. Feed revision 2 includes NEPRA [SRO 2356(I)/2026, 9 December 2026](https://nepra.org.pk/tariff/Tariff/Notifications/2026/12%20Dec/SRO%202356%28I%29-2026%20Dated%2009-12-2026.pdf): QTA PKR 1.1948/kWh for December 2026–February 2027, zero for lifeline and prepaid profiles. For incremental-package units enter only eligible units in QTA units; for marginal pricing of exempt incremental units or court-ordered exemptions disable reviewed charges and configure applicable manual rates. Bills issued before notification may recover the charge in a subsequent month; reconcile manually. No new rate has been inferred from inaccessible pages.

## All-consumer tax and bill estimates

Settings → Devices & services → LESCO → Configure → Enable tax-inclusive billing estimates. All existing tariff profiles, prepaid general services and seasonal industrial variants are supported. For special contracts/railway/wheeling or a negotiated tariff use custom flat/TOU with manual fixed charges and tax classification. These are estimates, not exact invoices.

Category-specific fixed charges use SRO 279(I)/2026 and IESCO's uniform schedule. Demand basis: sanctioned load for residential flat; max(50% sanctioned, MDI) for residential TOU; max(25% sanctioned, MDI) for applicable A2/B/C demand tariffs. Agriculture and temporary residential use an assumed sanctioned-load basis that must be checked against the contract. Seasonal energy and fixed rates are estimated as 125% of the corresponding regular industrial rate; override the fixed amount if the contract differs. Special tariffs and prepaid treatment should be verified. -1 uses profile defaults; set zero to exempt. Existing explicit fixed and FC settings are retained, so reset them to -1 when changing category.

For flat profiles use total consumption (peak + off-peak entered units). For non-TOU residential choose the actual billing-period slab and eligibility; mismatched units suppress monthly totals. Protected 101–200 gives the first 100 units the prior slab rate; when the active tariff changes or is manually overridden, provide the prior slab rate explicitly. Unprotected and lifeline receive no previous slab benefit. No automatic protected eligibility or meter tracking.

GST defaults to 18%; verify exemptions. FC is a configurable estimated default (3.23 PKR/kWh, zero for lifeline/EV); check other categories. Ordinary FCA/QTA default zero and may be signed; notified FFCA supersedes ordinary FCA during its control period; enter applicable rates and units from actual notifications, including zero for exemptions. Further, extra and retailer tax default zero: specify only applicable percentages. Duty may be entered as percentage and/or per-unit amount, as applicable. GST and further/extra tax use a simplified taxable subtotal; retailer tax uses an estimated gross base. Income tax follows TY2027 section 235: domestic non-ATL 7.5% from PKR 25,000; commercial/industrial zero up to 500, 10% through 20,000, then 1,950 + 12%/5% of excess respectively. Override classification or amount where needed. Tax treatment, thresholds, minimum bill top-ups and rounding can differ from invoice. Additional taxable and post-tax charges/credits are separate. No arbitrary PDF FCA/QTA parsing, net metering, incentive packages, arrears or invoice reconciliation.

Use estimated current rate with taxes for the Energy Dashboard. It excludes monthly fixed/minimum charges, retailer and income tax, and does not retrospectively adjust recorded costs. Monthly estimate requires manual cycle units and sanctioned load where applicable. Original price sensors remain unchanged. Check the billing estimate status sensor for missing inputs or slab mismatch.

References: [uniform tariff guide](https://iesco.com.pk/tariff-guide), [NEPRA LESCO notifications](https://nepra.org.pk/tariff/Distribution%20LESCO.php), [FBR withholding rate cards](https://www.fbr.gov.pk/withholding-tax-rate-card/174298/174301), [Power Division billing information](https://power.gov.pk/Detail/YThmNWQ5OGQtZGY5NC00NDk0LTgzN2MtZThhZTEzMTY5NTg2).

## Notified forward-looking fuel adjustment

[NEPRA S.R.O. 2353(I)/2026, 8 December 2026, paragraph 33](https://nepra.org.pk/tariff/Tariff/Notifications/2026/12%20Dec/SRO2353%28I%292026%20FFCA%20XWDISCOs%20Oct-2026%20to%20Dec-2026%20Dated%2008-12-2026.PDF) sets FFCA to PKR 2.86/kWh on units billed in December 2026, January 2027 and February 2027. The current Asia/Karachi calendar month is used as a proxy for the billing month. From 1 March 2027 this bundled adjustment expires; subsequent control periods require a new verified notification. The ordinary configured FCA rate and its historical applicable units are ignored during this period, preventing double recovery. After expiry, ordinary manual FCA settings resume; verify them against the latest order. FFCA uses current billed units, independently of historical FCA units. The notice does not enumerate category exemptions; check special contracts, protected/lifeline, prepaid consumers and court orders against the actual bill, and select the FFCA exemption option if applicable. This setting defaults to not exempt. The original base-rate sensors remain unchanged; enable billing estimates and use the estimated current rate with taxes to include FFCA. New sensors: Notified FFCA rate and Estimated FFCA charge. QTA is now available through reviewed feed revision 2 under SRO 2356(I)/2026. Daily web refresh is supported.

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

Run `python -m unittest discover -s tests -v` and `python -m compileall -q custom_components`. The Validate workflow also runs hassfest, HACS validation and Home Assistant runtime tests using controlled HTTP responses.

License: Apache-2.0.


## Lahore load shedding (optional, experimental)

Open Settings → Devices & services → LESCO Electricity Tariff → Configure. Select one or more Lahore areas or enter any block or subdivision and press Enter. Suggestions are examples. Use the spelling on the official schedule. Enter `Area | Feeder` to require both terms on one row or `| Feeder` to search by name or code alone. Clear all selections to disable. No bill number is needed. Searches run locally.

Each selection creates a schedule sensor. Paste [the example](examples/load_schedule.yaml) into a Manual dashboard card. The sensors share an hourly lookup of the [LESCO schedule page](https://www.lesco.gov.pk/LoadSheddingShutdownSchedule), with alternate host and homepage fallback and up to six linked LESCO pages or documents. This operates independently of the daily tariff check. A text PDF at `/config/lesco_schedule.pdf` adds separately labeled manual results. Remove outdated copies.

Check the feeder and effective date in the original document. The sensor lists up to 15 candidate rows. The check time records retrieval only. NIL refers only to its row. Missing results do not imply uninterrupted supply. Areas can span multiple feeders. There is no verified street-to-feeder directory. The parser recognizes 24-hour ranges and NIL on single lines in text PDFs or HTML tables. Scans, dynamic portals, spreadsheets and other formats may fail. Live website access was unavailable during development. Keep a physical outage signal such as UPS mains status for critical automations.
