"""Project typed GLEIF details and advertised Level 2 links from immutable landing pages."""
import json
from pathlib import Path
import pandas as pd


def load_details(con, base: Path):
    root = base / 'data/raw'
    directories = [*sorted((root/'gleif_lei').glob('*/')), *sorted((root/'gleif_lei_mca').glob('*/'))]
    latest = {}
    for directory in directories:
        for page in sorted(directory.glob('gleif_in_page_*.json')):
            if page.name.endswith('.meta.json'):
                continue
            meta_path = page.with_name(page.name+'.meta.json')
            metadata = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            fetched_at = metadata.get('fetched_at', '')
            artifact = str(page.relative_to(root))
            for record in json.loads(page.read_text())['data']:
                attrs = record['attributes']
                entity, registration = attrs['entity'], attrs['registration']
                priority = (registration.get('lastUpdateDate') or '', fetched_at)
                lei = record['id']
                if lei in latest and priority < latest[lei][0]:
                    continue
                address = entity.get('legalAddress') or {}
                relationships = record.get('relationships') or {}
                latest[lei] = (priority, {
                    'lei': lei, 'initial_registration_date': registration.get('initialRegistrationDate'),
                    'last_update_date': registration.get('lastUpdateDate'), 'next_renewal_date': registration.get('nextRenewalDate'),
                    'creation_date': entity.get('creationDate'), 'registration_status': registration.get('status'),
                    'entity_status_raw': entity.get('status'), 'legal_street': '\n'.join(address.get('addressLines') or []),
                    'legal_region': address.get('region'), 'postal_code_raw': address.get('postalCode'),
                    'jurisdiction': entity.get('jurisdiction'), 'legal_form': (entity.get('legalForm') or {}).get('id'),
                    'other_validation_authorities': json.dumps(registration.get('otherValidationAuthorities') or [], ensure_ascii=False),
                    'direct_parent_links': json.dumps((relationships.get('direct-parent') or {}).get('links') or {}),
                    'ultimate_parent_links': json.dumps((relationships.get('ultimate-parent') or {}).get('links') or {}),
                    'source': 'gleif_lei_official', 'source_artifact': artifact, 'ingested_at': fetched_at,
                })
    frame = pd.DataFrame([row for _, row in latest.values()]); con.register('lei_details_frame', frame)
    con.execute('''CREATE OR REPLACE TABLE warehouse.lei_details AS SELECT lei,
        try_cast(initial_registration_date AS TIMESTAMPTZ) AS initial_registration_date,
        try_cast(last_update_date AS TIMESTAMPTZ) AS last_update_date,
        try_cast(next_renewal_date AS TIMESTAMPTZ) AS next_renewal_date,
        try_cast(creation_date AS TIMESTAMPTZ) AS creation_date,
        registration_status, entity_status_raw, legal_street, legal_region, postal_code_raw, jurisdiction, legal_form,
        other_validation_authorities::JSON AS other_validation_authorities,
        direct_parent_links::JSON AS direct_parent_links, ultimate_parent_links::JSON AS ultimate_parent_links,
        source, source_artifact, try_cast(ingested_at AS TIMESTAMPTZ) AS ingested_at
        FROM lei_details_frame''')
    con.unregister('lei_details_frame')
