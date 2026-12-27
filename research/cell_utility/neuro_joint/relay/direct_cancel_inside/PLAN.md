# Is there a speed difference below the Python call boundary?

Use only the frozen direct_cancel_delta replay, exactly the same
HIA and optimized C kernels and the same 8,714 single-step and
474 serial-per-period inputs. Recover every input through replay,
without inspecting new labels. Verify updated states, including
the empty sequence and bad output controls. Run each implementation
and variant on the same input order through a small compiled C
loop so that clocks enclose many indirect native calls. Keep the
single-step and recurrence panels separate. The loop compares
all three output words for every successful return. Compare a
matched no-op write control using previously supplied expected
counts purely as a traversal diagnostic, never as an update.

Warm separately, apply cyclic order balancing, report all timings,
pairwise signs, medians, CPU as well as wall-clock time and exact
agreement. Use 64 traversals per timed sample and 10 measured
rounds per path, in each of three process launches. Measure
instrumentation and loading separately. This measures repeated
calls under hot local conditions. Library or language-wide
conclusions and comparisons to neural backpropagation are outside
scope. The previous one-call Python timings remain in their
original report.
