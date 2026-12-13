# Independent numerical audit

All 332 completed numerical checks passed. The primary result remains nonsignificant: b=0.006193367532, cluster SE=0.020186075506, t(18) p=0.762506053936, 95% CI [-0.036216003404, 0.048602738468]. The independently replayed restricted wild cluster p is 0.757.

The audit uses an independently implemented QR/Frisch-Waugh-Lovell estimator and cluster score sandwich. No project estimator was imported. The small-sample correction is G/(G-1)*(N-1)/(N-K)=1.352750809061, with N=133, K=30 including fixed effects and G=19.

The 131-row pathway common sample, both mediator first stages, separate and joint outcome equations and all 999 fixed-seed cluster bootstrap draws were reconstructed. The total-minus-direct identity gap is -1.24e-17; percentile intervals match saved outputs. The two omitted primary firm-years are explicitly listed in checks.json. No independent or joint indirect-effect interval excludes zero.

Marginal effects include both the covariance cross term and the correct t critical values: firm t(18) and province t(9). The 101-point grid stays within the actual observed DFI range. All 21 spatial matrices match independently reconstructed province-capital haversine distances, have zero diagonals, row sums of one and verified firm/year/location order. All three SLX fits and total beta+theta standard errors include the cross covariance and match saved output. There is no endogenous spatial outcome lag.

The primary panel contains 19 firms x 7 observed years (2018 to 2024); the 36-firm candidate panel is retained. Financial observations were matched to all 360 raw public statement records. All numeric lags, transforms, standardizations and baseline group assignments agree. Missing mediator values remain missing and 2024 DFI is not extrapolated. The revenue construction explicitly uses the alternative reported total-operating-income field when operating income is absent; province fallbacks are flagged and have a recorded sensitivity. These are source-field/location fallbacks, not interpolation or statistical imputation.

All six planned main columns and all eight implemented sensitivities are retained. The source has no significance-based sample/model filter. The saved protocol hash matches both construction and estimates, and local protocol/log chronology precedes the saved fitting output. These artifacts support a frozen workflow but cannot independently prove historic preregistration. This audit does not establish causal interpretation, representative coverage or validate every text dictionary match.

One scope gap was reported to the coordinator: the frozen protocol mentions pandemic trajectories/interactions, but these are absent from the audited analysis script and result object. This is an unimplemented prespecified check, not an arithmetic failure. Any later implementation needs a separately rerun audit.

Root files were read only and their hashes were unchanged during this audit. Files created: audit.py, checks.json, input_snapshot.json and AUDIT.md, all within work/independent_numerical_audit/.
