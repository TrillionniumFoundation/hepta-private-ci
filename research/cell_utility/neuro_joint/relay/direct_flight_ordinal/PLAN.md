# Fast singletons and paired prices with explicit table preparation

Keep the [shortcut replay](../direct_flight_shortcut/README.md)
and its public task inventory. Compare the literal and ordinal
fast paths on the same nonterminal frames, plus a new ordinal
encoder and decoder. Optimize one- and two-price messages using
a sorted 32-key table, constant-time inverse ranks within each
window and the closed triangular inversion for two prices.
Retain exact wide prices and the original path at higher counts.
Test the original grammar over edge counts, wide and compact
amounts, truncation, inactive windows and all slot pairs.

Use complete windows, not only messages with prices. Report
one deployment including all ordinary frames, paid control
identity, table build time charged once for the 132 windows at
each of eight endpoints per deployment, and maximum live state.
Report an explicitly optimistic preloaded scenario separately.
Measure standalone table access on the same price frames, with
a separate loop and control, without subtracting it from the codec
time. Do not use prior task outcomes to choose an implementation.

Earlier timings were sensitive to long tails. Instrument automatic
cyclic garbage collections during each method and measure CPU
consumed within the collection callbacks' start and stop intervals.
Repeat the methods with automatic collection temporarily disabled
only for that timed block. Restore the interpreter setting each
time. Do not remove observed outliers or ignore the cost of
eventual cleanup. Compare both orders of method evaluation and
replay. Retain both roles, three price policies, both deliveries
and all seventeen assignments. Report paired variation and serial
rates against literal fast control, separating processing from
network claims. Existing calendar agreement remains an assumption.
