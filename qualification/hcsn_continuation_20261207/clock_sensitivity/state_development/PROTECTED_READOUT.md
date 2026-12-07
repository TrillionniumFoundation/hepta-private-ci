# Protect storage and reading separately

The measured hybrid failure rules out treating feature concatenation as memory
protection. A learned readout can amplify a drifting fast feature even while
the slow value itself is unchanged.

Let an observed, authorized write event be w_t in {0,1}. The storage contract is

    m[t+1] = U(m[t], x[t])  if w_t = 1
             m[t]          otherwise.

A read-only query does not supply a write event. The no-write branch is an exact
identity, not a trained approximate identity or a decay constant. In particular,
fast-state activity must not silently manufacture a write event. Learning the
event detector is a separate problem; the current experiment receives explicit
event markers and does not solve detection from arbitrary observations.

Use separate read paths:

    memory_read = slow_head(m, query)
    prediction_read = prediction_head(fast, m, observation).

The memory path does not accept the fast state. Consequently its derivative
with respect to fast state is zero, and with the same stored value and query its
output is unchanged regardless of how fast state evolves. This is an ordinary
interface-level noninterference property, not a biological computation claim.
The simple Hold control already implements the essential mechanism for this
task; placing it beside HCSN does not credit HCSN with its performance.

If a fast residual is explicitly permitted, use a fixed declared bound:

    y = memory_read + epsilon * tanh(fast_residual / epsilon).

For epsilon > 0 the saved component stays protected, but the total output is
not invariant: |y-memory_read| <= epsilon. For a population whose slow-head
MSE is M, Cauchy–Schwarz gives MSE(y) <= (sqrt(M)+epsilon)^2. This is a bound,
not a claim that the residual helps. The strict memory route uses epsilon=0
with a separate branch, avoiding division by zero. A measured validation M
does not turn this into a uniform population guarantee. Choose any permitted
residual budget before confirmation; do not enlarge it until a failure passes.

The next meaningful prediction task must contain genuine target evolution
during no-write intervals, together with a memory query that still requests
the earlier stored observation. Fix the continuous data process, independent
train/development/confirmation populations, and physical time semantics first.
Give ordinary Hold plus elapsed time, a standard learned state-space model or
GRU, and HCSN the same observable events, search and compute opportunities.
The memory path must retain the Hold result under delay, query history,
interference and overwrite; prediction gain must be assessed separately.
An average score cannot compensate for corruption of protected memory.

Only after those interfaces and baselines work should the target-free recurrent
eligibility direction be used for an update experiment. Recompute feedback
bounds after R changes, retain frozen/shuffled-credit controls, and require
task improvement with all original clock, retention and cost constraints.
One gradient, a changed parameter file, or a better task-specific decoder is
not recursive self-improvement.
