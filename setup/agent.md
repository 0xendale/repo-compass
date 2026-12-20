# Next task · prerequisite identity

Implement case-insensitive duplicate detection inside one check's prerequisite list.
Only edit note_key.py beside test_notes.py. The public checked_prerequisites
in bundle.py compares keys. Preserve original strings, order, internal spaces
and independent checks. Trim edges then use Unicode case folding. Reject
[" Build ", "build"] as duplicates. ["A B", "AB"] is valid.
Keep the typed signature. Return one expression composed of note and
zero-argument strip, casefold or lower calls only. No imports, effects or
other definitions. Do not change tests, CI, scope, receipt or policy.
Run the listed unittest command in the pilot root only if authorized.
Report the exact patch, check results, ambiguity and remaining risks.
Ask the owner about locale-specific or normalization changes. Do not publish.
