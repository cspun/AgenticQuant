# Company-corpus semantic audit v1

Purpose: exploratory AI-only content audit, not a company response, financial suitability assessment, or ground-truth accuracy test.

For each supplied narrative, evaluate each of the three EXISTING action descriptions. Do not generate replacement actions for scoring. Use the narrative only as a statement of the author's beliefs, not as verified market facts.

Score each candidate: 2 = directly captures a central explicitly expressed goal without a material change in exposure/direction; 1 = related but incomplete, or requires an unstated goal, ownership, risk preference or strategy choice; 0 = unrelated, conflicting or a different decision. Additional safeguards can be sensible but are not evidence of an author's preference. A holding statement without a request should not be treated as a confirmed trading objective. A bearish view is not the same as hedging a long holding; protection of an existing short position is not the same as initiating a new bearish trade. Volatility and direction are different. Record a concise case-specific explanation and any critical caveat.

Do not infer a numerical budget, position, risk limit or horizon. Do not treat a high semantic score as permission to trade. Distinguish author-intent agreement (unavailable) from AI semantic relevance (this audit). Do not count lower-ranked alternatives as correct merely because they concern finance. Return case_id, ratings A/B/C, rationale, caveat.
