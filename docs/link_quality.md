# Exact-link agreement

Each row in `warehouse.v_exact_link_agreement` is an exact (LEI, registry type, registry ID) source reference joined to the current MCA record. A registry ID may have multiple LEIs. Name agreement is measured both literally and after uppercasing and stripping punctuation/space. Status is a textual comparison of entity status and MCA company status; the two systems' lifecycle definitions differ. State uses the GLEIF legal-address ISO region and MCA canonical state. Pincode compares recorded six-digit postal codes. Unknown comparisons are `NULL` and excluded from each denominator.

Quality is a review priority, separate from identity method and verification status. Low means any available comparator disagrees or there is an observed PAN conflict. High means normalized name, status, state and pincode all agree. Medium means no observed disagreement but at least one comparator is missing. Tax conflicts further disqualify high confidence in the tax bridge. Bulk copies lack street and pincode, so their quality is generally medium or low. Exact source identifier joins remain exact even when quality is low.

Queries: `SELECT * FROM warehouse.v_exact_agreement_rates`, `SELECT * FROM warehouse.v_disagreement_patterns LIMIT 20`, and `SELECT * FROM warehouse.v_exact_link_agreement WHERE link_quality='low' ORDER BY identifier_type, identifier_value, lei LIMIT 30`.
