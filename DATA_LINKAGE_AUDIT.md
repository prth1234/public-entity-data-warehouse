# **Data linkage audit**

**Observed.** The findings below describe the original snapshot. A byte-identical [audit snapshot](data/raw/.warehouse-backups/zintrl-2026-11-18.duckdb) preserves the input to the appendix queries.

## **Summary**

- **Observed · A07, A11.** There are **13 exact CIN–LEI links**, covering **0.15%** of **8,408** MCA companies and **0.13%** of **10,000** LEIs. Whitespace, case and embedded-CIN tests recovered **no additional links**.
- **Observed · A06, A12, A31, A35.** MCA has no PAN/GSTIN identity field. GLEIF has **5,095 GSTIN-shaped references**, with **5,094** passing checksum, and **21 PAN-shaped references**. None overlaps the **4** fixtures on the tested GSTIN or PAN keys. The prototype performs local GSTIN validation only.
- **Observed · A13, A17.** Branch pincodes split into **113,471** extracted from source address text, **26,164** assigned by district and **43,579** missing. The directory offered multiple alternatives for **26,155** of the inferred branch assignments.
- **Observed · A04–A05, A08, A34.** MCA loaded a sequential **10,000-row** pull and excluded **1,592** LLPIN-shaped records. One excluded LLPIN matches GLEIF exactly in the saved data. GLEIF landed **10,000** of **411,277** records reported by the saved API responses before the pagination cap. [Run log, lines 3–9 and 20–22](docs/runs/2026-11-18_run.md#L3)
- **Observed · A29, A33.** All **649** tariff rows have swapped `code_type` and `tariff_code` values in the dimension. Staging has the intended layout. The project defines no company-to-tariff link. [Transform, lines 311–327](src/transform/standardise.py#L311) · [Loader, line 106](warehouse/load_warehouse.py#L106)

---

## **Inventory**

**Observed · A01–A02.** The snapshot has **15 base tables** and **0 persisted views**. dbt defines IFSC and MCA staging views and a current-company table. Those models project and filter existing tables. The Python loader materializes the staging tables directly. [dbt configuration](warehouse/dbt_project.yml#L8) · [Loader, lines 74–89](warehouse/load_warehouse.py#L74) · [IFSC model](warehouse/models/staging/stg_ifsc.sql) · [MCA model](warehouse/models/staging/stg_mca.sql) · [Current company model](warehouse/models/marts/dim_company_current.sql)

| Dataset | Table | Row count | Primary identifier | Other candidate join columns |
| --- | --- | --- | --- | --- |
| GST fixtures | `raw_staging.stg_gstin` | 4 | `gstin` · implied | gst_state_code, pan_segment |
| Tariff codes | `raw_staging.stg_hsn_sac` | 649 | `code_type + tariff_code` · implied | chapter_or_group (grouping) |
| Bank branches | `raw_staging.stg_ifsc` | 183,214 | `ifsc` · implied | bank_code, gst_state_code, state_name + district, pincode, micr |
| GLEIF | `raw_staging.stg_lei` | 10,000 | `lei` · implied | registration_authority_id + registered_as, pincode |
| MCA | `raw_staging.stg_mca` | 8,408 | `cin` · implied | cin_state_code, gst_state_code, state_name, pincode |
| Postal directory | `raw_staging.stg_pincode` | 19,300 | `pincode` · implied | state_name + district |
| Bank branches | `warehouse.dim_bank_branch` | 183,214 | `ifsc` · declared | bank_code, gst_state_code, state_name + district, pincode, micr |
| MCA | `warehouse.dim_company` | 8,408 | `company_sk` · declared | current cin, cin_state_code, gst_state_code, state_name, pincode |
| GST fixtures | `warehouse.dim_gstin` | 4 | `gstin` · declared | gst_state_code, pan_segment |
| Tariff codes | `warehouse.dim_hsn_sac` | 649 | `code_type + tariff_code` · declared | chapter_or_group (grouping) |
| GLEIF | `warehouse.dim_lei` | 10,000 | `lei` · declared | registration_authority_id + registered_as, pincode |
| Postal directory | `warehouse.dim_pincode` | 19,300 | `pincode` · declared | state_name + district |
| State lookup | `warehouse.dim_state` | 36 | `gst_state_code` · declared | iso_state_code, state_name |
| MCA facts | `warehouse.fact_company_status_snapshot` | 8,408 | `snapshot_date + cin` · declared | cin, gst_state_code |
| GST fixture facts | `warehouse.fact_gst_registration` | 4 | `snapshot_date + gstin` · declared | gstin, gst_state_code, pan_segment |

**Observed · A01.** Types below apply to every field in the corresponding group. The warehouse declares no foreign keys. The company surrogate key identifies a version. `cin` identifies a current company. [DDL](warehouse/ddl.sql) · [Loader, lines 110–126](warehouse/load_warehouse.py#L110)

| Relation | Columns by DuckDB type |
| --- | --- |
| `raw_staging.stg_gstin` | **VARCHAR** `gstin, gst_state_code, pan_segment, entity_number, checksum_char, legal_name, registration_status, source, ingested_at, source_version`<br>**BOOLEAN** `checksum_valid` |
| `raw_staging.stg_hsn_sac` | **VARCHAR** `tariff_code, code_type, description, chapter_or_group, source, ingested_at, source_version` |
| `raw_staging.stg_ifsc` | **VARCHAR** `ifsc, bank_code, bank_name, branch_name, address, city, district, state_name, pincode, micr, source, ingested_at, source_version, pincode_source, gst_state_code`<br>**BOOLEAN** `neft, rtgs, imps, upi` |
| `raw_staging.stg_lei` | **VARCHAR** `lei, legal_name, entity_status, registration_authority_id, registered_as, city, country, pincode, source, ingested_at, source_version` |
| `raw_staging.stg_mca` | **VARCHAR** `cin, company_name, company_status, listing_status, cin_listing_flag, industry_code, cin_state_code, ownership_type, registration_number, roc_code, company_category, company_class, industrial_classification, registration_date, registered_address, state_name, pincode, source, ingested_at, source_version, gst_state_code`<br>**BIGINT** `incorporation_year`<br>**DOUBLE** `authorized_capital, paidup_capital` |
| `raw_staging.stg_pincode` | **VARCHAR** `pincode, state_name, district, office_name, source, ingested_at, source_version`<br>**BIGINT** `office_count` |
| `warehouse.dim_bank_branch` | **VARCHAR** `ifsc, bank_code, bank_name, branch_name, address, city, district, state_name, gst_state_code, pincode, micr, source, ingested_at, source_version, pincode_source`<br>**BOOLEAN** `neft, rtgs, imps, upi` |
| `warehouse.dim_company` | **VARCHAR** `company_sk, cin, company_name, company_status, listing_status, industry_code, cin_state_code, ownership_type, registration_number, roc_code, company_category, company_class, industrial_classification, registration_date, registered_address, state_name, gst_state_code, pincode, record_hash, valid_from, valid_to, source, ingested_at, source_version`<br>**INTEGER** `incorporation_year`<br>**DOUBLE** `authorized_capital, paidup_capital`<br>**BOOLEAN** `is_current` |
| `warehouse.dim_gstin` | **VARCHAR** `gstin, gst_state_code, pan_segment, entity_number, checksum_char, legal_name, registration_status, source, ingested_at, source_version`<br>**BOOLEAN** `checksum_valid` |
| `warehouse.dim_hsn_sac` | **VARCHAR** `code_type, tariff_code, description, chapter_or_group, source, ingested_at, source_version` |
| `warehouse.dim_lei` | **VARCHAR** `lei, legal_name, entity_status, registration_authority_id, registered_as, city, country, pincode, source, ingested_at, source_version` |
| `warehouse.dim_pincode` | **VARCHAR** `pincode, state_name, district, office_name, source, ingested_at, source_version`<br>**INTEGER** `office_count` |
| `warehouse.dim_state` | **VARCHAR** `gst_state_code, iso_state_code, state_name` |
| `warehouse.fact_company_status_snapshot` | **VARCHAR** `snapshot_date, cin, gst_state_code, company_status, source, ingested_at, source_version`<br>**DOUBLE** `authorized_capital, paidup_capital` |
| `warehouse.fact_gst_registration` | **VARCHAR** `gstin, gst_state_code, pan_segment, registration_status, snapshot_date, source, ingested_at, source_version`<br>**BOOLEAN** `checksum_valid` |

### **Joins defined in code**

- **Observed.** The example SQL joins current MCA, IFSC and the GST fixture fact to the state dimension on `gst_state_code`. It counts equal MCA/branch pincodes within matched states and also joins MCA directly to branches by pincode. The GST state summary counts fixture IDs without filtering the checksum field. [Sample SQL, lines 1–54](warehouse/sample_queries.sql#L1)
- **Observed.** The LEI example joins branches by pincode and current MCA by `registered_as = cin`. The final example groups branch pincode provenance. [Sample SQL, lines 56–84](warehouse/sample_queries.sql#L56)
- **Observed.** The loader maps canonical `state_name → gst_state_code` for MCA and IFSC. The branch backfill maps `(state_name, normalized district) → first directory pincode`. The IFSC transform derives `bank_code` from the first four IFSC characters and uses it to look up a fallback bank name in `banks.json`. [Loader, lines 54–66](warehouse/load_warehouse.py#L54) · [Pincode backfill, lines 72–100](src/transform/pincode.py#L72) · [IFSC transform, lines 138–169](src/transform/standardise.py#L138)
- **Observed.** The loader compares current and incoming companies by `cin` for versioning. Both facts are created from staging inputs, without an additional cross-source join. The ingestion scripts fetch and land the sources independently. [Loader, lines 110–126 and 170–189](warehouse/load_warehouse.py#L110) · [README quickstart](README.md#L14) · [GLEIF and pincode loader inputs](warehouse/load_warehouse.py#L47)

---

## **Linkage audit**

**Observed · A08, A11, A30–A31, A34–A35.** Matched counts show row pairs followed by distinct left/right entities. Rates use each side's stated denominator. State and postal equality count co-location. Confidence describes the interpretation of each link. State, postal and internal links below include audit-only joins where the project has no matching example query.

| Link | Key | Method | Matched | Match rate (left · right) | Confidence |
| --- | --- | --- | --- | --- | --- |
| GLEIF → MCA | `registered_as = cin` | Exact identifier | 13 pairs · 13 / 13 | 13/10,000 (0.13%) · 13/8,408 (0.15%) | High |
| MCA → state | `gst_state_code` | State-code equality | 8,408 pairs · 8,408 / 5 | 8,408/8,408 (100.00%) · 5/36 (13.89%) | High |
| Branches → state | `gst_state_code` | State-code equality | 183,180 pairs · 183,180 / 36 | 183,180/183,214 (99.98%) · 36/36 (100.00%) | High |
| GST fixtures → state | `gst_state_code` | Fixture state-code equality | 4 pairs · 4 / 4 | 4/4 (100.00%) · 4/36 (11.11%) | High |
| MCA → branches, state | `gst_state_code` | Shared state | 89,531,582 pairs · 8,408 / 45,025 | 8,408/8,408 (100.00%) · 45,025/183,214 (24.58%) | High |
| GST fixtures → MCA, state | `gst_state_code` | Shared state | 6,117 pairs · 2 / 6,117 | 2/4 (50.00%) · 6,117/8,408 (72.75%) | High |
| GST fixtures → branches, state | `gst_state_code` | Shared state | 54,475 pairs · 4 / 54,475 | 4/4 (100.00%) · 54,475/183,214 (29.73%) | High |
| Postal directory → state | `state_name` | Canonical-name equality | 19,292 pairs · 19,292 / 35 | 19,292/19,300 (99.96%) · 35/36 (97.22%) | High |
| Branches → postal directory | `pincode` | Equality, mixed provenance | 135,558 pairs · 135,558 / 15,742 | 135,558/183,214 (73.99%) · 15,742/19,300 (81.56%) | Medium |
| Address-extracted branches → postal directory | `pincode` | Equality, source address extraction | 109,394 pairs · 109,394 / 15,651 | 109,394/113,471 (96.41%) · 15,651/19,300 (81.09%) | Medium |
| Inferred branches → postal directory | `pincode` | District-inferred directory assignment | 26,164 pairs · 26,164 / 615 | 26,164/26,164 (100.00%) · 615/19,300 (3.19%) | Low for exact location |
| MCA → postal directory | `pincode` | Equality, MCA address extraction | 7,074 pairs · 7,074 / 1,271 | 7,074/8,408 (84.13%) · 1,271/19,300 (6.59%) | Medium |
| GLEIF → postal directory | `pincode` | Equality, GLEIF postal field | 9,868 pairs · 9,868 / 3,471 | 9,868/10,000 (98.68%) · 3,471/19,300 (17.98%) | Medium |
| MCA → branches, pincode | `pincode` | Equality, mixed branch provenance | 266,206 pairs · 7,173 / 17,702 | 7,173/8,408 (85.31%) · 17,702/183,214 (9.66%) | Medium |
| MCA → branches, state and pincode | `gst_state_code + pincode` | Equality, mixed branch provenance | 262,433 pairs · 7,171 / 17,441 | 7,171/8,408 (85.29%) · 17,441/183,214 (9.52%) | Medium |
| MCA → address-extracted branches, pincode | `pincode` | Equality, address text on both sides | 249,756 pairs · 7,173 / 15,702 | 7,173/8,408 (85.31%) · 15,702/113,471 (13.84%) | Medium |
| GLEIF → branches, pincode | `pincode` | Equality, mixed branch provenance | 466,723 pairs · 9,839 / 71,681 | 9,839/10,000 (98.39%) · 71,681/183,214 (39.12%) | Medium |
| GLEIF → address-extracted branches, pincode | `pincode` | Equality, branch address extraction | 373,489 pairs · 9,836 / 59,993 | 9,836/10,000 (98.36%) · 59,993/113,471 (52.87%) | Medium |
| GLEIF → state, via postal directory | `pincode → state_name` | State inferred through the postal directory | 9,862 pairs · 9,862 / 34 | 9,862/10,000 (98.62%) · 34/36 (94.44%) | Medium |
| GLEIF → state, raw legal region | `raw legal region → iso_state_code` | Source region with state-code mapping | 3,972 pairs · 3,972 / 32 | 3,972/10,000 (39.72%) · 32/36 (88.89%) | High |
| MCA status fact → current MCA | `cin` | Exact internal reference | 8,408 pairs · 8,408 / 8,408 | 8,408/8,408 (100.00%) · 8,408/8,408 (100.00%) | High |
| MCA status fact → state | `gst_state_code` | State-code equality | 8,408 pairs · 8,408 / 5 | 8,408/8,408 (100.00%) · 5/36 (13.89%) | High |
| GST fact → fixture dimension | `gstin` | Exact fixture reference | 4 pairs · 4 / 4 | 4/4 (100.00%) · 4/4 (100.00%) | High |
| GST fixtures → MCA, identity | No shared key | Unavailable | — | — | High |
| GST fixtures → GLEIF, full GSTIN | `gstin = registered_as` | Exact string equality on GSTIN-shaped references | 0 · 0 / 0 | 0/4 (0.00%) · 0/5,095 (0.00%) | High |
| GST fixtures → GLEIF, PAN segment | `pan_segment = substr(registered_as,3,10)` | Exact segment equality on GSTIN-shaped references | 0 · 0 / 0 | 0/4 (0.00%) · 0/5,095 (0.00%) | High |
| GST fixtures → GLEIF, standalone PAN | `pan_segment = registered_as` | Exact equality on PAN-shaped references | 0 · 0 / 0 | 0/4 (0.00%) · 0/21 (0.00%) | High |
| GLEIF → raw MCA LLPs | `registered_as = normalized LLPIN` | Exact identifier in saved raw MCA data | 1 · 1 / 1 | 1/736 (0.14%) · 1/1,592 (0.06%) | High |
| GLEIF → MCA, normalized name | `normalized legal_name = normalized company_name` | Name candidate among unlinked rows | 1 · 1 / 1 | 1/9,987 (0.01%) · 1/8,395 (0.01%) | Medium as candidate |
| HSN/SAC → other datasets | No shared tariff key | Unavailable | — | — | High |

### **Identifier matches and gaps**

- **Observed · A07–A09, A21.** Of **9,987** unlinked LEIs, **3,026** have CIN-shaped references absent from MCA, **736** have LLPIN shape, **5,095** have GSTIN shape, **21** have PAN shape, **830** carry other references and **279** lack a reference. Examples of CIN-shaped references absent from MCA are `L10790RJ1991PLC006353` and `L15549TN1994PLC028672`. MCA examples `L29259GJ1979PLC003363` and `L29305GJ2022PLC128492` have no exact GLEIF counterpart in the saved slice.
- **Observed · A07–A08, A35.** All **13** exact matches have equal raw registration references and use authority `RA000394`. The same authority has **3,025** additional distinct CIN-shaped references. A further **1** comes from a different authority. The transform already folds case and normalizes whitespace. Additional trimming/case folding, whitespace removal and embedded-CIN extraction find **0** new exact matches. [GLEIF transform, lines 393–406](src/transform/standardise.py#L393)
- **Observed · A06, A12, A31, A35.** GSTIN characters **3–12** contain the PAN segment. The CIN contains listing, industry, state, year, ownership and registration-number segments. The saved MCA and GLEIF records expose no dedicated PAN/GSTIN field. GLEIF's generic `registered_as` contains both PAN and GSTIN shapes. **5,094** GSTIN-shaped references carry `RA000754`. Of those, **5,093** pass checksum. [Identifier parsers, lines 55–96](src/validate/validators.py#L55)
- **Inferred · A06, A31, A35.** GSTIN-to-MCA identity linkage requires a trustworthy CIN–PAN or CIN–GSTIN crosswalk. PAN equality could associate multiple registrations under one PAN.
- **Observed · A11, A34.** Raw MCA `ACK-0157` matches the GLEIF LLPIN for Naville Estates LLP. The company-name candidate is Rouba Residency Hotels Private Limited, `U55101KL2009PTC024755`. The name and pincode `679577` agree and the GLEIF registration reference has GSTIN shape. The production CIN join does not include that candidate.
- **Observed · A11–A12, A23.** Gujarat and Karnataka fixtures share states with MCA records. Delhi and Maharashtra have no MCA company rows in this snapshot. All fixture states share geography with branches.

### **GSTIN fixtures**

**Observed · A12.** SQL independently recomputed the checksum. State validity here means membership in the local state master. The regex and checksum parser handle local validation, and the fixture builder supplies the displayed names and statuses. The GST ingestion path fetches tariff files and has no live taxpayer lookup. [Validator, lines 13–42 and 55–67](src/validate/validators.py#L13) · [Fixture builder, lines 342–374](src/transform/standardise.py#L342) · [GST downloader, lines 12–23](src/ingest/gst_ingest.py#L12)

| GSTIN | Fixture and status | Length | Pattern | State code | PAN / shape | 14th character | Checksum expected / actual |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `07AAACZ9999B1ZR` | SAMPLE DELHI ENTITY · CANCELLED | 15 · pass | Pass | 07 DELHI · pass | `AAACZ9999B` · pass | `Z` · pass | R / R · pass (stored and recomputed) |
| `24AABCE1234F1ZB` | EMSGLOB TECHNOLOGIES PRIVATE LIMITED · ACTIVE | 15 · pass | Pass | 24 GUJARAT · pass | `AABCE1234F` · pass | `Z` · pass | B / B · pass (stored and recomputed) |
| `27AAACS1234A1Z2` | SAMPLE MAHARASHTRA ENTITY · ACTIVE | 15 · pass | Pass | 27 MAHARASHTRA · pass | `AAACS1234A` · pass | `Z` · pass | 2 / 2 · pass (stored and recomputed) |
| `29AABCK5678C1ZD` | SAMPLE KARNATAKA ENTITY · ACTIVE | 15 · pass | Pass | 29 KARNATAKA · pass | `AABCK5678C` · pass | `Z` · pass | D / D · pass (stored and recomputed) |

### **Geographic matches and gaps**

- **Observed · A13, A17.** IFSC identifies branches. `original` means the last qualifying six-digit token came from the source address. The source IFSC CSV schema has no dedicated pincode field. The state/district lookup filled **26,164 of 69,743** originally missing branch pincodes (**37.51%**). It takes the first pincode for the district, which guarantees directory membership for those assignments. [IFSC schema and transform, lines 147–178](src/transform/standardise.py#L147) · [Extraction, lines 104–108](src/transform/standardise.py#L104) · [Backfill, lines 72–100](src/transform/pincode.py#L72)
- **Observed · A14–A16.** MCA has **8,382/8,408** registered addresses, **8,408/8,408** mapped states and **7,331/8,408** pincodes. There are **1,077** missing pincode keys, **257** populated codes without a directory entry and **158** populated codes without a branch match, counted at the company-row grain. MCA example `390005` occurs on **25** rows and lacks a directory entry.
- **Observed · A05, A14–A16.** GLEIF stores city, country and pincode for **10,000/10,000** LEIs. Raw GLEIF contains street lines on all **10,000** records and legal region on **3,976**, both dropped by the load. Direct region maps **3,972** rows. The remaining **4** populated regions use `IN-DH`. On the postal path, **132** LEIs lack a directory match and **6** more fail the subsequent state-name join. **161** LEIs have no branch pincode match, rising to **164** with address-extracted branch pincodes only. [GLEIF projection, lines 393–415](src/transform/standardise.py#L393)
- **Observed · A13, A15–A16.** **4,077** populated branch pincodes are absent from the directory and **2,436** matched address-extracted branches have a different directory state. The **34** missing branch state keys include **13** rows labelled `DADAR AND NAGAR HAVELI`, **10** labelled `MADHY PRADESH` and **6** without state names. All **8** unmapped directory rows share a state label with a leading `THE`. The postal-state route differs from mapped raw region on **8** LEIs and differs from the MCA state on **1** company.
- **Inferred · A13–A16.** State spelling differences and missing keys explain some join losses. Where populated pincodes or states conflict, the correct value is **not determinable from the repo**.

---

## **Data quality**

**Observed · A18–A19.** There are **0 trimmed blank values** on audited key columns. All keys outside the table below have **0 nulls (0%)**. The null counts shown apply to both staging and dimension. There are **0 duplicate groups** on declared keys, corresponding staging keys, current MCA `cin`, `(cin, valid_from)`, and state lookup `iso_state_code` and `state_name`.

| Dataset | Key | Nulls | Rows per relation | Null rate |
| --- | --- | --- | --- | --- |
| Branches | `city` | 1 | 183,214 | <0.01% |
| Branches | `district` | 169 | 183,214 | 0.09% |
| Branches | `gst_state_code` | 34 | 183,214 | 0.02% |
| Branches | `micr` | 29,870 | 183,214 | 16.30% |
| Branches | `pincode` | 43,579 | 183,214 | 23.79% |
| Branches | `pincode_source` | 43,579 | 183,214 | 23.79% |
| Branches | `state_name` | 6 | 183,214 | <0.01% |
| MCA | `pincode` | 1,077 | 8,408 | 12.81% |
| HSN/SAC | `chapter_or_group` | 203 | 649 | 31.28% |
| GLEIF | `registered_as` | 279 | 10,000 | 2.79% |

- **Observed · A20–A21.** All **8,408** CINs have **21** characters and match the repo pattern. All **10,000** LEIs have **20** characters, match the pattern and pass an independent mod-97 check. All **183,214** IFSCs and **19,300** directory pincodes meet structural patterns. GLEIF has **9,720** distinct filled registration references, including **1** value repeated under the same authority. [Identifier patterns, lines 11–17](src/validate/validators.py#L11)
- **Observed · A11, A15, A21, A29.** Both facts link completely to their dimensions and the state master. The local facts have **1** snapshot date each and MCA has **0** historical dimension rows. Cross-source orphan counts appear in the geographic and identifier audits above.
- **Observed · A04, A08, A34.** All **1,592** excluded MCA records carry LLPIN-shaped identifiers. The CIN parser skips them, and the run log documents this scope. [MCA transform, lines 233–246](src/transform/standardise.py#L233) · [Run log, lines 20–22](docs/runs/2026-11-18_run.md#L20)
- **Observed · A29, A33.** Staging contains **446 HSN** and **203 SAC** rows. The dimension has **0** proper labels in `code_type` and **649** labels in `tariff_code`. All **649** dimension rows match staging on reversed keys and identical descriptions. The loader uses a positional insert from a frame ordered `tariff_code, code_type` into a table ordered `code_type, tariff_code`. [Transform, lines 311–322](src/transform/standardise.py#L311) · [DDL, lines 77–85](warehouse/ddl.sql#L77) · [Loader, line 106](warehouse/load_warehouse.py#L106)
- **Inferred · A33.** An explicit column mapping and stage-to-dimension check would restore reliable tariff lookup and guard against recurrence.

---

## **Insights**

### **CIN decoding, age and status**

- **Observed · A22–A23.** CIN positions **1**, **2–6**, **7–8**, **9–12**, **13–15** and **16–21** encode listing, industry, state, year, ownership and registration number. The independently parsed values agree with stored fields. All decoded states are in the local master and match the operational state. Incorporation years run from **1901** to **2026**. All pass the audit screen of **1800** through ingestion year and agree with the registration-date year. [CIN validator, lines 82–96](src/validate/validators.py#L82)
- **Observed · A22–A23.** Calendar-year age in the snapshot ranges from **0 to 125**, with a median of **12**. The distribution uses year subtraction.
- **Inferred · high confidence for snapshot composition, low for population inference.** The counts and consistency checks are reproducible. The sequential **8,408-company** sample drives the skew in the distributions.

| Dimension | Observed distribution · A23 |
| --- | --- |
| CIN state | `GJ` 5,700, `MP` 1,082, `HP` 731, `KL` 478, `KA` 417 |
| Incorporation decade | `2020s` 2,907, `2010s` 2,260, `2000s` 1,296, `1990s` 1,235, `1980s` 544, `1970s` 114, `1960s` 30, `1940s` 11, `1950s` 8, `1900s` 1, `1920s` 1, `1930s` 1 |
| CIN listing | `U` 8,271, `L` 137 |
| CIN ownership | `PTC` 7,596, `PLC` 579, `OPC` 148, `FTC` 36, `NPL` 21, `PLN` 13, `SGC` 6, `GOI` 4, `ULT` 2, `FLC` 1, `NIL` 1, `ULL` 1 |
| MCA status | `ACTIVE` 5,724, `STRIKE_OFF` 2,322, `UNDER_PROCESS_OF_STRIKING_OFF` 111, `AMALGAMATED` 98, `CONVERTED_TO_LLP` 80, `UNDER_LIQUIDATION` 37, `INACTIVE_FOR_E-FILING` 13, `DISSOLVED_(LIQUIDATED)` 8, `DISSOLVED` 4, `DISSOLVED_UNDER_SECTION_54` 3, `DISSOLVED_UNDER_SECTION_59(8)` 3, `DORMANT_UNDER_SECTION_455` 3, `UNDER_CIRP` 2 |
| Calendar age | `20–39` 2,224, `10–19` 2,010, `00–04` 1,981, `05–09` 1,734, `40+` 459 |

### **Geographic overlay**

- **Observed · A24–A25.** **531** directory pincodes contain both an MCA company and a GLEIF entity. **523** also contain an address-extracted branch pincode. **0** additional shared directory pincodes gain branch coverage solely through inference.
- **Observed · A17.** At pincode `400021`, the backfill assigned **1,763** branches, alongside **87** branches with that code extracted from address text. One district used for inference had **166** candidate pincodes.
- **Inferred · high confidence for assignment counts, medium for co-location, low for generalization.** The concentration at `400021` is an effect of the backfill rule. The MCA and GLEIF overlay inherits sequential selection and pagination limits. The branch ratio below divides address-extracted branch counts in the recorded state by directory pincodes in that state. It measures recorded coverage per pincode.

| State with MCA coverage | MCA | GLEIF raw region | GLEIF postal state | Bank branches | Branch PIN extracted / inferred | Extracted branches per directory PIN · A24 |
| --- | --- | --- | --- | --- | --- | --- |
| GUJARAT | 5,700 | 516 | 1,123 | 12,104 | 7,767 / 1,156 | 7.71 |
| MADHYA PRADESH | 1,082 | 158 | 403 | 8,420 | 5,072 / 2,050 | 6.59 |
| HIMACHAL PRADESH | 731 | 13 | 38 | 2,104 | 1,384 / 191 | 3.17 |
| KERALA | 478 | 78 | 177 | 9,029 | 5,409 / 1,119 | 3.8 |
| KARNATAKA | 417 | 280 | 697 | 13,368 | 7,595 / 672 | 5.64 |

### **Exact-match profile and disagreements**

- **Observed · A26–A28.** Linked companies are `GJ 11`, `MP 1` and `HP 1`. Unlinked companies are `GJ 5,689`, `MP 1,081`, `HP 730`, `KL 478` and `KA 417`. Linked companies are **1/13 listed** versus **136/8,395** unlinked. Median calendar-year age is **4** versus **12**. The **13** linked industry codes are all different. The most frequent unlinked code, `55101`, has **347** companies and **0** exact links. Code `25209` has **1** link and **217** unlinked companies.
- **Observed · A26, A32.** All **13** stored names agree. All **13** MCA and GLEIF entity-status pairs read `ACTIVE`. GLEIF adds the LEI, registration authority, legal-address fields and a separate entity-status field. In the raw data, all **13** LEI registrations are `ISSUED`, include entity creation dates and have initial LEI registrations dated **2026-10-08** through **2026-11-16**. The warehouse omits the raw dates and LEI registration status. The **13** pairs have direct and ultimate parent link objects with **0** inline parent LEI values. Parent LEIs are **not determinable from the repo** for these records. [GLEIF projection, lines 393–415](src/transform/standardise.py#L393)
- **Observed · A26, A32.** Pincodes agree for **12** pairs and differ for **1**, identified in the table. There are **0** identical normalized strings when comparing full MCA registered addresses with GLEIF street lines. The sources use different component boundaries.
- **Inferred · high confidence for exact identity and measured field differences, low for generalization.** The **13** matches are a small intersection of two limited pulls. The age and listing differences may follow from sample selection. The identical `ACTIVE` values describe source-specific statuses. The reason for the postal discrepancy and whether address text differences indicate a move are **not determinable from the repo**.

| CIN | LEI | CIN industry | Initial LEI registration | Pincode (MCA / GLEIF if different) · A26 |
| --- | --- | --- | --- | --- |
| `L74110GJ1992PLC017218` | `648800CF2V10I0VEVN69` | `74110` | 2026-10-22 | `393002` / `380015` · differs |
| `U23990GJ2025PTC168970` | `894500ZB1M6USMILX481` | `23990` | 2026-10-08 | `390007` |
| `U24299GJ2017PTC098995` | `9845000FEDE90F84B863` | `24299` | 2026-10-14 | `382415` |
| `U25119GJ2024PTC149113` | `89450033GQP2E4VNNC13` | `25119` | 2026-10-17 | `390011` |
| `U25209GJ2018PTC101580` | `3358000O5RI82BI3C563` | `25209` | 2026-10-21 | `382715` |
| `U27104GJ2025PTC169958` | `335800OWWSKVNQE9HO81` | `27104` | 2026-11-16 | `395006` |
| `U28120GJ2024PTC154158` | `648800TA5PIIR7MDS226` | `28120` | 2026-11-11 | `370201` |
| `U28299GJ2025PTC163457` | `335800G0RHC4YPMJ0B14` | `28299` | 2026-10-28 | `395006` |
| `U28999GJ2023PTC138112` | `648800LJ85CH32F3YY06` | `28999` | 2026-11-03 | `388430` |
| `U29100GJ2019PTC110617` | `648800AMNJLORBEDK236` | `29100` | 2026-10-14 | `390021` |
| `U31900MP2019PTC048451` | `64880054DWC9AHVS1842` | `31900` | 2026-10-17 | `452006` |
| `U36996GJ2022PTC131628` | `648800DF9ZWYKACCXG56` | `36996` | 2026-10-20 | `380004` |
| `U70100HP2012PTC007435` | `648800M4TFQXTQRTJT81` | `70100` | 2026-10-29 | `176001` |

---

## **What we cannot claim**

- **Inferred · A04–A08, A11.** Nationwide LEI adoption, true coverage by state or industry and the full cross-source overlap are **not determinable from the repo**. Both entity sources are bounded snapshots.
- **Inferred · A06, A12, A31, A35.** Taxpayer existence, active GST registration, PAN ownership and GSTIN-to-CIN identity are **not determinable from the repo**. The audit has structure checks and fixtures.
- **Inferred · A13, A15, A17.** Exact districts-to-branch pincodes, correct locations where sources disagree and company-to-bank relationships are **not determinable from the repo**. A district-level assignment identifies a representative pincode.
- **Inferred · A01, A29, A33.** A company's HSN or SAC assignments are **not determinable from the repo**. The tariff and company tables have no crosswalk.
- **Inferred · A21, A26, A32.** Live status changes, corporate parent ownership and the timing or cause of address differences are **not determinable from the repo**. The saved data contains one fact date and parent link objects without the relationship payloads.

---

## **Recommendations**

**Inferred.** Ranked by likely linkage value relative to effort and access dependencies. Numeric effects refer to the saved evidence.

| Rank | Change | Measurable effect and dependency |
| ---: | --- | --- |
| 1 | **Fetch MCA rows by GLEIF CIN** | **3,025** distinct missing CIN-shaped targets use the same authority as the exact matches, plus **1** other-authority target for review. This bounds the same-authority gain if every target resolves. Actual gains and supported lookup filters are **not determinable from the repo**. A07–A08, A35. |
| 2 | **Build a separate LLP dimension** | Load **1,592** already-landed LLPIN-shaped records and expose **+1 exact LLP–LEI link** demonstrated locally. A04, A08, A34. |
| 3 | **Obtain a permitted GLEIF Golden Copy bulk feed filtered to India** | The saved responses reported **411,277** compared with **10,000** landed. The bulk channel would remove the REST cap for that load. Added overlap is **not determinable from the repo**. The prior bulk-host robots check failed closed. A05. [Run log, lines 6–9](docs/runs/2026-11-18_run.md#L6) |
| 4 | **Add licensed GSTIN verification for real identifiers** | **5,094** GLEIF references pass checksum and could inform an authorized pilot. There are **0** fixture overlaps. A licensed GSP/API supplies status and an authorized CIN crosswalk would support MCA linkage. Added matches are **not determinable from the repo**. A06, A31, A35. [GST production gap, lines 127–133](APPROACH.md#L127) |
| 5 | **Pilot a reviewed fuzzy name-match table** | The normalized-name baseline yields **1** unlinked candidate with the same pincode. Fuzzy coverage and precision are **not determinable from the repo**. Persist candidate evidence and decisions independently of exact identifier links. A30, A34. |

---

## **Appendix**

**Observed.** The audit used `warehouse/zintrl.duckdb` with `read_only=True` and extension autoload and autoinstall disabled. There were no network calls, loads or ingestions. Run the SQL below from the repository root in order in one read-only connection. `TEMP` objects are session-only. Local state and checksum checks use the captured data.

### **A01 Catalog and row counts**

```sql
SELECT table_schema || '.' || table_name AS relation, table_type,
       (SELECT string_agg(column_name || ' ' || data_type, ', ' ORDER BY ordinal_position)
        FROM information_schema.columns c
        WHERE (c.table_schema,c.table_name)=(t.table_schema,t.table_name)) AS columns,
       (SELECT string_agg(constraint_type || ' (' || array_to_string(constraint_column_names, ', ') || ')', ', ')
        FROM duckdb_constraints() d
        WHERE (d.schema_name,d.table_name)=(t.table_schema,t.table_name)
          AND constraint_type IN ('PRIMARY KEY','UNIQUE','FOREIGN KEY')) AS keys
FROM information_schema.tables t ORDER BY 1;
```

### **A02 Relation counts**

```sql
SELECT 'raw_staging.stg_gstin' AS relation, count(*) AS rows FROM raw_staging.stg_gstin
UNION ALL
SELECT 'raw_staging.stg_hsn_sac' AS relation, count(*) AS rows FROM raw_staging.stg_hsn_sac
UNION ALL
SELECT 'raw_staging.stg_ifsc' AS relation, count(*) AS rows FROM raw_staging.stg_ifsc
UNION ALL
SELECT 'raw_staging.stg_lei' AS relation, count(*) AS rows FROM raw_staging.stg_lei
UNION ALL
SELECT 'raw_staging.stg_mca' AS relation, count(*) AS rows FROM raw_staging.stg_mca
UNION ALL
SELECT 'raw_staging.stg_pincode' AS relation, count(*) AS rows FROM raw_staging.stg_pincode
UNION ALL
SELECT 'warehouse.dim_bank_branch' AS relation, count(*) AS rows FROM warehouse.dim_bank_branch
UNION ALL
SELECT 'warehouse.dim_company' AS relation, count(*) AS rows FROM warehouse.dim_company
UNION ALL
SELECT 'warehouse.dim_gstin' AS relation, count(*) AS rows FROM warehouse.dim_gstin
UNION ALL
SELECT 'warehouse.dim_hsn_sac' AS relation, count(*) AS rows FROM warehouse.dim_hsn_sac
UNION ALL
SELECT 'warehouse.dim_lei' AS relation, count(*) AS rows FROM warehouse.dim_lei
UNION ALL
SELECT 'warehouse.dim_pincode' AS relation, count(*) AS rows FROM warehouse.dim_pincode
UNION ALL
SELECT 'warehouse.dim_state' AS relation, count(*) AS rows FROM warehouse.dim_state
UNION ALL
SELECT 'warehouse.fact_company_status_snapshot' AS relation, count(*) AS rows FROM warehouse.fact_company_status_snapshot
UNION ALL
SELECT 'warehouse.fact_gst_registration' AS relation, count(*) AS rows FROM warehouse.fact_gst_registration
ORDER BY 1;
```

### **A03 In-memory audit views**

```sql
CREATE TEMP VIEW mc AS
SELECT *, substr(cin,1,1) AS listing, substr(cin,2,5) AS industry,
  substr(cin,7,2) AS state, try_cast(substr(cin,9,4) AS INTEGER) AS inc_year,
  substr(cin,13,3) AS ownership, substr(cin,16,6) AS registration_no
FROM warehouse.dim_company WHERE is_current;
CREATE TEMP VIEW lei AS SELECT * FROM warehouse.dim_lei;
CREATE TEMP VIEW pri AS SELECT * FROM warehouse.dim_pincode;
CREATE TEMP VIEW br AS SELECT * FROM warehouse.dim_bank_branch;
CREATE TEMP VIEW st AS SELECT * FROM warehouse.dim_state;
CREATE TEMP TABLE raw_mca_page AS
SELECT json AS page FROM read_json_objects(
    'data/raw/mca_company/2026-11-18/mca_page_*_offset_*.json', format='unstructured')
WHERE json_exists(json,'$.records');
CREATE TEMP TABLE raw_lei_page AS
SELECT json AS page FROM read_json_objects(
    'data/raw/gleif_lei/2026-11-18/gleif_in_page_*.json', format='unstructured')
WHERE json_exists(json,'$.data');
CREATE TEMP TABLE rm AS
SELECT r.value AS rec, r.value->>'CIN' AS reg_id, try_cast(page->>'offset' AS INTEGER) AS page_offset
FROM raw_mca_page p, LATERAL json_each(p.page,'$.records') r;
CREATE TEMP TABLE rl AS
SELECT r.value AS rec, r.value->>'id' AS raw_lei,
  r.value->>'$.attributes.entity.registeredAs' AS raw_reg,
  r.value->'$.attributes.entity.legalAddress' AS addr,
  r.value->>'$.attributes.entity.creationDate' AS creation_date,
  r.value->>'$.attributes.registration.initialRegistrationDate' AS initial_reg_date,
  r.value->>'$.attributes.registration.status' AS lei_registration_status
FROM raw_lei_page p, LATERAL json_each(p.page,'$.data') r;
CREATE TEMP TABLE mfit AS
SELECT mc.cin, lei.lei FROM mc JOIN lei ON mc.cin=lei.registered_as;
```

### **A04 Raw sample and identifier shapes**

```sql
SELECT 'MCA' AS source, count(*) AS rows, count(DISTINCT page_offset) AS pages,
  min(page_offset) AS min_offset, max(page_offset) AS max_offset, count(DISTINCT reg_id) AS distinct_ids,
  count_if(regexp_full_match(upper(trim(reg_id)), '[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}')) AS cin_shape,
  count_if(regexp_full_match(upper(trim(reg_id)), '[A-Z]{3}-[0-9]{4}')) AS llpin_shape,
  count_if(reg_id IS NULL) AS null_id
FROM rm;
```

### **A05 Raw GLEIF coverage and key inventory**

```sql
SELECT (SELECT count(*) FROM raw_lei_page) AS pages, count(*) AS records,
  (SELECT min(try_cast(page->>'$.meta.pagination.total' AS BIGINT)) FROM raw_lei_page) AS min_reported,
  (SELECT max(try_cast(page->>'$.meta.pagination.total' AS BIGINT)) FROM raw_lei_page) AS max_reported,
  count(DISTINCT raw_lei) AS distinct_lei,
  count_if(nullif(trim(addr->>'country'),'') IS NOT NULL) AS country,
  count_if(nullif(trim(addr->>'city'),'') IS NOT NULL) AS city,
  count_if(nullif(trim(addr->>'postalCode'),'') IS NOT NULL) AS postal,
  count_if(nullif(trim(addr->>'region'),'') IS NOT NULL) AS region,
  count_if(json_array_length(addr->'addressLines') > 0) AS street_lines,
  count_if(nullif(trim(initial_reg_date),'') IS NOT NULL) AS initial_reg,
  count_if(json_exists(rec,'$.relationships."direct-parent".links') AND json_type(rec,'$.relationships."direct-parent".links') <> 'NULL') AS direct_links,
  count_if(json_exists(rec,'$.relationships."ultimate-parent".links') AND json_type(rec,'$.relationships."ultimate-parent".links') <> 'NULL') AS ultimate_links
FROM rl;
```

### **A06 PAN and GSTIN fields or lookalikes**

```sql
WITH fields AS (
  SELECT 'MCA raw' AS src, lower(j.key) AS field FROM rm, LATERAL json_each(rec) j
  UNION ALL
  SELECT 'GLEIF raw', lower(j.key) FROM rl, LATERAL json_tree(rec) j WHERE j.key IS NOT NULL
  UNION ALL
  SELECT table_schema || '.' || table_name, lower(column_name) FROM information_schema.columns
  WHERE table_name IN ('stg_mca','stg_lei','dim_company','dim_lei','fact_company_status_snapshot')
)
SELECT src, count(DISTINCT field) AS fields,
       coalesce(string_agg(DISTINCT field, ', ') FILTER (
         WHERE regexp_matches(field,'(^|[^a-z])(pan|gst(in)?)([^a-z]|$)|tax.?id|permanent.?account')
           AND field <> 'gst_state_code'), 'none') AS tax_id_fields
FROM fields GROUP BY 1 ORDER BY 1;
```

### **A07 Registered-as diagnosis and normalization**

```sql
WITH candidates AS (
  SELECT lei.lei, registered_as, registration_authority_id, raw_reg,
     upper(regexp_replace(raw_reg,'^[[:space:]]+|[[:space:]]+$','','g')) AS raw_clean,
     regexp_extract(upper(trim(registered_as)), '([LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6})', 1) AS embedded_cin,
     regexp_replace(upper(trim(registered_as)), '[[:space:]]+', '', 'g') AS no_whitespace
  FROM lei LEFT JOIN rl ON lei.lei=rl.raw_lei
), cases AS (
  SELECT *, CASE
    WHEN registered_as IS NULL THEN 'null'
    WHEN trim(registered_as)='' THEN 'blank'
    WHEN mfit.cin IS NOT NULL THEN 'exact match'
    WHEN regexp_full_match(registered_as,'[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}') THEN 'CIN shape absent from MCA'
    WHEN regexp_full_match(registered_as,'[A-Z]{3}-[0-9]{4}') THEN 'LLPIN shape'
    WHEN regexp_full_match(registered_as,'[A-Z]{5}[0-9]{4}[A-Z]') THEN 'PAN shape only'
    WHEN regexp_full_match(registered_as,'[0-3][0-9][A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]') THEN 'GSTIN shape only'
    WHEN embedded_cin <> '' THEN 'embedded CIN shape'
    ELSE 'other reference' END AS diagnosis
  FROM candidates LEFT JOIN mfit USING (lei)
)
SELECT diagnosis, count(*) AS leis, count(DISTINCT registered_as) AS distinct_refs,
   count_if(trim(raw_reg) <> raw_reg) AS raw_trim_changes,
   count_if(upper(raw_reg) <> raw_reg) AS raw_case_changes,
   count_if(cr.cin IS NOT NULL AND raw_reg IS DISTINCT FROM registered_as) AS normalized_source_hits,
   count_if(cw.cin IS NOT NULL AND cin_match IS NULL) AS additional_whitespace_hits,
   count_if(ce.cin IS NOT NULL AND cin_match IS NULL) AS additional_embedded_hits,
   count_if(ct.cin IS NOT NULL AND cin_match IS NULL) AS additional_trim_upper_hits,
   count_if(cin_match IS NOT NULL AND raw_reg IS DISTINCT FROM cin_match) AS exact_warehouse_hits_absent_on_raw_string
FROM (SELECT *, cin AS cin_match FROM cases) a
LEFT JOIN mc cr ON a.raw_clean=cr.cin
LEFT JOIN mc cw ON a.no_whitespace=cw.cin
LEFT JOIN mc ce ON a.embedded_cin=ce.cin
LEFT JOIN mc ct ON upper(trim(a.registered_as))=ct.cin
GROUP BY 1 ORDER BY 2 DESC;
```

### **A08 Authority, linked LLPs and unmatched examples**

```sql
WITH x AS (
 SELECT registration_authority_id AS authority, count(*) AS rows,
   count_if(m.lei IS NOT NULL) AS exact_cin_hits,
   count_if(regexp_full_match(registered_as,'[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}')) AS cin_shaped_refs,
   count_if(regexp_full_match(registered_as,'[A-Z]{3}-[0-9]{4}')) AS llpin_shaped_refs,
   count_if(r.reg_id IS NOT NULL) AS raw_llp_hits
 FROM lei l LEFT JOIN mfit m USING (lei)
 LEFT JOIN (SELECT DISTINCT upper(trim(reg_id)) AS reg_id FROM rm
            WHERE regexp_full_match(upper(trim(reg_id)),'[A-Z]{3}-[0-9]{4}')) r
   ON r.reg_id=l.registered_as
 GROUP BY 1
)
SELECT * FROM x ORDER BY rows DESC, authority;
```

### **A09 Unmatched samples**

```sql
(SELECT 'CIN-like GLEIF miss' AS kind, registered_as AS example, registration_authority_id AS context
 FROM lei WHERE regexp_full_match(registered_as,'[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}') AND lei NOT IN (SELECT lei FROM mfit)
 ORDER BY registered_as LIMIT 4)
UNION ALL
(SELECT 'MCA miss', cin, state FROM mc WHERE cin NOT IN (SELECT cin FROM mfit) ORDER BY cin LIMIT 4)
UNION ALL
(SELECT 'other GLEIF reference', registered_as, registration_authority_id
 FROM lei WHERE registered_as IS NOT NULL AND NOT regexp_full_match(registered_as,'[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}')
   AND NOT regexp_full_match(registered_as,'[A-Z]{3}-[0-9]{4}')
 ORDER BY length(registered_as), registered_as LIMIT 4);
```

### **A10 Other in-memory audit views**

```sql
CREATE TEMP TABLE lei_region AS
SELECT l.lei,l.pincode,nullif(trim(upper(rl.addr->>'region')),'') AS region,
  CASE regexp_replace(trim(upper(rl.addr->>'region')), '^IN-', '')
    WHEN 'OR' THEN 'OD' WHEN 'TS' THEN 'TG' WHEN 'UA' THEN 'UK'
    ELSE regexp_replace(trim(upper(rl.addr->>'region')), '^IN-', '') END AS state_iso
FROM lei l LEFT JOIN rl ON l.lei=rl.raw_lei;
CREATE TEMP VIEW branch_original AS SELECT * FROM br WHERE pincode_source='original';
CREATE TEMP VIEW branch_inferred AS SELECT * FROM br WHERE pincode_source='inferred_from_district';
```

### **A11 Join pairs and coverage**

```sql
(WITH a AS (SELECT * FROM lei), b AS (SELECT * FROM mc),
  ak AS (SELECT registered_as,count(*) AS n FROM a GROUP BY registered_as),
  bk AS (SELECT cin,count(*) AS n FROM b GROUP BY cin),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.registered_as=b.cin
  )
  SELECT 'GLEIF → MCA' AS link, matched_pairs,
    (SELECT count(DISTINCT a.lei) FROM a SEMI JOIN bk b ON a.registered_as=b.cin) AS left_matched,
    (SELECT count(DISTINCT b.cin) FROM b SEMI JOIN ak a ON a.registered_as=b.cin) AS right_matched,
    (SELECT count(DISTINCT lei) FROM a) AS left_total,
    (SELECT count(DISTINCT cin) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM mc), b AS (SELECT * FROM st),
  ak AS (SELECT gst_state_code,count(*) AS n FROM a GROUP BY gst_state_code),
  bk AS (SELECT gst_state_code,count(*) AS n FROM b GROUP BY gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gst_state_code=b.gst_state_code
  )
  SELECT 'MCA → state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.gst_state_code) FROM b SEMI JOIN ak a ON a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT gst_state_code) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM br), b AS (SELECT * FROM st),
  ak AS (SELECT gst_state_code,count(*) AS n FROM a GROUP BY gst_state_code),
  bk AS (SELECT gst_state_code,count(*) AS n FROM b GROUP BY gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gst_state_code=b.gst_state_code
  )
  SELECT 'Branches → state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.ifsc) FROM a SEMI JOIN bk b ON a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.gst_state_code) FROM b SEMI JOIN ak a ON a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT ifsc) FROM a) AS left_total,
    (SELECT count(DISTINCT gst_state_code) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM warehouse.fact_gst_registration), b AS (SELECT * FROM st),
  ak AS (SELECT gst_state_code,count(*) AS n FROM a GROUP BY gst_state_code),
  bk AS (SELECT gst_state_code,count(*) AS n FROM b GROUP BY gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gst_state_code=b.gst_state_code
  )
  SELECT 'GST fixtures → state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.gstin) FROM a SEMI JOIN bk b ON a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.gst_state_code) FROM b SEMI JOIN ak a ON a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT gstin) FROM a) AS left_total,
    (SELECT count(DISTINCT gst_state_code) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM mc), b AS (SELECT * FROM br),
  ak AS (SELECT gst_state_code,count(*) AS n FROM a GROUP BY gst_state_code),
  bk AS (SELECT gst_state_code,count(*) AS n FROM b GROUP BY gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gst_state_code=b.gst_state_code
  )
  SELECT 'MCA → branches, state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.ifsc) FROM b SEMI JOIN ak a ON a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT ifsc) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM warehouse.dim_gstin), b AS (SELECT * FROM mc),
  ak AS (SELECT gst_state_code,count(*) AS n FROM a GROUP BY gst_state_code),
  bk AS (SELECT gst_state_code,count(*) AS n FROM b GROUP BY gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gst_state_code=b.gst_state_code
  )
  SELECT 'GST fixtures → MCA, state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.gstin) FROM a SEMI JOIN bk b ON a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.cin) FROM b SEMI JOIN ak a ON a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT gstin) FROM a) AS left_total,
    (SELECT count(DISTINCT cin) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM warehouse.dim_gstin), b AS (SELECT * FROM br),
  ak AS (SELECT gst_state_code,count(*) AS n FROM a GROUP BY gst_state_code),
  bk AS (SELECT gst_state_code,count(*) AS n FROM b GROUP BY gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gst_state_code=b.gst_state_code
  )
  SELECT 'GST fixtures → branches, state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.gstin) FROM a SEMI JOIN bk b ON a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.ifsc) FROM b SEMI JOIN ak a ON a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT gstin) FROM a) AS left_total,
    (SELECT count(DISTINCT ifsc) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM pri), b AS (SELECT * FROM st),
  ak AS (SELECT state_name,count(*) AS n FROM a GROUP BY state_name),
  bk AS (SELECT state_name,count(*) AS n FROM b GROUP BY state_name),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.state_name=b.state_name
  )
  SELECT 'Postal directory → state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.pincode) FROM a SEMI JOIN bk b ON a.state_name=b.state_name) AS left_matched,
    (SELECT count(DISTINCT b.gst_state_code) FROM b SEMI JOIN ak a ON a.state_name=b.state_name) AS right_matched,
    (SELECT count(DISTINCT pincode) FROM a) AS left_total,
    (SELECT count(DISTINCT gst_state_code) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM br), b AS (SELECT * FROM pri),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'Branches → postal directory' AS link, matched_pairs,
    (SELECT count(DISTINCT a.ifsc) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.pincode) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT ifsc) FROM a) AS left_total,
    (SELECT count(DISTINCT pincode) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM branch_original), b AS (SELECT * FROM pri),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'Address-extracted branches → postal directory' AS link, matched_pairs,
    (SELECT count(DISTINCT a.ifsc) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.pincode) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT ifsc) FROM a) AS left_total,
    (SELECT count(DISTINCT pincode) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM branch_inferred), b AS (SELECT * FROM pri),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'Inferred branches → postal directory' AS link, matched_pairs,
    (SELECT count(DISTINCT a.ifsc) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.pincode) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT ifsc) FROM a) AS left_total,
    (SELECT count(DISTINCT pincode) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM mc), b AS (SELECT * FROM pri),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'MCA → postal directory' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.pincode) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT pincode) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM lei), b AS (SELECT * FROM pri),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'GLEIF → postal directory' AS link, matched_pairs,
    (SELECT count(DISTINCT a.lei) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.pincode) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT lei) FROM a) AS left_total,
    (SELECT count(DISTINCT pincode) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM mc), b AS (SELECT * FROM br),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'MCA → branches, pincode' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.ifsc) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT ifsc) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM mc), b AS (SELECT * FROM br),
  ak AS (SELECT pincode, gst_state_code,count(*) AS n FROM a GROUP BY pincode, gst_state_code),
  bk AS (SELECT pincode, gst_state_code,count(*) AS n FROM b GROUP BY pincode, gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode AND a.gst_state_code=b.gst_state_code
  )
  SELECT 'MCA → branches, state and pincode' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.pincode=b.pincode AND a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.ifsc) FROM b SEMI JOIN ak a ON a.pincode=b.pincode AND a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT ifsc) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM mc), b AS (SELECT * FROM branch_original),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'MCA → address-extracted branches, pincode' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.ifsc) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT ifsc) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM lei), b AS (SELECT * FROM br),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'GLEIF → branches, pincode' AS link, matched_pairs,
    (SELECT count(DISTINCT a.lei) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.ifsc) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT lei) FROM a) AS left_total,
    (SELECT count(DISTINCT ifsc) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM lei), b AS (SELECT * FROM branch_original),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'GLEIF → address-extracted branches, pincode' AS link, matched_pairs,
    (SELECT count(DISTINCT a.lei) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.ifsc) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT lei) FROM a) AS left_total,
    (SELECT count(DISTINCT ifsc) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM lei), b AS (SELECT * FROM (SELECT pri.pincode,st.gst_state_code FROM st LEFT JOIN pri ON pri.state_name=st.state_name)),
  ak AS (SELECT pincode,count(*) AS n FROM a GROUP BY pincode),
  bk AS (SELECT pincode,count(*) AS n FROM b GROUP BY pincode),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.pincode=b.pincode
  )
  SELECT 'GLEIF → state, via postal directory' AS link, matched_pairs,
    (SELECT count(DISTINCT a.lei) FROM a SEMI JOIN bk b ON a.pincode=b.pincode) AS left_matched,
    (SELECT count(DISTINCT b.gst_state_code) FROM b SEMI JOIN ak a ON a.pincode=b.pincode) AS right_matched,
    (SELECT count(DISTINCT lei) FROM a) AS left_total,
    (SELECT count(DISTINCT gst_state_code) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM lei_region), b AS (SELECT * FROM st),
  ak AS (SELECT state_iso,count(*) AS n FROM a GROUP BY state_iso),
  bk AS (SELECT iso_state_code,count(*) AS n FROM b GROUP BY iso_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.state_iso=b.iso_state_code
  )
  SELECT 'GLEIF → state, raw legal region' AS link, matched_pairs,
    (SELECT count(DISTINCT a.lei) FROM a SEMI JOIN bk b ON a.state_iso=b.iso_state_code) AS left_matched,
    (SELECT count(DISTINCT b.gst_state_code) FROM b SEMI JOIN ak a ON a.state_iso=b.iso_state_code) AS right_matched,
    (SELECT count(DISTINCT lei) FROM a) AS left_total,
    (SELECT count(DISTINCT gst_state_code) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM warehouse.fact_company_status_snapshot), b AS (SELECT * FROM mc),
  ak AS (SELECT cin,count(*) AS n FROM a GROUP BY cin),
  bk AS (SELECT cin,count(*) AS n FROM b GROUP BY cin),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.cin=b.cin
  )
  SELECT 'MCA status fact → current MCA' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.cin=b.cin) AS left_matched,
    (SELECT count(DISTINCT b.cin) FROM b SEMI JOIN ak a ON a.cin=b.cin) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT cin) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM warehouse.fact_company_status_snapshot), b AS (SELECT * FROM st),
  ak AS (SELECT gst_state_code,count(*) AS n FROM a GROUP BY gst_state_code),
  bk AS (SELECT gst_state_code,count(*) AS n FROM b GROUP BY gst_state_code),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gst_state_code=b.gst_state_code
  )
  SELECT 'MCA status fact → state' AS link, matched_pairs,
    (SELECT count(DISTINCT a.cin) FROM a SEMI JOIN bk b ON a.gst_state_code=b.gst_state_code) AS left_matched,
    (SELECT count(DISTINCT b.gst_state_code) FROM b SEMI JOIN ak a ON a.gst_state_code=b.gst_state_code) AS right_matched,
    (SELECT count(DISTINCT cin) FROM a) AS left_total,
    (SELECT count(DISTINCT gst_state_code) FROM b) AS right_total
  FROM covered)
UNION ALL
(WITH a AS (SELECT * FROM warehouse.fact_gst_registration), b AS (SELECT * FROM warehouse.dim_gstin),
  ak AS (SELECT gstin,count(*) AS n FROM a GROUP BY gstin),
  bk AS (SELECT gstin,count(*) AS n FROM b GROUP BY gstin),
  covered AS (
    SELECT coalesce(sum(a.n*b.n),0) AS matched_pairs FROM ak a JOIN bk b ON a.gstin=b.gstin
  )
  SELECT 'GST fact → fixture dimension' AS link, matched_pairs,
    (SELECT count(DISTINCT a.gstin) FROM a SEMI JOIN bk b ON a.gstin=b.gstin) AS left_matched,
    (SELECT count(DISTINCT b.gstin) FROM b SEMI JOIN ak a ON a.gstin=b.gstin) AS right_matched,
    (SELECT count(DISTINCT gstin) FROM a) AS left_total,
    (SELECT count(DISTINCT gstin) FROM b) AS right_total
  FROM covered);
```

### **A12 GSTIN fixture checks**

```sql
WITH f AS (
 SELECT *, substr(gstin,1,2) AS state, substr(gstin,3,10) AS pan,
        substr(gstin,14,1) AS char14, '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ' AS alphabet
 FROM warehouse.dim_gstin
), digits AS (
 SELECT gstin,
   (strpos(alphabet,substr(gstin,i,1))-1) * CASE WHEN i % 2 = 0 THEN 2 ELSE 1 END AS w
 FROM f, range(1,15) AS n(i)
), totals AS (
 SELECT gstin, sum(w//36 + w%36)::BIGINT AS total FROM digits GROUP BY 1
), x AS (
 SELECT f.*, substr(alphabet,1+((36-total%36)%36),1) AS expected
 FROM f JOIN totals USING(gstin)
)
SELECT gstin, legal_name, registration_status, length(gstin) AS len,
 regexp_full_match(gstin,'[0-3][0-9][A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]') AS pattern,
 state, st.state_name, state= x.gst_state_code AND st.state_name IS NOT NULL AS state_valid,
 pan, regexp_full_match(pan,'[A-Z]{5}[0-9]{4}[A-Z]') AS pan_shape,
 char14, expected, substr(gstin,15,1) AS actual, expected=actual AS recomputed_checksum,
 checksum_valid AS stored_checksum
FROM x LEFT JOIN st ON st.gst_state_code=x.state ORDER BY state;
```

### **A13 Branch provenance and directory mismatches**

```sql
SELECT coalesce(pincode_source,'missing') AS source, count(*) AS branches,
 round(100.0*count(*)/sum(count(*)) OVER (),2) AS pct,
 count(DISTINCT b.pincode) AS pins, count_if(p.pincode IS NOT NULL) AS directory_hits,
 count_if(b.pincode IS NOT NULL AND p.pincode IS NULL) AS orphan_pins,
 count_if(p.pincode IS NOT NULL AND b.state_name <> p.state_name) AS differs_from_postal_state
FROM br b LEFT JOIN pri p USING(pincode) GROUP BY 1 ORDER BY 2 DESC;
```

### **A14 Address availability**

```sql
SELECT 'MCA' AS dataset, count(*) AS rows, count_if(nullif(trim(registered_address),'') IS NOT NULL) AS address,
  count_if(nullif(trim(state_name),'') IS NOT NULL) AS state, count_if(gst_state_code IS NOT NULL) AS state_code,
  count_if(nullif(trim(pincode),'') IS NOT NULL) AS pincode, NULL::BIGINT AS city, NULL::BIGINT AS country
FROM mc
UNION ALL
SELECT 'GLEIF', count(*), NULL, NULL, NULL,
 count_if(nullif(trim(pincode),'') IS NOT NULL),
 count_if(nullif(trim(city),'') IS NOT NULL), count_if(nullif(trim(country),'') IS NOT NULL)
FROM lei
UNION ALL
SELECT 'Branches', count(*), count_if(nullif(trim(address),'') IS NOT NULL),
 count_if(nullif(trim(state_name),'') IS NOT NULL), count_if(gst_state_code IS NOT NULL),
 count_if(nullif(trim(pincode),'') IS NOT NULL), count_if(nullif(trim(city),'') IS NOT NULL), NULL
FROM br;
```

### **A15 Unmatched geography and key gaps**

```sql
SELECT 'MCA postal' AS link, count_if(m.pincode IS NULL) AS missing_key,
 count_if(m.pincode IS NOT NULL AND p.pincode IS NULL) AS orphan,
 count_if(p.pincode IS NOT NULL AND m.state_name IS DISTINCT FROM p.state_name) AS state_conflict
FROM mc m LEFT JOIN pri p USING(pincode)
UNION ALL
SELECT 'GLEIF postal',count_if(l.pincode IS NULL),
 count_if(l.pincode IS NOT NULL AND p.pincode IS NULL),
 count_if(p.pincode IS NOT NULL AND s.state_name IS NOT NULL AND s.state_name <> p.state_name)
FROM lei_region l LEFT JOIN pri p USING(pincode) LEFT JOIN st s ON l.state_iso=s.iso_state_code
UNION ALL
SELECT 'Branch state',count_if(b.gst_state_code IS NULL),
 count_if(b.gst_state_code IS NOT NULL AND s.gst_state_code IS NULL),NULL
FROM br b LEFT JOIN st s USING(gst_state_code)
UNION ALL
SELECT 'GLEIF raw region', count_if(l.region IS NULL),
 count_if(l.region IS NOT NULL AND s.iso_state_code IS NULL),NULL
FROM lei_region l LEFT JOIN st s ON l.state_iso=s.iso_state_code
UNION ALL
SELECT 'GLEIF postal state',count_if(p.state_name IS NULL),
 count_if(p.state_name IS NOT NULL AND s.state_name IS NULL),NULL
FROM lei l LEFT JOIN pri p USING(pincode) LEFT JOIN st s ON p.state_name=s.state_name
UNION ALL
SELECT 'Postal directory state',count_if(p.state_name IS NULL),
 count_if(p.state_name IS NOT NULL AND s.state_name IS NULL),NULL
FROM pri p LEFT JOIN st s USING(state_name)
UNION ALL
SELECT 'MCA branch pincode',count_if(m.pincode IS NULL),
 count_if(m.pincode IS NOT NULL AND b.pincode IS NULL),NULL
FROM mc m LEFT JOIN (SELECT DISTINCT pincode FROM br) b USING(pincode)
UNION ALL
SELECT 'GLEIF branch pincode',count_if(l.pincode IS NULL),
 count_if(l.pincode IS NOT NULL AND b.pincode IS NULL),NULL
FROM lei l LEFT JOIN (SELECT DISTINCT pincode FROM br) b USING(pincode)
UNION ALL
SELECT 'MCA branch pincode, original',count_if(m.pincode IS NULL),
 count_if(m.pincode IS NOT NULL AND b.pincode IS NULL),NULL
FROM mc m LEFT JOIN (SELECT DISTINCT pincode FROM branch_original) b USING(pincode)
UNION ALL
SELECT 'GLEIF branch pincode, original',count_if(l.pincode IS NULL),
 count_if(l.pincode IS NOT NULL AND b.pincode IS NULL),NULL
FROM lei l LEFT JOIN (SELECT DISTINCT pincode FROM branch_original) b USING(pincode);
```

### **A16 Geography exception examples**

```sql
(SELECT 'branch state' AS kind, state_name AS example, count(*) AS rows
 FROM br WHERE gst_state_code IS NULL GROUP BY 2 ORDER BY 3 DESC,2 LIMIT 6)
UNION ALL
(SELECT 'GLEIF raw region', region, count(*) FROM lei_region l LEFT JOIN st ON l.state_iso=st.iso_state_code
 WHERE region IS NOT NULL AND st.iso_state_code IS NULL GROUP BY 2 ORDER BY 3 DESC,2 LIMIT 4)
UNION ALL
(SELECT 'postal state', pri.state_name, count(*) FROM pri LEFT JOIN st USING(state_name)
 WHERE gst_state_code IS NULL GROUP BY 2 ORDER BY 3 DESC,2 LIMIT 4)
UNION ALL
(SELECT 'MCA orphan pincode', mc.pincode, count(*) FROM mc LEFT JOIN pri USING(pincode)
 WHERE mc.pincode IS NOT NULL AND pri.pincode IS NULL GROUP BY 2 ORDER BY 3 DESC,2 LIMIT 4)
UNION ALL
(SELECT 'GLEIF orphan pincode', lei.pincode, count(*) FROM lei LEFT JOIN pri USING(pincode)
 WHERE lei.pincode IS NOT NULL AND pri.pincode IS NULL GROUP BY 2 ORDER BY 3 DESC,2 LIMIT 4);
```

### **A17 Pincode backfill ambiguity and concentration**

```sql
WITH district_pins AS (
  SELECT state_name, district, count(*) AS options FROM pri GROUP BY 1,2
), by_pin AS (
  SELECT pincode, count_if(pincode_source='original') AS original,
         count_if(pincode_source='inferred_from_district') AS inferred
  FROM br WHERE pincode IS NOT NULL GROUP BY 1
)
SELECT 'district options' AS analysis, coalesce(max(options),0)::BIGINT AS max_options,
  count_if(options>1) AS multi_option_rows,count_if(options=1) AS single_option_rows,
  count_if(options IS NULL) AS missing_district_match,NULL AS pincode
FROM branch_inferred b LEFT JOIN district_pins d
  ON b.state_name=d.state_name AND upper(trim(b.district))=d.district
UNION ALL
(SELECT 'top assigned pincode',NULL,inferred,original,NULL,pincode
 FROM by_pin ORDER BY inferred DESC, pincode LIMIT 5);
```

### **A18 Key null and blank rates**

```sql
SELECT 'raw_staging.stg_gstin' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(gstin AS VARCHAR) AS gstin, cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(pan_segment AS VARCHAR) AS pan_segment FROM raw_staging.stg_gstin)
UNPIVOT INCLUDE NULLS (val FOR col IN (gstin, gst_state_code, pan_segment)) GROUP BY col
UNION ALL
SELECT 'raw_staging.stg_hsn_sac' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(code_type AS VARCHAR) AS code_type, cast(tariff_code AS VARCHAR) AS tariff_code, cast(chapter_or_group AS VARCHAR) AS chapter_or_group FROM raw_staging.stg_hsn_sac)
UNPIVOT INCLUDE NULLS (val FOR col IN (code_type, tariff_code, chapter_or_group)) GROUP BY col
UNION ALL
SELECT 'raw_staging.stg_ifsc' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(ifsc AS VARCHAR) AS ifsc, cast(bank_code AS VARCHAR) AS bank_code, cast(city AS VARCHAR) AS city, cast(district AS VARCHAR) AS district, cast(state_name AS VARCHAR) AS state_name, cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(pincode AS VARCHAR) AS pincode, cast(pincode_source AS VARCHAR) AS pincode_source, cast(micr AS VARCHAR) AS micr FROM raw_staging.stg_ifsc)
UNPIVOT INCLUDE NULLS (val FOR col IN (ifsc, bank_code, city, district, state_name, gst_state_code, pincode, pincode_source, micr)) GROUP BY col
UNION ALL
SELECT 'raw_staging.stg_lei' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(lei AS VARCHAR) AS lei, cast(registered_as AS VARCHAR) AS registered_as, cast(registration_authority_id AS VARCHAR) AS registration_authority_id, cast(city AS VARCHAR) AS city, cast(country AS VARCHAR) AS country, cast(pincode AS VARCHAR) AS pincode FROM raw_staging.stg_lei)
UNPIVOT INCLUDE NULLS (val FOR col IN (lei, registered_as, registration_authority_id, city, country, pincode)) GROUP BY col
UNION ALL
SELECT 'raw_staging.stg_mca' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(cin AS VARCHAR) AS cin, cast(cin_state_code AS VARCHAR) AS cin_state_code, cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(state_name AS VARCHAR) AS state_name, cast(pincode AS VARCHAR) AS pincode, cast(industry_code AS VARCHAR) AS industry_code, cast(registration_number AS VARCHAR) AS registration_number FROM raw_staging.stg_mca)
UNPIVOT INCLUDE NULLS (val FOR col IN (cin, cin_state_code, gst_state_code, state_name, pincode, industry_code, registration_number)) GROUP BY col
UNION ALL
SELECT 'raw_staging.stg_pincode' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(pincode AS VARCHAR) AS pincode, cast(state_name AS VARCHAR) AS state_name, cast(district AS VARCHAR) AS district FROM raw_staging.stg_pincode)
UNPIVOT INCLUDE NULLS (val FOR col IN (pincode, state_name, district)) GROUP BY col
UNION ALL
SELECT 'warehouse.dim_bank_branch' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(ifsc AS VARCHAR) AS ifsc, cast(bank_code AS VARCHAR) AS bank_code, cast(city AS VARCHAR) AS city, cast(district AS VARCHAR) AS district, cast(state_name AS VARCHAR) AS state_name, cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(pincode AS VARCHAR) AS pincode, cast(pincode_source AS VARCHAR) AS pincode_source, cast(micr AS VARCHAR) AS micr FROM warehouse.dim_bank_branch)
UNPIVOT INCLUDE NULLS (val FOR col IN (ifsc, bank_code, city, district, state_name, gst_state_code, pincode, pincode_source, micr)) GROUP BY col
UNION ALL
SELECT 'warehouse.dim_company' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(company_sk AS VARCHAR) AS company_sk, cast(cin AS VARCHAR) AS cin, cast(cin_state_code AS VARCHAR) AS cin_state_code, cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(state_name AS VARCHAR) AS state_name, cast(pincode AS VARCHAR) AS pincode, cast(industry_code AS VARCHAR) AS industry_code, cast(registration_number AS VARCHAR) AS registration_number, cast(valid_from AS VARCHAR) AS valid_from FROM warehouse.dim_company)
UNPIVOT INCLUDE NULLS (val FOR col IN (company_sk, cin, cin_state_code, gst_state_code, state_name, pincode, industry_code, registration_number, valid_from)) GROUP BY col
UNION ALL
SELECT 'mc' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(cin AS VARCHAR) AS cin FROM mc)
UNPIVOT INCLUDE NULLS (val FOR col IN (cin)) GROUP BY col
UNION ALL
SELECT 'warehouse.dim_gstin' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(gstin AS VARCHAR) AS gstin, cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(pan_segment AS VARCHAR) AS pan_segment FROM warehouse.dim_gstin)
UNPIVOT INCLUDE NULLS (val FOR col IN (gstin, gst_state_code, pan_segment)) GROUP BY col
UNION ALL
SELECT 'warehouse.dim_hsn_sac' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(code_type AS VARCHAR) AS code_type, cast(tariff_code AS VARCHAR) AS tariff_code, cast(chapter_or_group AS VARCHAR) AS chapter_or_group FROM warehouse.dim_hsn_sac)
UNPIVOT INCLUDE NULLS (val FOR col IN (code_type, tariff_code, chapter_or_group)) GROUP BY col
UNION ALL
SELECT 'warehouse.dim_lei' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(lei AS VARCHAR) AS lei, cast(registered_as AS VARCHAR) AS registered_as, cast(registration_authority_id AS VARCHAR) AS registration_authority_id, cast(city AS VARCHAR) AS city, cast(country AS VARCHAR) AS country, cast(pincode AS VARCHAR) AS pincode FROM warehouse.dim_lei)
UNPIVOT INCLUDE NULLS (val FOR col IN (lei, registered_as, registration_authority_id, city, country, pincode)) GROUP BY col
UNION ALL
SELECT 'warehouse.dim_pincode' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(pincode AS VARCHAR) AS pincode, cast(state_name AS VARCHAR) AS state_name, cast(district AS VARCHAR) AS district FROM warehouse.dim_pincode)
UNPIVOT INCLUDE NULLS (val FOR col IN (pincode, state_name, district)) GROUP BY col
UNION ALL
SELECT 'warehouse.dim_state' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(iso_state_code AS VARCHAR) AS iso_state_code, cast(state_name AS VARCHAR) AS state_name FROM warehouse.dim_state)
UNPIVOT INCLUDE NULLS (val FOR col IN (gst_state_code, iso_state_code, state_name)) GROUP BY col
UNION ALL
SELECT 'warehouse.fact_company_status_snapshot' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(snapshot_date AS VARCHAR) AS snapshot_date, cast(cin AS VARCHAR) AS cin, cast(gst_state_code AS VARCHAR) AS gst_state_code FROM warehouse.fact_company_status_snapshot)
UNPIVOT INCLUDE NULLS (val FOR col IN (snapshot_date, cin, gst_state_code)) GROUP BY col
UNION ALL
SELECT 'warehouse.fact_gst_registration' AS relation, col AS key, count(*) AS rows,
 count_if(val IS NULL) AS nulls, round(100.0*nulls/count(*),2) AS null_pct,
 count_if(trim(val) = '') AS blanks, round(100.0*blanks/count(*),2) AS blank_pct
FROM (SELECT cast(snapshot_date AS VARCHAR) AS snapshot_date, cast(gstin AS VARCHAR) AS gstin, cast(gst_state_code AS VARCHAR) AS gst_state_code, cast(pan_segment AS VARCHAR) AS pan_segment FROM warehouse.fact_gst_registration)
UNPIVOT INCLUDE NULLS (val FOR col IN (snapshot_date, gstin, gst_state_code, pan_segment)) GROUP BY col
ORDER BY 1,2;
```

### **A19 Uniqueness checks**

```sql
SELECT 'raw_staging.stg_gstin' AS relation, 'gstin' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM raw_staging.stg_gstin GROUP BY gstin)
UNION ALL
SELECT 'raw_staging.stg_hsn_sac' AS relation, 'code_type,tariff_code' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM raw_staging.stg_hsn_sac GROUP BY code_type,tariff_code)
UNION ALL
SELECT 'raw_staging.stg_ifsc' AS relation, 'ifsc' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM raw_staging.stg_ifsc GROUP BY ifsc)
UNION ALL
SELECT 'raw_staging.stg_lei' AS relation, 'lei' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM raw_staging.stg_lei GROUP BY lei)
UNION ALL
SELECT 'raw_staging.stg_mca' AS relation, 'cin' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM raw_staging.stg_mca GROUP BY cin)
UNION ALL
SELECT 'raw_staging.stg_pincode' AS relation, 'pincode' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM raw_staging.stg_pincode GROUP BY pincode)
UNION ALL
SELECT 'warehouse.dim_bank_branch' AS relation, 'ifsc' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_bank_branch GROUP BY ifsc)
UNION ALL
SELECT 'warehouse.dim_company' AS relation, 'company_sk' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_company GROUP BY company_sk)
UNION ALL
SELECT 'warehouse.dim_company' AS relation, 'cin,valid_from' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_company GROUP BY cin,valid_from)
UNION ALL
SELECT 'mc' AS relation, 'cin' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM mc GROUP BY cin)
UNION ALL
SELECT 'warehouse.dim_gstin' AS relation, 'gstin' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_gstin GROUP BY gstin)
UNION ALL
SELECT 'warehouse.dim_hsn_sac' AS relation, 'code_type,tariff_code' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_hsn_sac GROUP BY code_type,tariff_code)
UNION ALL
SELECT 'warehouse.dim_lei' AS relation, 'lei' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_lei GROUP BY lei)
UNION ALL
SELECT 'warehouse.dim_pincode' AS relation, 'pincode' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_pincode GROUP BY pincode)
UNION ALL
SELECT 'warehouse.dim_state' AS relation, 'gst_state_code' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_state GROUP BY gst_state_code)
UNION ALL
SELECT 'warehouse.dim_state' AS relation, 'iso_state_code' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_state GROUP BY iso_state_code)
UNION ALL
SELECT 'warehouse.dim_state' AS relation, 'state_name' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.dim_state GROUP BY state_name)
UNION ALL
SELECT 'warehouse.fact_company_status_snapshot' AS relation, 'snapshot_date,cin' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.fact_company_status_snapshot GROUP BY snapshot_date,cin)
UNION ALL
SELECT 'warehouse.fact_gst_registration' AS relation, 'snapshot_date,gstin' AS key, count_if(n>1) AS duplicate_groups,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS duplicate_extra_rows
FROM (SELECT count(*) AS n FROM warehouse.fact_gst_registration GROUP BY snapshot_date,gstin)
ORDER BY 1,2;
```

### **A20 Referential key reuse and identifier validity**

```sql
WITH char_map AS (
  SELECT lei, i,
    CASE WHEN regexp_full_match(substr(lei,i,1),'[A-Z]') THEN (ascii(substr(lei,i,1))-55)::VARCHAR
    ELSE substr(lei,i,1) END AS d
  FROM lei, range(1,21) p(i)
  WHERE regexp_full_match(lei,'[A-Z0-9]{18}[0-9]{2}')
), expanded AS (
  SELECT lei, string_agg(d,'' ORDER BY i) AS digits FROM char_map GROUP BY 1
)
SELECT 'LEI' AS id_type, count(*) AS rows, count_if(length(l.lei)=20) AS length_ok,
 count_if(e.lei IS NOT NULL) AS pattern_ok,
 count_if(try_cast(e.digits AS HUGEINT)%97=1) AS checksum_ok
FROM lei l LEFT JOIN expanded e USING(lei)
UNION ALL
SELECT 'CIN',count(*),count_if(length(cin)=21),
 count_if(regexp_full_match(cin,'[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}')),NULL
FROM warehouse.dim_company
UNION ALL
SELECT 'IFSC',count(*),count_if(length(ifsc)=11),
 count_if(regexp_full_match(ifsc,'[A-Z]{4}0[A-Z0-9]{6}')),NULL
FROM br
UNION ALL
SELECT 'Directory pincode',count(*),count_if(length(pincode)=6),
 count_if(regexp_full_match(pincode,'[0-9]{6}')),NULL
FROM pri;
```

### **A21 Repeated references and unmatched-side scope**

```sql
WITH repeated AS (
 SELECT registered_as,count(*) AS n,count(DISTINCT registration_authority_id) AS authorities
 FROM lei WHERE nullif(trim(registered_as),'') IS NOT NULL GROUP BY 1
)
SELECT count(*) AS distinct_filled_refs,count_if(n>1) AS repeated_refs,
 coalesce(sum(n-1) FILTER (WHERE n>1),0) AS extra_ref_rows,
 count_if(n>1 AND authorities>1) AS repeated_refs_multi_authority,
 (SELECT count(*) FROM mc WHERE cin NOT IN (SELECT cin FROM mfit)) AS unmatched_mca,
 (SELECT count(*) FROM lei WHERE lei NOT IN (SELECT lei FROM mfit)) AS unmatched_lei,
 (SELECT count(*) FROM warehouse.dim_company WHERE NOT is_current) AS historical_company_rows,
 (SELECT count(DISTINCT snapshot_date) FROM warehouse.fact_company_status_snapshot) AS mca_snapshot_dates,
 (SELECT count(DISTINCT snapshot_date) FROM warehouse.fact_gst_registration) AS gst_snapshot_dates
FROM repeated;
```

### **A22 CIN decode consistency and age**

```sql
SELECT count(*) AS rows, min(inc_year) AS earliest_year, max(inc_year) AS latest_year,
 count_if(inc_year IS NULL OR inc_year<1800 OR inc_year>year(try_cast(ingested_at AS TIMESTAMPTZ) AT TIME ZONE 'UTC')) AS year_screen_fail,
 count_if(s.iso_state_code IS NULL) AS state_outside_master,
 count_if(inc_year IS DISTINCT FROM incorporation_year OR industry IS DISTINCT FROM industry_code
          OR state IS DISTINCT FROM cin_state_code OR ownership IS DISTINCT FROM ownership_type
          OR registration_no IS DISTINCT FROM registration_number) AS stored_decoding_diff,
 count_if(s.gst_state_code IS DISTINCT FROM mc.gst_state_code) AS operational_state_diff,
 count_if(upper(trim(listing_status)) IS DISTINCT FROM CASE listing WHEN 'L' THEN 'LISTED' ELSE 'UNLISTED' END) AS source_listing_diff,
 count_if(try_cast(registration_date AS DATE) IS NOT NULL) AS parseable_registration_date,
 count_if(year(try_cast(registration_date AS DATE)) <> inc_year) AS registration_year_diff,
 min(2026-inc_year) AS min_calendar_age,max(2026-inc_year) AS max_calendar_age,
 median(2026-inc_year) AS median_calendar_age
FROM mc LEFT JOIN st s ON state=iso_state_code;
```

### **A23 MCA snapshot distributions**

```sql
SELECT 'CIN state' AS dimension, state AS value, count(*) AS companies FROM mc GROUP BY state
UNION ALL
SELECT 'Incorporation decade', (10*(inc_year//10))::VARCHAR || 's',count(*) FROM mc GROUP BY 2
UNION ALL
SELECT 'CIN listing', listing,count(*) FROM mc GROUP BY 2
UNION ALL
SELECT 'CIN ownership', ownership,count(*) FROM mc GROUP BY 2
UNION ALL
SELECT 'MCA status', company_status,count(*) FROM mc GROUP BY 2
UNION ALL
SELECT 'Calendar age', CASE WHEN 2026-inc_year<5 THEN '00–04'
  WHEN 2026-inc_year<10 THEN '05–09' WHEN 2026-inc_year<20 THEN '10–19'
  WHEN 2026-inc_year<40 THEN '20–39' ELSE '40+' END,count(*) FROM mc GROUP BY 2
ORDER BY 1,3 DESC,2;
```

### **A24 Geographic overlay by state**

```sql
WITH a AS (SELECT gst_state_code,count(*) AS n FROM mc GROUP BY 1),
 b AS (SELECT gst_state_code,count(*) AS n,
              count_if(pincode_source='original') AS pins_original,
              count_if(pincode_source='inferred_from_district') AS pins_inferred
       FROM br GROUP BY 1),
 l AS (SELECT state_iso,count(*) AS n FROM lei_region GROUP BY 1),
 p AS (SELECT pri.state_name,count(DISTINCT lei.lei) AS n FROM pri JOIN lei USING(pincode) GROUP BY 1),
 lp AS (SELECT pri.state_name,count(DISTINCT pri.pincode) AS n FROM pri GROUP BY 1)
SELECT st.state_name,coalesce(a.n,0) AS mca,coalesce(l.n,0) AS gleif_raw_region,
 coalesce(p.n,0) AS gleif_postal_state,coalesce(b.n,0) AS bank_branches,
 coalesce(b.pins_original,0) AS branch_address_extracted,coalesce(b.pins_inferred,0) AS branch_inferred,
 coalesce(lp.n,0) AS directory_pincodes,
 round(1.0*branch_address_extracted/nullif(directory_pincodes,0),2) AS extracted_branches_per_directory_pincode
FROM st LEFT JOIN a USING(gst_state_code) LEFT JOIN b USING(gst_state_code)
LEFT JOIN l ON st.iso_state_code=l.state_iso LEFT JOIN p USING(state_name) LEFT JOIN lp USING(state_name)
ORDER BY mca DESC, st.state_name;
```

### **A25 Shared postcode overlay**

```sql
WITH m AS (SELECT pincode,count(*) AS n FROM mc GROUP BY 1),
 l AS (SELECT pincode,count(*) AS n FROM lei GROUP BY 1),
 b AS (SELECT pincode,count_if(pincode_source='original') AS original,
              count_if(pincode_source='inferred_from_district') AS inferred FROM br GROUP BY 1)
SELECT count_if(m.n>0) AS has_mca, count_if(l.n>0) AS has_gleif,
 count_if(b.original>0) AS has_address_extracted_branch,
 count_if(m.n>0 AND l.n>0) AS has_both_entities,
 count_if(m.n>0 AND l.n>0 AND b.original>0) AS all_three_extracted_branch,
 count_if(m.n>0 AND l.n>0 AND coalesce(b.original,0)=0 AND b.inferred>0) AS all_three_inference_only
FROM pri LEFT JOIN m USING(pincode) LEFT JOIN l USING(pincode) LEFT JOIN b USING(pincode);
```

### **A26 Exact match pairs with raw evidence**

```sql
WITH x AS (
 SELECT m.cin, l.lei, m.company_name AS mca_name,l.legal_name AS gleif_name,
   regexp_replace(upper(trim(m.company_name)),'[^A-Z0-9]+','','g') AS mca_name_key,
   regexp_replace(upper(trim(l.legal_name)),'[^A-Z0-9]+','','g') AS gleif_name_key,
   m.state,m.listing,m.inc_year,m.industry,m.ownership,
   m.company_status,l.entity_status,r.lei_registration_status,r.initial_reg_date,r.creation_date,
   m.pincode AS mca_pincode,l.pincode AS gleif_pincode,m.registered_address,
   array_to_string(from_json(r.addr->'addressLines','["VARCHAR"]'),' ') AS legal_address_lines,
   r.addr->>'city' AS gleif_city, r.addr->>'region' AS gleif_region,
   json_exists(r.rec,'$.relationships."direct-parent".links') AND json_type(r.rec,'$.relationships."direct-parent".links') <> 'NULL' AS direct_parent_link,
   json_exists(r.rec,'$.relationships."ultimate-parent".links') AND json_type(r.rec,'$.relationships."ultimate-parent".links') <> 'NULL' AS ultimate_parent_link,
   (SELECT count(*) FROM json_tree(r.rec->'$.relationships') j
    WHERE j.fullkey LIKE '%parent%' AND j.type='VARCHAR'
    AND regexp_full_match(json_extract_string(j.value,'$'),'[A-Z0-9]{18}[0-9]{2}')) AS inline_parent_lei_values
 FROM mfit f JOIN mc m USING(cin) JOIN lei l USING(lei) LEFT JOIN rl r ON l.lei=r.raw_lei
)
SELECT *,mca_name IS DISTINCT FROM gleif_name AS raw_name_diff,
 mca_name_key IS DISTINCT FROM gleif_name_key AS name_key_diff,
 regexp_replace(upper(registered_address),'[^A-Z0-9]','','g') =
 regexp_replace(upper(legal_address_lines),'[^A-Z0-9]','','g') AS address_line_equal,
 company_status IS DISTINCT FROM entity_status AS status_text_diff
FROM x ORDER BY cin;
```

### **A27 Matched vs unmatched MCA distributions**

```sql
WITH a AS (
 SELECT mc.*, EXISTS(SELECT 1 FROM mfit WHERE mfit.cin=mc.cin) AS matched FROM mc
), x AS (
 SELECT 'State' AS dimension,state AS value,matched FROM a
 UNION ALL SELECT 'Listing',listing,matched FROM a
 UNION ALL SELECT 'Industry',industry,matched FROM a
 UNION ALL SELECT 'Decade',(10*(inc_year//10))::VARCHAR || 's',matched FROM a
 UNION ALL SELECT 'Status',company_status,matched FROM a
)
SELECT dimension,value,count_if(matched) AS matched,count_if(NOT matched) AS unmatched
FROM x GROUP BY 1,2
QUALIFY count_if(matched)>0 OR row_number() OVER(
  PARTITION BY dimension ORDER BY count_if(NOT matched) DESC,value)<=5
ORDER BY dimension, matched DESC, unmatched DESC, value;
```

### **A28 Matched vs unmatched MCA ages**

```sql
SELECT EXISTS(SELECT 1 FROM mfit WHERE mfit.cin=mc.cin) AS matched,
 count(*) AS n,min(inc_year) AS min_year, max(inc_year) AS max_year,
 median(2026-inc_year) AS median_calendar_age
FROM mc GROUP BY 1 ORDER BY 1 DESC;
```

### **A29 Raw state, geo and join evidence detail**

```sql
SELECT 'MCA state sources differ' AS kind, state||' / '||mc.state_name AS label,count(*) AS rows
FROM mc LEFT JOIN st ON state=st.iso_state_code WHERE mc.gst_state_code IS DISTINCT FROM st.gst_state_code
GROUP BY 2
UNION ALL
SELECT 'Facts by date',snapshot_date,count(*) FROM warehouse.fact_company_status_snapshot GROUP BY 2
UNION ALL
SELECT 'GST fixture facts by date',snapshot_date,count(*) FROM warehouse.fact_gst_registration GROUP BY 2
UNION ALL
SELECT 'Tariff rows by staged type',code_type,count(*) FROM raw_staging.stg_hsn_sac GROUP BY 2
UNION ALL
SELECT 'Raw region alias',region,count(*) FROM lei_region
WHERE regexp_replace(region,'^IN-','') IN ('OR','TS','UA') GROUP BY 2
ORDER BY 1,3 DESC,2;
```

### **A30 Normalized name candidates outside the exact link**

```sql
WITH a AS (SELECT cin,regexp_replace(upper(company_name),'[^A-Z0-9]','','g') AS k
           FROM mc WHERE cin NOT IN (SELECT cin FROM mfit)),
 b AS (SELECT lei,regexp_replace(upper(legal_name),'[^A-Z0-9]','','g') AS k
           FROM lei WHERE lei NOT IN (SELECT lei FROM mfit)),
 ac AS (SELECT k,count(*) AS n FROM a WHERE k<>'' GROUP BY 1),
 bc AS (SELECT k,count(*) AS n FROM b WHERE k<>'' GROUP BY 1)
SELECT count(*) AS shared_keys,coalesce(sum(ac.n*bc.n),0) AS pair_candidates,
 count_if(ac.n=1 AND bc.n=1) AS one_to_one_keys,
 count_if(ac.n>1 OR bc.n>1) AS ambiguous_keys,
 coalesce(sum(ac.n) FILTER (WHERE ac.n=1 AND bc.n=1),0) AS one_to_one_mca
FROM ac JOIN bc USING(k);
```

### **A31 GST-format GLEIF references and fixture overlap**

```sql
WITH candidates AS (
 SELECT *, substr(registered_as,3,10) AS pan
 FROM lei
 WHERE regexp_full_match(registered_as,'[0-3][0-9][A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]')
), checksum AS (
 SELECT lei, sum(w//36+w%36)::BIGINT AS total FROM (
   SELECT lei, (strpos('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ', substr(registered_as,i,1))-1)
        * CASE WHEN i % 2 = 0 THEN 2 ELSE 1 END AS w
   FROM candidates, range(1,15) AS n(i)
 ) GROUP BY 1
)
SELECT coalesce(c.registration_authority_id,'(all)') AS authority, count(*) AS gstin_shaped,
 count_if(substr('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ',1+((36-total%36)%36),1)=substr(c.registered_as,15,1)) AS checksum_pass,
 count_if(st.gst_state_code IS NOT NULL) AS state_in_master,
 count_if(g.gstin IS NOT NULL) AS exact_fixture_gstin,
 count_if(p.pan_segment IS NOT NULL) AS fixture_pan_overlap,
 count(DISTINCT c.pan) AS distinct_embedded_pans
FROM candidates c JOIN checksum USING (lei)
LEFT JOIN st ON st.gst_state_code=substr(c.registered_as,1,2)
LEFT JOIN warehouse.dim_gstin g ON g.gstin=c.registered_as
LEFT JOIN (SELECT DISTINCT pan_segment FROM warehouse.dim_gstin) p ON p.pan_segment=c.pan
GROUP BY GROUPING SETS ((c.registration_authority_id),())
ORDER BY 2 DESC,1;
```

### **A32 Exact pair comparison summary**

```sql
SELECT count(*) AS pairs,
 count_if(m.company_name IS DISTINCT FROM l.legal_name) AS names_different,
 count_if(m.company_status IS DISTINCT FROM l.entity_status) AS status_values_differ,
 count_if(m.pincode IS NOT NULL AND l.pincode IS NOT NULL AND m.pincode=l.pincode) AS same_pincode,
 count_if(m.pincode IS NOT NULL AND l.pincode IS NOT NULL AND m.pincode<>l.pincode) AS different_pincode,
 count_if(m.pincode IS NULL OR l.pincode IS NULL) AS missing_pincode,
 count_if(m.company_status='ACTIVE' AND l.entity_status='ACTIVE') AS both_active,
 count_if(r.lei_registration_status='ISSUED') AS registration_issued,
 min(r.initial_reg_date) AS first_lei_registration,
 max(r.initial_reg_date) AS last_lei_registration,
 count_if(r.initial_reg_date IS NOT NULL) AS registration_dates,
 count_if(r.creation_date IS NOT NULL) AS entity_creation_dates,
 count_if(json_exists(r.rec,'$.relationships."direct-parent".links') AND
          json_exists(r.rec,'$.relationships."ultimate-parent".links') AND
          json_type(r.rec,'$.relationships."direct-parent".links') <> 'NULL' AND
          json_type(r.rec,'$.relationships."ultimate-parent".links') <> 'NULL') AS both_parent_link_objects,
 count_if(regexp_replace(upper(m.registered_address),'[^A-Z0-9]','','g') =
   regexp_replace(upper(array_to_string(from_json(r.addr->'addressLines','["VARCHAR"]'),' ')),'[^A-Z0-9]','','g')) AS same_street_text
FROM mfit f JOIN mc m USING(cin) JOIN lei l USING(lei) LEFT JOIN rl r ON r.raw_lei=l.lei;
```

### **A33 Tariff dimension positional mapping**

```sql
SELECT (SELECT count(*) FROM warehouse.dim_hsn_sac WHERE code_type IN ('HSN','SAC')) AS proper_type,
 (SELECT count(*) FROM warehouse.dim_hsn_sac WHERE tariff_code IN ('HSN','SAC')) AS type_in_code_column,
 count(*) AS reversed_stage_dimension_pairs,
 count_if(d.description IS DISTINCT FROM s.description) AS description_diff
FROM warehouse.dim_hsn_sac d JOIN raw_staging.stg_hsn_sac s
 ON d.code_type=s.tariff_code AND d.tariff_code=s.code_type;
```

### **A34 Local candidate examples**

```sql
WITH name_candidates AS (
  SELECT 'normalized company name' AS method,m.cin AS mca_id,l.lei,l.registered_as,
         m.company_name AS mca_name,l.legal_name AS gleif_name,m.pincode AS mca_pin,l.pincode AS lei_pin
  FROM mc m JOIN lei l ON regexp_replace(upper(m.company_name),'[^A-Z0-9]','','g')
     =regexp_replace(upper(l.legal_name),'[^A-Z0-9]','','g')
  WHERE regexp_matches(upper(m.company_name),'[A-Z0-9]')
       AND m.cin NOT IN (SELECT cin FROM mfit) AND l.lei NOT IN (SELECT lei FROM mfit)
)
SELECT * FROM name_candidates
UNION ALL
SELECT 'exact raw LLPIN',upper(trim(r.reg_id)),l.lei,l.registered_as,
       r.rec->>'CompanyName',l.legal_name,NULL,l.pincode
FROM rm r JOIN lei l ON upper(trim(r.reg_id))=l.registered_as
WHERE regexp_full_match(upper(trim(r.reg_id)),'[A-Z]{3}-[0-9]{4}');
```

### **A35 PAN shape fixture overlap and agency-scoped targets**

```sql
SELECT 'GLEIF standalone PAN-shaped references' AS test,count(*) AS eligible,
  count_if(p.pan_segment IS NOT NULL) AS matched
FROM lei l LEFT JOIN (SELECT DISTINCT pan_segment FROM warehouse.dim_gstin) p ON p.pan_segment=l.registered_as
WHERE regexp_full_match(l.registered_as,'[A-Z]{5}[0-9]{4}[A-Z]')
UNION ALL
SELECT 'CIN-shaped references under exact-match authority',
 count(*),count_if(f.cin IS NOT NULL)
FROM lei LEFT JOIN mfit f USING(lei)
WHERE registration_authority_id='RA000394'
 AND regexp_full_match(registered_as,'[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}');
```
