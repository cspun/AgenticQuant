# Practitioner-written financial-intent corpus

## Origin and composition

Eight employees of one financial firm contributed 108 financial-intent narratives under instructions not to use generative AI. The corpus includes holdings statements, portfolio objectives, hedging requests, directional and volatility views, research questions, and specialist requests. It is practitioner-authored language, not a verified log of client accounts or executed trades. Market beliefs and event predictions in the text are preserved as the contributor's statements, not asserted as facts.

Each narrative has three previously generated financial-action candidates drawn from a 57-template vocabulary. There are 324 candidate mappings; 54 templates occur as first-ranked choices. The vocabulary was not demonstrably held out from these narratives, so the corpus supports an illustration of template fit rather than an out-of-sample accuracy claim.

## Files and schema

`data/intents/narratives.jsonl` contains one record per narrative:

- `case_id`: neutral release identifier, such as `intent_001`.
- `narrative`: financial wording supplied by the contributor, with leading enumeration removed where present.
- `exposure_summary`: the pre-existing structured exposure description, not additional contributor testimony.
- `candidates`: three entries containing `rank`, `label` (A/B/C), `template_id`, and the original action description.

`narratives.csv` contains the same information in a flat, UTF-8 representation. `templates.json` defines each template's identifier, name, meaning, and product ideas. Product ideas are generic implementation families, not retrieved or executable instruments.

`semantic_annotations.jsonl` joins by `case_id` and contains A/B/C rubric scores, a rationale, and a caveat. `metadata.json` records the collection and assessment scope. There is no original-source-row field, contributor key, or identity crosswalk.

## De-identification

Contributor names, name-bearing original IDs, source-row references, contributor groups, and workbook metadata are excluded. Records are shuffled and assigned new neutral identifiers, which are propagated to all annotations and handoff examples. The original A/B/C ranking is retained because it is necessary to reproduce rank-sensitive alignment summaries.

The financial wording, instruments, public-company names, quantities, currencies, and time references are retained to preserve the task. Public issuers and instrument symbols are not participant identifiers. Free text can still carry contextual information; this release removes direct identifiers and grouping rather than claiming irreversible anonymity against every possible external linkage.

## Annotation protocol

A single conversational language-model evaluator scored the fixed candidates using the released rubric: 2 for a directly aligned action, 1 for a partly aligned or assumption-dependent action, and 0 for a conflicting or different action. It saw the original ranking and project context. No independent employee-acceptance labels or calibrated human ground truth were available. The evaluator was not blinded, and an immutable model snapshot and sampling settings were not captured.

The stored scores yield 90/108 first-candidate direct alignments and 96/108 cases with at least one directly aligned candidate. These are descriptive AI-assessed semantic rates. Neither structural membership in the template vocabulary nor simulated hedge performance establishes a contributor's acceptance of an action.

## Intended use

The corpus supports financial-intent representation, analysis of missing information, and inspection of differences between action relevance and implementability. It is unsuitable for estimating production investment performance, validating a licensed advisory service, or treating the narratives as verified personal financial records. An additional human review should be recorded as a separate annotation source, not substituted retrospectively for the existing AI assessment.
