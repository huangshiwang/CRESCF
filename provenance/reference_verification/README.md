# Bounded bibliography verification

The requested 26 legacy entries are genuine works. Four methods references were added from verified primary metadata. Five previously verified entries are retained, giving **35 distinct reusable entries**. `ref81` is the existing Preacher-Hayes (2008) paper and has the alias `PreacherHayes2008`; it is not exported twice.

Use `verified_references.json` for citation-keyed metadata, exact primary evidence URLs, corrections and relevance limits. `verified_bibitems.tex` contains MDPI-style bibitems for insertion inside `thebibliography`. `verified_references.bib` provides a reusable BibTeX alternative. These files contain verified references only; they do not dictate that every reference should be cited in the revised paper.

The four added keys are:

| Key | Work | Verified journal reference and DOI |
| --- | --- | --- |
| Deloof2003 | Does Working Capital Management Affect Profitability of Belgian Firms? | Journal of Business Finance & Accounting 30(3-4), 573-588; 10.1111/1468-5957.00008 |
| HalleckVegaElhorst2015 | The SLX Model | Journal of Regional Science 55(3), 339-363; 10.1111/jors.12188 |
| CameronMiller2015 | A Practitioner's Guide to Cluster-Robust Inference | Journal of Human Resources 50(2), 317-372; 10.3368/jhr.50.2.317 |
| CameronGelbachMiller2008 | Bootstrap-Based Improvements for Inference with Clustered Errors | Review of Economics and Statistics 90(3), 414-427; 10.1162/rest.90.3.414 |

Important metadata decisions:

- `ref1`: use the IEA web report's own recommended citation, with IEA as publisher and Paris as location. This does not claim that an OECD-distributed edition is impossible.
- `ref31`: include the subtitle, which Crossref stores separately.
- `ref60`: the AOM DOI is confirmed by the publisher. Crossref redirects to the JSTOR DOI record and gives only first page 660. The original publisher's Volume 23 Issue 4 contents explicitly confirms 660-679.
- `ref66`: retain James B. Rice Jr.'s suffix; MIT's original reprint and publisher metadata support the genuine article. No unverified DOI is inserted.
- `ref73`: 2015 is the correct journal-volume year; 2014 is the first-online year.
- `ref77`: MIT Press verifies the second edition, 2010 and hardcover ISBN 9780262232586. Full book text was not inspected.
- `ref78`: the paperback catalog verifies 4 January 2009, copyright 2009 and ISBN 9780691120355. A different ebook page lists December 2008 release and 2009 copyright. Use the paperback's 2009 reference; preserve Jörn-Steffen Pischke's hyphen. Full book text was not inspected.
- `ref80`: retain John G. Lynch Jr.'s suffix.
- `ref95`: remove the digit 1 that Crossref has captured from a title footnote. The publisher identifies Chapter 7, Volume 2 Part A, 2013, pages 493-572; its volume catalog confirms the editors.
- `CameronMiller2015`: correct Crossref's name-splitting error to surname Cameron, given names A. Colin, as shown by the author-hosted published paper.

Scope and relevance are distinct from bibliographic authenticity. `ref41` is customer co-creation/experience theory and can be omitted if that construct is no longer studied. Supply-chain resilience definitions or survey assessment tools do not, by citation alone, validate an accounting proxy as observed disruption recovery. Financial supply-chain-management papers do not turn a working-capital ratio into observed program adoption. The JSON records these use limits without editing the manuscript.

Individual publisher-deposited Crossref DOI records are saved in `crossref_records/`. A few initial title-search candidate responses are retained under `crossref_title_search/`; their first result was not automatically accepted as verification. In particular, the generic Digital Economics title search initially ranked an unrelated book chapter first, so the exact verified AEA DOI was used. Source JSON hashes are recorded in `source_hashes.json`.

The export performs checks for all requested citation keys, 35 unique entries, required metadata/evidence fields, and balanced LaTeX braces. A standalone manuscript compile was not performed in this bibliography-only task. No manuscript, regression or outcome file was modified or inspected.
