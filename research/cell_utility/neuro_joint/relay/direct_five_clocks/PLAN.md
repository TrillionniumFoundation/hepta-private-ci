# Which first-five decisions are identified without clock synchronization?

The [same five-slot intervention](../direct_five_slots/PLAN.md)
uses no feedback, so any benefit depends on its information before
dispatch. It selects the domain training leader for the first five
releases in that domain, then the fixed fallback. Airline uses o4
throughout. Retail compares Claude on those slots to o4 everywhere.
Keep the same held tasks and per-switch price. Do not choose the
number of slots or teacher from these results.

Each candidate archive receives one constant clock offset. Define a
release by the minimum adjusted start of that request over the three
teachers. Ties break by task digest then nominal trial as in the queue.
Derive a complete reachability certificate for the *set* of the first
five retail requests at every radius B >= 0 of independent real clock
shifts in [-B,+B]. Include offsets without any finite common bound.
Respect the distinction between an attained threshold and its
infimum if time ties use the secondary order. Produce explicit
witnesses and replay each through a separate sorted-minimum clock
implementation. Check small instances independently by enumerating
clock-order regions or a grid proved sufficient for the construction.

Freeze the admissible sets and threshold witnesses before evaluating
scores. Report when the first-five set can first change, when any net
advantage disappears, and the exact achievable score and archived
price ranges at zero, one minute, ten minutes, one hour and arbitrary
constant offsets. Show continuous critical radii and separately list
the observed 27 clock perturbations. Compare a strict common release
clock chosen from one teacher alone and all three choices as timing
controls. Keep all episode labels, switch charges and training priors
fixed. As an extreme sensitivity control with arbitrary request order,
report the best and worst score over any first five, allowing for
the changed within-task dispatch order and entry cost. These are
uncertainty sets and cannot be interpreted as probabilities or
as live choices. Do not generalize to time-varying offsets.
