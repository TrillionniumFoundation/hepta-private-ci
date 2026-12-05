# Pre-execution review

Root and the independent research agent read THEOREM.md and PLAN.md before this audit. Both checked the sign of the nonpositive inequality multiplier, the increment-box residual correction, and the relaxed auxiliary-simplex correction. Both require the original final margin, not the internal double margin, and refusal if a purported lower bound exceeds the independently feasible candidate.

The original first-target matrix contains 32,094 rows. The selected target is a different matrix: remove the old four improvement rows, insert the selected two improvement rows, and retain the 31,795 preservation plus 295 auxiliary rows. It has 32,092 rows. The code checks this ordering explicitly, including each stored coefficient and internal RHS before constructing the original-margin RHS.

Only the selected retained solver record supplies multipliers. Its exact file identity was confirmed by read-only file_info before execution. No multiplier values, derived bound, or new blind quality were inspected to choose the rule. The bound may be weak or negative. No new optimizer or model call is authorized by this plan.
