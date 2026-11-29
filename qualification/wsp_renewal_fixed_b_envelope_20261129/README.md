# Exact fixed-B Bellman envelope

This pure mathematical core separates a frozen terminal-ranking obstruction from remaining policy optimization room. It does not evaluate an actual checkpoint, generate a graph, choose a new head or change the five-arm fresh confirmation.

## What is bounded

For each state, the actual original decoder supplies terminal scores for STOP, SUBMIT0 and SUBMIT1. The core takes their legal lowest-index maximizer t_B. It allows every legal continuation and only t_B as a terminal choice. Reverse exact-rational Bellman recursion yields U_B. Every Q-only head with those fixed terminal score bits lies inside this relaxed action family, so its stored-DAG value cannot exceed U_B.

A second recursion permits all legal actions and gives U_all. The code independently evaluates supplied parent and candidate action arrays. It verifies parent <= U_B, candidate <= U_B and U_B <= U_all at every state. It deliberately does not require candidate >= parent: a failed candidate remains a signed negative observation.

The returned gaps are U_all - U_B and U_B - candidate. The first is caused by the fixed terminal ranking. The second still mixes shared-feature expressivity, the weight ball and optimization error. This module cannot separate those remaining terms or claim that U_B is attainable by one shared Q147 head.

## Exact scope and accounting

All graph numbers retain their original binary64 values interpreted as dyadic rationals. Nonnegative weighted finite-DAG algebra is sufficient; outgoing sums are not silently normalized. Each of four policies receives a separately computed occupancy and reward-minus-incremental-fee identity. The original frozen graph validator is reused by exact SHA.

The caller must bind terminal score bytes to the real decoder and original B49, and bind supplied actions to authenticated heads and their radius evidence. The graph's own-law posterior is evaluation payoff information and is not a substitute for the learned terminal scores. No sigmoid, head forward or derivative is called here.

Each successful invocation performs two fixed-policy reverse DPs, two Bellman reverse DPs and four occupancy passes. Node/edge work is counted. A caller-provided mutable work dictionary retains attempted work when validation or arithmetic fails. Returned upper-policy action arrays are private evidence, not a weight edit or a public data upload.

## Six public controls

The controls exhibit a Q_ORACLE score-mixing counterexample; a statewise optimum incompatible with equal hidden rows under shared scores; exact nonunit mass; fee timing and a genuinely worse supplied policy; terminal tie priority; and rejection of a legal action outside the fixed terminal-ranking family.

These are small constructed graphs and algebra checks. They are not the five real parents, training examples, new-world observations, model forwards or measured gains.

## Use

Add the frozen exact-certificate directory to Python's module path, then call:

    report, arrays = envelope(graph, terminal_scores_045, parent_actions, candidate_actions, work)

A future separate GEN-only driver may authenticate existing score/action artifacts or explicitly count any required new original-parent score calls. This core contains no such driver. Its source protocol is sealed before those actual measurements.
