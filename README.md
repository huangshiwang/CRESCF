# CRESCF v4.1 | Data and replication code

Digital Technology Disclosure and Operating Downside in China's Renewable Energy Supply Chain Firms: Evidence from Public Annual Reports

The primary analysis covers 19 firms and 133 firm years from 2018 through 2024. Version 4.1 extends [the earlier deposit](https://github.com/huangshiwang/CRESCF/tree/3de5c3988d3ba492d55aba4fa3097b46220ac594) with the 80 firm retrieval frame, 36 historical screenings, a manifest of 324 reports, 121 keyword context readings, estimates by sector and 19 leave one firm out estimates. The panel and the primary estimates are unchanged. The additional checks are exploratory.

## Reproduce the results

Use Python 3.11 in a fresh copy. No database credentials or downloads are needed for the analysis once the dependencies are installed. Use stock codes as strings to retain leading zeros. Before running the code, check the files listed in SHA256SUMS using a byte preserving checkout. Git can convert line endings on Windows, so use the following clone option.

    git -c core.autocrlf=false clone https://github.com/huangshiwang/CRESCF.git
    cd CRESCF
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe reproduce.py

On macOS or Linux use .venv/bin/python. The reference environment used Windows and Times New Roman for figures. Other fonts and rendering versions may change image bytes. Keep Python assertions enabled. Use a separate copy for a source refresh.

The runner rebuilds the panel, fits the models, computes the pandemic comparison, regenerates tables and eight figures and checks the results against the saved numerical estimates, including sector fits and firm omissions. The seed is 4728493. A successful run writes work/reproduction_check.json. The reference checks tolerate small floating point differences.

SHA256SUMS identifies the files in this data and code release. Files from earlier deposits outside that list, including the older manuscript sources and spreadsheets, are retained for historical reference. The runner does not process the manuscript. For current results use the CSV and JSON files below.

## Data, tables and figures

| Exhibit | How to reproduce or check it |
| --- | --- |
| Table 1 | Sample counts checked by code/round3.py against the 80 codes, listing dates, 36 historical screens, financial tables and outcome rows. |
| Table 2 | data/retrieval_frame.csv and data/derived/baseline_business_review.csv feed code/round3.py. See data/derived/screening_log.csv for every decision and analysis/tables/firm_screen.csv for the printable subset. |
| Table 3 | data/derived/context_readings.csv and report_features.csv feed code/round3.py. See analysis/tables/keyword_contexts.csv. |
| Tables 4 and 5, Figures 2 and 3 | code/build_panel.py combines the statements, report features and regional index. code/run_analysis.py fits M1 through M6. code/export_results.py draws the annual profiles and coefficient plot. |
| Tables 6 and 7, Figure 4 | Common panel of 131 rows in all equations. See analysis/pathway_cluster_bootstrap.csv and analysis/results.json. |
| Table 8, Figure 5 | Regional interaction, cluster checks and two fixed group contrasts. See analysis/marginal_effects.csv, heterogeneity_multiplicity.csv and sector_fits.csv. |
| Tables 9 and 10 | Alternative specifications in analysis/results.json. code/run_analysis.py removes each entire firm history in turn, retaining the full exposure scale. See analysis/leave_one_firm_out.csv and round3_checks.json. |
| Table 11, Figure 6 | Geographic SLX fits and their 21 matrices. Each analysis/W file has a companion W_order file. Use the year and bandwidth to pair them. |
| Figure 7 | code/pandemic_check.py writes both pandemic CSVs in analysis. |
| Table 12, Figure 8 | data/derived/operational_case_checks.csv gives the external sales values, units, pages and sources. See analysis/operational_comparison.csv. |
| Figure 1 | The conceptual diagram is drawn by code/export_results.py. It has no estimated paths. |

## Audit and reacquisition

* Eastmoney. The saved historical extract in provenance/source_selection/energy_universe_2016.json uses the reporting date 2016-12-31 and the industry tags 1031 and 1032 in effect at retrieval. data/retrieval_frame.csv records exchange and listing-date matches. Five codes lack a match to a Shanghai or Shenzhen profile and 39 listed later. The 36 historical reviews identify 19 majority cases, 13 other principal businesses and four unresolved cases. Empty shares are unknown or unused. A partial share is never treated as a total. Codes missing from the retrieval frame cannot be recovered by this screen. Each included row is linked to its report in the historical review. Use data/raw/financials/source_manifest.json for the exact annual statement queries. code/acquire_financials.py uses the cached responses if present. Later retrievals may incorporate restatements.
* CNINFO. data/raw/report_manifest.json records 324 reports for 2016 through 2024 with dates, IDs, versions, source URLs, page counts and hashes. Twenty early originals were subsequently marked cancelled. The sample uses the earliest available full Chinese version and flags these cases. The PDF collection (about 1.4 GiB), full extracted text and original university workbook are omitted. No rights to redistribute these source documents are granted with this archive. Obtain originals from the providers under their terms and retain the recorded versions. If a link has moved, search CNINFO by stock code and announcement ID and check the SHA-256 value before using the file. Changed files cannot be silently substituted.
* Peking University. The province series through 2023 is included. code/acquire_context.py retrieves the [official workbook](https://idf.pku.edu.cn/docs/2026-03/ce4f653335c84e0daa4f266ea6f13234.xlsx) and checks its digest before extracting values. No 2024 index value was extrapolated. The geographic lookups use Aliyun DataV boundaries, with city queries in code/acquire_geography.py. A provider province used when no historical match was found is flagged in the panel.
* The 25 terms are in config/digital_dictionary.json with English glosses in data/digital_dictionary_with_glosses.csv. The matching script applies Unicode NFKC, removes recurring margin lines and isolated page numbers, joins whitespace between Chinese characters and counts nonoverlapping exact matches. The intensity is the natural log of one plus 10,000 times the count divided by the number of Chinese characters. The report for fiscal year t minus two must be public before the outcome year. Original scale constants appear in data/derived/panel_construction_check.json.

Optional, from the package root, to retrieve the source documents and reconstruct the features before the offline replay:

    python code/download_reports.py
    python code/extract_report_features.py
    python code/locate_contexts.py
    python reproduce.py

Use the activated environment for these commands. The download script checks each PDF against the manifest, extracts page-tagged text and stops on a hash mismatch. For a short connectivity check it accepts --limit 1. A complete extraction needs every report. The file analysis/source_verification.json records checks performed on the local collection at the time of release.

The 133 exposure reports contain 1,255 matches. Twelve reports contain none. For each of the 121 other reports, choose the lowest SHA-256 digest of the ASCII string code|year|ordinal with a six-digit code, fiscal year and one-based ordinal. code/locate_contexts.py reconstructs the surrounding windows and checks their hashes and page references. It does not regenerate the interpretive labels. OpenAI Codex made the initial classifications. We manually checked the keyword classifications and found no discrepancies. No separate blinded coding or agreement statistic is claimed. They distinguish use, trial or deployment (I), plan (P), industry (G), risk (R), administrative or financial reference (A), and unresolved context (U). A reason accompanies every label. These categories are descriptive evidence about the sampled passages and are not estimates of adoption or validation accuracy. To review them independently, inspect the linked pages or regenerate work/contexts.json without viewing the labels first. The 2016 business judgments and the two physical sales examples likewise rely on the archived source evidence. They are not generated by regressions.
