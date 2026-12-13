# Pandemic and CR5 supplement audit

All 39 checks passed. The independent QR/FWL estimator reproduces all eight estimated FY2016 to FY2024 interactions, with FY2019 as the omitted reference, for the same 19 firms (171 observed rows). Coefficients, firm-cluster covariance, standard errors, t(18) probabilities and confidence limits agree. K including firm/year effects is 35; the finite-sample correction is 1.319444444444.

The FY2018 disclosure exposure was standardized across the 19 baseline firms and remains fixed within each firm. Its report disclosure dates are 2019-02-28 to 2019-04-30, all before2020. Revenue indices use each firm's actual2019 revenue. Neither the continuous exposure nor descriptive median grouping changes by outcome or significance.

The independent pre-period joint test is F(3,18)=1.172657192772, p=0.347750603118; the pandemic-and-after test is F(5,18)=1.102254052624, p=0.393405204450. Every estimated individual interval includes zero. These tests are descriptive; lack of a significant pre-period test does not establish parallel trends or causal identification. Baseline2018 disclosure is retrospective relative to the2016 to2018 interactions.

The result object preserves every section from its pre-pandemic snapshot exactly, including M5. Its current byte hash also matches the original332-check audit's recorded result hash. The first audit began after the supplement was added at02:39:12 UTC, so that first hash already included pandemic_descriptive. The different pre-pandemic snapshot hash is expected: excluding the added section reproduces the snapshot's exact JSON content. There is no result-lineage discrepancy.

Clarification of the first audit's scope-gap wording: the initial code review identified the missing pandemic check, which the coordinator implemented in parallel before the first audit executed. The first audit did not verify that new section and its written statement that the result field was still absent was stale. This supplement closes that verification gap; the earlier332-check numerical conclusions remain unchanged.

All16 current customer/supplier CR5 values match the same eight fixed manual source pairs. The prior missing603218 FY2024 customer entry now equals the explicitly reported53.16 percent. The manual readings, source PDF hashes, report URLs, excerpts and original parser snapshot columns remain unchanged. Refreshed comparisons are in cr5_spotcheck_refreshed.csv. This check supports those16 values and does not estimate general extraction accuracy.

No root file, prior audit output or manual source record was modified by this supplement audit. New files are audit_supplement.py, supplement_checks.json, cr5_spotcheck_refreshed.csv and SUPPLEMENT_AUDIT.md in the same audit folder.
