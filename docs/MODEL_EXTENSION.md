# Extending the workflow

The implemented numerical route is a static protective put on a long-equity holding. Adding a template is not sufficient to implement a new route.

An additional route should supply an action-specific payload, required-field and conflict rules, a product adapter with explicit data timestamps and units, a quantitative engine, feasibility guards, and structured output validation. For example, an FX hedge needs currency amounts and payment dates rather than an equity share-count field.

For a controlled comparison, hold the catalogue, input specification, and quantitative engine fixed while changing the language protocol. Record exact prompts, model snapshots when available, parameters, responses, and retries before scoring. Keep candidate generation and assessment provenance separate. Do not insert inferred values into user-supplied fields without marking the inference or requesting confirmation.

Quote completeness is not a fill guarantee. A production execution layer would additionally need current entitlements, synchronized quotes, depth-aware pricing, approved permissions, and independently enforced pre-trade controls. None is implemented by this offline artifact.
