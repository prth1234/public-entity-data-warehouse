# LLP resolution

The previous full GLEIF run observed 23,094 distinct LLPINs and 400 matched identifiers. `mca_official_lookup_evidence` identifies the 362 targeted exact official successes within those 400; the other 38 matched original MCA records. The prior bulk company CSV contains zero LLPINs, so cannot close this gap. LLPs live in `dim_llp`, keyed by LLPIN with a persistent LLP entity key. Their tax bridge uses the same grain as companies.

The documented public OGD API supports exact `filters[CIN]` requests for CINs and LLPINs. The new checkpoint runner prioritizes GLEIF GSTIN-bearing unresolved LLPs, skips historical and already queried IDs, respects robots and a minimum two-second request-start interval, and stops on HTTP errors or throttling. Exact responses are recorded outside `data/raw`. New checkpoints are loaded by the normal warehouse loader. `--registered-only` requires an already authorized `DATA_GOV_IN_API_KEY` before starting. Public-sample one-at-a-time coverage is substantially slower than an authorized official bulk LLP file.

The official state CSV download requires authorized sign-in. MCA CDM access is gated. The open company copy contains no LLP records. See the blocked-items register for credentials and allowed completion routes.
