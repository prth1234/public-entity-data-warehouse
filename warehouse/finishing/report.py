"""Build the final report from the report-labeled SQL and preserved run evidence."""
from pathlib import Path
import json
import re
import duckdb

from warehouse.finishing.historical_reconciliation import reconcile


def fmt(value):
    if value is None:
        return '—'
    if isinstance(value,bool):
        return 'yes' if value else 'no'
    if isinstance(value,int):
        return f'{value:,}'
    if isinstance(value,float):
        return f'{value:,.2f}'
    return str(value).replace('|','\\|').replace('\n',' ')


def table(columns, rows):
    return '\n'.join(['| '+' | '.join(str(c).replace('_',' ') for c in columns)+' |',
                      '| '+' | '.join('---' for _ in columns)+' |',
                      *['| '+' | '.join(fmt(v) for v in row)+' |' for row in rows]])


def build(base: Path):
    sql = (base/'warehouse/full_linkage_metrics.sql').read_text()
    pieces = re.split(r'^-- report: (.+)$',sql,flags=re.M)
    data = {}
    with duckdb.connect(str(base/'warehouse/zintrl.duckdb'),read_only=True) as con:
        for name,query in zip(pieces[1::2],pieces[2::2]):
            result=con.execute(query)
            columns=[d[0] for d in result.description]
            data[name]=(columns,result.fetchall())
        baseline = base.parent/'data-mine-backups/zintrl-pre-final-2026-12-18.duckdb'
        with duckdb.connect(str(baseline),read_only=True) as old:
            prev = old.execute('''SELECT count(DISTINCT registry_id),
              count(DISTINCT registry_id) FILTER(WHERE NOT conflicting_pans_for_registry AND NOT pan_shared_across_registries),
              count(DISTINCT registry_id) FILTER(WHERE income_tax_pan_agrees) FROM warehouse.v_mca_gstin_pan_links''').fetchone()
        actual_counts = con.execute("SELECT count(*) FROM warehouse.v_mca_source_disagreements").fetchone()[0]
    history = reconcile(base)
    load_one=json.loads((base/'warehouse/lookup_cache/final_load_first.json').read_text())
    load_two=json.loads((base/'warehouse/lookup_cache/final_load_repeat.json').read_text())
    assert load_one['all_table_counts']==load_two['all_table_counts'], 'Repeated load changed table cardinalities'
    assert load_two['scd_inserts_this_run']==0
    tests=(base/'warehouse/lookup_cache/final_tests.txt').read_text().strip().splitlines()[-1]
    assert re.match(r'\d+ passed',tests),tests

    def observed(name):
        columns,rows=data[name]
        return f'**Observed** from `{name}` in `warehouse/full_linkage_metrics.sql`.\n\n'+table(columns,rows)

    funnel=data['Resolution funnel'][1]
    cin,llp,other=funnel
    totals=[sum(r[i] for r in funnel) for i in range(1,7)]
    crosswalk=data['Four-identifier crosswalk'][1]
    current=tuple(sum(row[i] for row in crosswalk) for i in range(1,4))
    new_llp=next(row[1] for row in data['LLP matched official provenance'][1] if row[0]=='finishing_checkpoint')
    candidate={row[0]:row[1] for row in data['CIN candidates'][1]}
    landing=data['GLEIF landing and checksum evidence'][1][0]
    overlap=data['Official versus bulk agreement'][1][0]
    levels=data['Level 2 coverage'][1]
    parents=sum(row[4] for row in levels); exceptions=sum(row[5] for row in levels)
    candidates_previous=data['Prior CIN candidate reconciliation'][1][0]
    total_tables=len(load_two['all_table_counts'])
    blocks=['# Final warehouse completion report — 2026-12-18','',
        '## Summary','',
        f'- **Observed** — {fmt(totals[0])} MCA-authority GLEIF LEIs are unique and pass their check digits. The raw landing has {fmt(landing[3])} rows, with {fmt(landing[6])} shared-midnight duplicates and zero audit errors. See the Resolution funnel and GLEIF completeness queries.',
        f'- **Observed** — exact registry-ID joins resolve {fmt(cin[5])}/{fmt(cin[4])} CINs ({fmt(cin[7])}%) and {fmt(llp[5])}/{fmt(llp[4])} LLPINs ({fmt(llp[7])}%). This finishing run recovered {fmt(new_llp)} additional LLPs through live official exact requests.',
        f'- **Observed** — {fmt(overlap[1])} loaded direct-official CINs overlap the pinned bulk registry; all comparable normalized names and statuses agree. Street and pincode comparison is unavailable from the copy. See the source comparison query.',
        f'- **Observed** — the exact MCA/LEI plus GLEIF-reported GSTIN/PAN crosswalk reaches {fmt(current[0])} distinct registry IDs. {fmt(current[1])} have no observed PAN conflict and {fmt(current[2])} have an agreeing separately reported Income Tax PAN.',
        f'- **Inferred** — the separate review inventory identifies {fmt(candidate["probable_cin_change"])} probable CIN changes and {fmt(candidate["name_match_only"])} name-only cases. **Observed** — Level 2 retrieval added {fmt(parents)} consolidation records and {fmt(exceptions)} reporting exceptions. Full relationship, official coverage and GST verification remain limited by access and request volume.', '',
        '---','', '## Resolution funnel','',
        '**Observed** from `Resolution funnel` in `warehouse/full_linkage_metrics.sql`. LEI-record counts partition the MCA-authority population exactly. Distinct IDs count unique typed registration references; `OTHER` here represents untyped LEI records.','',
        table(data['Resolution funnel'][0],funnel+[('TOTAL',*totals,None)]),'',
        observed('Signed gap reasons'),'','**Observed** — the reported difference of 134 equals 77 LEIs with untyped IDs plus 60 repeated registry-ID references, offset by three additional CIN references on the same LEI. The signed reason table retains every contributing record; the `F` plus five-digit foreign-company reason is an inferred classification of the observed identifier pattern. The MCA-authority cohort contains no missing primary registration ID among its other rows.','',
        f'**Observed** from `.venv/bin/python warehouse/finishing/historical_reconciliation.py` and the preserved pre-expansion/pre-full DuckDB files — the earlier primary-CIN count moved from {fmt(history["early_ids"])} to {fmt(history["later_ids"])}. There were {fmt(history["later_minus_early_ids"])} new distinct CINs and {fmt(history["early_minus_later_ids"])} removed CIN. The net increase was {fmt(history["later_ids"]-history["early_ids"])}. Earlier exact primary-CIN matches moved from {fmt(history["early_matches"])} to {fmt(history["later_matches"])} after {fmt(history["later_minus_early_matches"])} additions and {fmt(history["early_minus_later_matches"])} removal. The previously quoted 15,714 overcounted the net increase. The later snapshot has {fmt(history["later_matched_lei_count"])} distinct primary-linked LEIs.', '',
        table(['LEI','earlier source CIN','later source CIN'],history['changed_primary_references']),'',
        '**Observed** — this is a change in GLEIF’s reported primary reference. **Inferred** — whether the old and new CIN reflect corporate continuity requires MCA evidence.','',
        '---','', '## Link inventory','',
        observed('Link inventory'),'','**Observed** — direct and bulk exact pairs are persisted in individual tables. Candidate pairs, source tax claims and authorized vendor evidence have separate inventories. Link counts above use the stated grain, and quality flags prioritize review.','',
        '---','', '## Data quality','',
        '### MCA sources','',observed('Source metadata'),'','',observed('Source file inventory'),'','**Observed** — the pinned Companies.Directory export is a CC BY 4.0 compilation of MCA OGD under GODL India, published for the snapshot recorded above. It contains Strike Off rows; the brief’s assumed omission is contradicted by the source inventory. It has no LLPIN records, usable postal codes or full street address field. The pinned revision and URL are retained in `warehouse.source_metadata` and [MCA provenance](../mca_provenance.md).','',
        observed('Official versus bulk agreement'),'','**Observed** — normalized name/status agreement is 100% on the comparable rows above. Street and postal agreement rates are undefined with zero comparables. The literal name comparator is included. `SELECT * FROM warehouse.v_mca_source_disagreements ORDER BY cin` returns '+fmt(actual_counts)+' disagreements on the comparable fields. The comparison table retains the original values.','',
        '### Exact-link agreement','',
        '**Observed** — status agreement is textual because entity and company lifecycle vocabularies differ. Each comparator uses its available-value denominator. The full source-specific matrix is reproduced by `Exact agreement counts and rates`.','']
    for name in ['Exact agreement counts and rates','Overall exact agreement by registry type']:
        columns,rows=data[name]
        keys=2 if name.startswith('Exact ') else 1
        output=[]
        labels=['literal name','normalized name','status','pincode','state']
        for row in rows:
            for idx,label in enumerate(labels):
                pos=keys+1+idx*3
                output.append((*row[:keys],label,*row[pos:pos+3]))
        blocks += [f'**Observed** — {name}.','',table([*columns[:keys],'comparator','agrees','comparable','agreement %'],output),'']
    blocks += [observed('Exact quality distribution'),'','**Inferred** quality classification — high requires all available target comparators (normalized name, status, state and pincode) to agree, with all present and no PAN conflict. Low flags a disagreement or observed PAN conflict. Medium covers missing comparator evidence with no observed disagreement. Bulk postal fields are unavailable, limiting high scores.','',observed('Largest disagreement patterns'),'','### Manual-review sample','',observed('Low quality manual review sample'),'','**Observed** — the deterministic sample includes CINs and LLPINs. Boolean columns show comparison outcome; an em dash is unavailable evidence.','',
        '### GLEIF completeness and Level 2','',observed('GLEIF landing and checksum evidence'),'',observed('LEI check digits'),'',observed('Partition gap check'),'',observed('GLEIF typed details'),'',observed('Level 2 coverage'),'','**Observed** — the gap query rechecked every uncovered date interval on the same publication. All returned zero. The parent rows and exception reasons are sourced from the advertised direct/ultimate API endpoints; unresolved advertised endpoints remain distinct in the coverage view. Details include typed registration dates, legal street and region, raw postal code, status, and validation authorities with source artifacts.','',
        '### Regional and bank metrics','',observed('Linked entity breakdown (top categories)'),'',observed('Bank pincode provenance'),'','**Inferred** — selection bias limits interpretation to the LEI cohort, which skews large and finance-active. District-derived bank postal codes are approximate and the bank analysis views separate them from recorded postal codes.','',
        '---','', '## CIN-history findings','',observed('CIN history and collision risk'),'','**Inferred** — PAN can be shared or unavailable; incorporation-year plus registration serial collides across registrars. A persistent entity surrogate anchored to the initially observed registry identity is retained through an evidence-approved CIN change. The SCD hash includes CIN and all tracked business attributes. No actual change was promoted automatically. Tests cover a tracked attribute change, exactly one current version, unchanged reload and an approved CIN change preserving the entity key. See [CIN history](../cin_history.md).','',
        observed('Prior CIN candidate reconciliation'),'',observed('CIN candidates'),'','**Inferred** — the earlier review pairs are preserved. The expanded review uses full-copy normalized name matches, optionally with same year and serial, and includes every unresolved CIN. Probable and name-only outcomes remain review candidates. No candidate is automatically an exact link.','',
        '---','', '## GSTIN/PAN findings','',observed('GSTIN integrity'),'',observed('PAN type integrity'),'',observed('Four-identifier crosswalk'),'','**Observed** from the pre-final backup and current `Four-identifier crosswalk` query.','',table(['metric','before finishing','final','change'],[(label,old,new,new-old) for label,old,new in zip(['Four distinct identifiers','No observed PAN conflict','Explicit Income Tax PAN agrees'],prev,current)]),'',
        '**Observed** — the prior totals are reproduced exactly against `../data-mine-backups/zintrl-pre-final-2026-12-18.duckdb`. The new LLP exact recoveries increased the qualified tax crosswalk. A newly matched LLP with a type-inconsistent embedded PAN does not qualify.','',observed('New official LLP tax-chain exclusion'),'',observed('PAN conflicts by entity'),'','**Observed** — `warehouse.pan_conflict_detail` contains the complete identifier, authority, source field and artifact for each conflicting entity. The observed patterns are multiple PANs for the same registry ID and PANs shared across registry IDs. **Inferred** — typo, incorrect entity, issuer data error and other causes cannot be distinguished without authoritative evidence. Conflict cases are excluded from high-confidence tax and exact-link quality.','',observed('Multiple GSTINs per PAN'),'',observed('GSTIN master provenance'),'',observed('Authorized vendor lookup inventory'),'','**Observed** — all source-reported GSTINs carry `reported_not_verified`, and explicit fixture rows have separate source attribution. All GST authority claims, including malformed values and checksum failures, remain in `gstin_integrity`. The persistent entity key can link to multiple PAN/GSTIN evidence rows. No live GSTN/GSP response was loaded.','',
        '---','', '## LLP findings','',observed('LLP matched official provenance'),'',observed('LLP official exact lookup evidence'),'','**Observed** — the earlier 400 exact LLPIN matches comprised 362 targeted successes and 38 records from the original direct MCA pages. The finishing checkpoint adds 55 matches. The LLPIN resolution rate is shown separately in the funnel. The public API returned 50 successes followed by five additional successes. A subsequent request timed out and the next robots check failed closed. [Recorded access outcomes](2026-12-18_finishing_access.json). Source data and cache audit are documented in [LLP coverage](../llp_coverage.md) and [blocked items](../blocked_items.md).','',
        '---','', '## Blocked items','',
        '- **Observed — BLOCKED** live GSTIN taxpayer status and root-cause attribution for conflicting PANs. Requires authorized GSTN/GSP evidence.',
        '- **Observed — BLOCKED** remaining official company and LLP master coverage. The public sample API is limited, a request and robots check timed out, and bulk official files require authorized account access.',
        '- **Observed — BLOCKED** complete bulk Level 2 retrieval. The Golden Copy host robots check returned HTTP 403; the direct collection paths returned HTTP 404. **Inferred — DEFERRED** the permissible one-at-a-time API route is a multi-day task at the selected request interval.',
        '- **Observed — BLOCKED** authoritative CIN continuity/effective-date adjudication and direct/bulk street or pincode comparisons due to missing source evidence.','',
        'See [blocked items](../blocked_items.md) for required permissions/data, estimated effort and ready commands.','',
        '---','', '## What we cannot claim','',
        '- **Inferred** claims about live taxpayer status, PAN ownership, or the root cause of conflicting identifiers require independent authorized lookup.',
        '- **Inferred** corporate identity continuity for each alias candidate requires official change evidence. Exact identifier joins describe observed reference agreement.',
        '- **Inferred** wider Indian company or LLP population statistics require a representative registry population. LEI-based coverage is a selected cohort.',
        '- **Inferred** exact bank-branch postal location requires a recorded postal code. District-derived values are approximate.',
        '- **Observed** Level 2 coverage is incomplete; reporting exceptions and unfetched endpoints cannot establish that an entity has no parent.','',
        '---','', '## Reproduction steps','',
        '**Observed** — the pre-schema backup is `../data-mine-backups/zintrl-pre-final-2026-12-18.duckdb`. Immutable source artifacts remain in `data/raw`; new exact response checkpoints remain in `warehouse/lookup_cache`. No new paid or credentialed network calls were used.','',
        '```bash', '.venv/bin/python -m warehouse.load_warehouse', '.venv/bin/python -m warehouse.load_warehouse', '.venv/bin/python -m src.ingest.gleif_full_mca --run-date 2026-12-18 --verify-only', '.venv/bin/python -m warehouse.finishing.historical_reconciliation', '.venv/bin/pytest -q', '.venv/bin/python -m warehouse.finishing.catalog_docs', '.venv/bin/python -m warehouse.finishing.report', '```','',
        f'**Observed** — the recorded first and repeated load outputs (`warehouse/lookup_cache/final_load_first.json` and `final_load_repeat.json`) have identical cardinalities for all {fmt(total_tables)} warehouse and staging tables. Repeated load created {fmt(load_two["scd_inserts_this_run"])} new company versions. Test output (`warehouse/lookup_cache/final_tests.txt`): `{tests}`.','',
        '**Observed** — run the report queries in [full_linkage_metrics.sql](../../warehouse/full_linkage_metrics.sql) and [sample_queries.sql](../../warehouse/sample_queries.sql). The catalog-generated [data dictionary](../data_dictionary.md) and [Mermaid ER diagram](../er_diagram.md) describe every current table and logical join.','',
        '---','', '## Appendix — report SQL','',
        'All marked queries below generated the observed report tables. The source comparison uses `warehouse/finishing/provenance.py`, the historical comparison uses `warehouse/finishing/historical_reconciliation.py`, and the pre-final baseline is recovered with the read-only query following the metrics.','', '```sql',sql.strip(),'```','',
        '```sql',"ATTACH '../data-mine-backups/zintrl-pre-final-2026-12-18.duckdb' AS prior (READ_ONLY);",'SELECT count(DISTINCT registry_id),', '       count(DISTINCT registry_id) FILTER (WHERE NOT conflicting_pans_for_registry AND NOT pan_shared_across_registries),','       count(DISTINCT registry_id) FILTER (WHERE income_tax_pan_agrees)','FROM prior.warehouse.v_mca_gstin_pan_links;', 'SELECT * FROM warehouse.v_mca_source_disagreements ORDER BY cin;', 'SELECT * FROM warehouse.pan_conflict_detail ORDER BY registry_id, authority_id, source_field;', '```','',
        '## Completion checklist','',
        '| Phase / requested item | Status | Evidence |','|---|---|---|',
        '| 1.1 Gap reason codes | DONE | Signed `registry_gap_reason` reconciles LEI and distinct registry ID grains. |',
        '| 1.2 LLP ambiguity | DONE | Lookup evidence shows targeted successes already included. |',
        '| 1.3 Prior off-by-one reconciliation | DONE | Historical snapshot set difference and replaced reference. |',
        '| 1.4 Canonical funnel | DONE | `v_resolution_funnel`. |',
        '| 2.1 Bulk provenance | DONE | `source_metadata`, observed struck-off coverage and absent LLPs. |',
        '| 2.2 Direct precedence and source columns | DONE | Source labels throughout MCA dimensions, fact and links. |',
        '| 2.3 Full direct/bulk overlap | DONE | `mca_source_comparison`; unavailable street/pin comparator is documented. |',
        '| 2.3 Street and postal agreement | BLOCKED | Bulk file lacks these values. See [blocked items](../blocked_items.md). |',
        '| 3 All exact checks, rates, quality and sample | DONE | Agreement views, patterns, samples. |',
        '| 4.1 Persistent identity and collision risk | DONE | `entity_key`, documented collision query. |',
        '| 4.2 CIN history and versioning | DONE | `cin_history`, approval transaction and tests. |',
        '| 4.3 Full tracked-column hash | DONE | `company_history.py`. |',
        '| 4.4 All unresolved candidates classified | DONE | `cin_candidate_review`, separate candidate inventory. |',
        '| 4.4 Actual CIN change adjudication | BLOCKED | Authoritative continuity evidence required. [Blocked items](../blocked_items.md). |',
        '| 4.5 SCD2 and change regression tests | DONE | `tests/test_finishing.py`. |',
        '| 5.1 PAN conflict evidence | DONE | `pan_conflict_detail`; patterns, sources and high-confidence exclusions. |',
        '| 5.1 Attribution of definitive conflict causes | BLOCKED | Issuer/registry evidence missing. [Blocked items](../blocked_items.md). |',
        '| 5.2 All GSTIN integrity checks and entity bridge | DONE | `gstin_integrity`, `bridge_entity_pan_gstin`. |',
        '| 5.3 PAN 4th-character checks | DONE | `pan_type_integrity`. |',
        '| 5.4 Four-identifier count reconciliation | DONE | Before/after query and explanation. |',
        '| 5.5 GSTIN status labels | DONE | Source references, dimension, staging, facts and tax bridge. |',
        '| 6.1 LLPIN counts and coverage | DONE | Funnel and route-level evidence. |',
        '| 6.2 Compliant targeted exact lookup | DONE | Checkpointed public official extract and observed stop. |',
        '| 6.2 Remaining official resolution | BLOCKED | Public/API restrictions and authorized bulk access. [Blocked items](../blocked_items.md). |',
        '| 6.3 LLP dimension and shared tax bridge | DONE | `dim_llp`, stable LLP entity key. |',
        '| 6.4 Separate LLP coverage | DONE | Funnel and LLP findings. |',
        '| 7.1 Unique LEIs, checksums and partition completeness | DONE | Landing and gap audits plus MOD 97 query. |',
        '| 7.2 Typed enrichment and validation references | DONE | `lei_details`, registry reference bridge. |',
        '| 7.3 Level 2 sample, schema and checkpointing | DONE | `lei_relationship`, coverage view. |',
        '| 7.3 Bulk Level 2 access | BLOCKED | Golden Copy robots policy fails closed. [Blocked items](../blocked_items.md). |',
        '| 7.3 Remaining permitted per-LEI requests | DEFERRED | Multiple days of API retrieval; resumable commands provided. |',
        '| 7.4 Resumability and idempotence | DONE | Identical table cardinalities and zero new versions. |',
        '| 8 Blockers and exact unblocking route | DONE | [Blocked items](../blocked_items.md). |',
        '| 9.1 Analytical views and selection bias | DONE | Funnel, quality, linked dimension breakdown. |',
        '| 9.2 Pincode caveat | DONE | Bank postal code provenance and separate approximate metrics. |',
        '| 9.3 README, data dictionary and Mermaid | DONE | Repository documentation. |',
        '| 9.4 Report query reproduction | DONE | SQL above and sample queries. |',
        '| 9.5 Full test suite | DONE | Recorded passing pytest output and idempotence checks. |',
        '| Hard rules: access, credentials, raw immutability, backup, provenance and evidence | DONE | Source checks; backup path and checkpointed local outputs; no tooling installs. |',
    ]
    (base/'docs/runs/2026-12-18_final.md').write_text('\n'.join(blocks)+'\n')


if __name__=='__main__':
    build(Path.cwd())
