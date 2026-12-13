# Bounded operational and CR5 source checks

The primary report selection and all PDFs, text files and source-manifest records were held fixed. This check did not estimate regressions, select significant results or alter the root feature extractor or its outputs.

## Physical operational measures

The output is `data/derived/operational_case_checks.csv`, with eight unique company-years. LONGi module external sales and Goldwind turbine external sales are both nameplate capacity measured in MW, but are different products and are not pooled as interchangeable physical outcomes.

| Firm / measure | 2019 | 2020 | 2021 | 2022 |
|---|---:|---:|---:|---:|
| LONGi external module sales, MW | 7,394.47 | 23,956.71 | 37,239.58 | 46,083.30 |
| Goldwind external turbine sales capacity, MW | 8,171.02 | 12,931.66 | 10,683.22 | 13,870.64 |

LONGi separately reports rounded total module shipments of 24.53 GW in 2020, 38.52 GW in 2021 and 46.76 GW in 2022. These are separately stored and converted to MW by multiplying by 1,000. They include own use and are not substituted for external module sales. A total module-shipment quantity was not identified in the checked actual-result passages of the 2019 report; that cell remains missing rather than being constructed by adding external sales and own use. Future shipment targets are not used as actual results.

External module sales are supported by LONGi's production/sales tables and explicit own-use exclusions: PDF p18 (2019), p19 (2020), pp21–22 (2021) and p21 (2022). Goldwind's external-capacity tables are on PDF p16 (2019), p15 (2020), p14 (2021) and p14 (2022). The separately presented internal-inclusive production/sales tables, installed capacity, order backlog, wafer/cell quantities and revenue are excluded.

LONGi's 2022 footnote says sales include entrusted processing, while the 2021 note specifically refers to wafer entrusted processing. The CSV therefore qualifies the 2022 cross-year comparison rather than assuming that the module processing boundary is fully reconciled. The 2019 LONGi comparison with 2018 is not independently assessed because 2018 is outside this bounded physical-measure check. Goldwind's tables explicitly include the previous year's external capacity, supporting within-report year-to-year comparability.

Actual declines are retained: Goldwind reports a 17.39% decline in external turbine sales capacity in 2021, followed by 29.84% growth in 2022. Both firms' 2020 external-capacity figures exceed their 2019 figures. These case observations do not justify assuming that COVID caused a physical-volume drop for every firm, and they do not constitute representative construct validation, an accuracy benchmark or a causal test of digitalization.

Every CSV row includes source URL, PDF hash, exact PDF page, raw unit, product, definition/footnote, reported growth and a comparability flag. `operational_case_provenance.json` retains the same source records. Ten exact source pages, including all external-capacity tables and the 2021 LONGi continuation note, were rendered and visually inspected under `source_pages/`.

## Eight independently selected CR5 pairs

The fixed selection was recorded in `cr5_spotcheck_selection.json` before reading `report_features.csv`: four PV and four wind firms, balanced between Shanghai and Shenzhen listings. The eight observations are 002056/2018, 300118/2022, 600438/2021, 601012/2019, 002202/2020, 300443/2019, 601218/2017 and 603218/2024.

`cr5_spotcheck.csv` records primary-source values, exact PDF pages, quotations, root-parser values/statuses and discrepancies. In the checked parser snapshot, fifteen nonmissing customer/supplier values matched the primary disclosures. One missing value was independently resolvable: 603218 fiscal 2024 customer CR5 is explicitly 53.16% on PDF p18, while the parser marked it ambiguous. The p27 risk narrative's approximate half-year share near 50% and p18's single-customer 50% disclosure threshold concern different quantities. Supplier CR5 is 32.94% on p18 and matched the parser. The discrepancy was reported to the root agent; this check did not change its output.

The result is a bounded source audit of these sixteen values, not an estimated extraction-accuracy rate for the full corpus. `checks_summary.json` records the parser snapshot's SHA-256 and confirms that primary sources and root-parser outputs were unchanged during this check.
