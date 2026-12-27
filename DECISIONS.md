# Engineering decisions

- Keep an executable offline profile using the available Python runtime and SQLite. The source package includes checked upstream samples and JSON weights so a recruiter can reproduce the demo without paid infrastructure.
- Train NAB and BGL separately. Their targets, observation units and evaluation metrics differ.
- Select the compact decision tree for portable inference and exact four-feature attribution. Other models remain comparison baselines.
- Preserve sklearn's normalized leaf outputs exactly. Re-normalizing values changed a threshold decision at floating-point precision. Verify both continuous scores and binary decisions against the trained estimator.
- Prefer quoted, source-verifiable findings and manually reviewed resolutions. Generated text alone cannot confirm a root cause.
