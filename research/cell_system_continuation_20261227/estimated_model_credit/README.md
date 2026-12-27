# Estimated-model NDU credit bounds

This slice derives how fixed learned transition, reward, terminal and initial-state errors affect nonlinear recursive-utility policy gradients. It follows the known-model T4/T5 experiments without changing their protocols or relabeling their data.

Read `THEORY.zh-CN.md` for the assumptions, value and gradient recursions, actual-step directional lower bound and a bounded-visit statistical interface. `verify_exact.py` is an exact arithmetic check, not model training. It compares an explicit sensitivity recursion with a separate dual-number path and retains four omitted-term negative controls.

The scope is a fixed PRED model while editing the two-state policy head. Jointly changing representation, model dynamics or the utility aggregator requires their derivatives and error contracts. None of the results supplies production feedback provenance or independent adoption authority.
