# Direct native HIA joint readout

Replace the failed independent fit with the actual 65-coordinate joint normal
equations on identical pooled data, both individual teachers and four block
removals. No target input is used for design or adaptation. These are exposed
panels. The initial profile is 65 binary features including intercept, two
one-hot action responses, nonnegative counts, at most 8,000 rows, and ridge 4.
Perform signed fixed point elimination on the symmetric upper triangle, using
Q16 for intermediate entries and Q24 for the final back substitution. Check
every pivot and bound, withhold all publication on failure. Document caller
duties, error bounds and conditions for stable decisions. Never call a host
solver for the actual emitted matrix.

Independent references are a float64 solve against the original integrals,
residuals in integer arithmetic, guarded malformed cases, and previously frozen
Rust outputs. Primary practical target is zero changed agent-visible decisions
relative to the 65-coordinate baseline in all seven variants and both panels.
Report any changes. Compare the actual maximum parameter gap, objective gap
bound, and number of decisions with an independent margin guarantee. Also
measure native latency vs vectorized solve and counting. This tests direct
model fitting, not learning representations or supporting arbitrary hidden layers.
