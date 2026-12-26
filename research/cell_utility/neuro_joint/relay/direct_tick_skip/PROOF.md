# Selecting with delayed disclosure and no idle clock exchange

Fix reliable ordered worker streams, a shared release index and the
no-refund policy. The dispatcher sends each accepted choice immediately
for the current release. The worker stores its own pending assignments.
It advances on an assignment, a poll or a terminal drain, with no
separate idle pulse.

To determine this tick's choice let K be purchased or pushed values
already known, U all unresolved subscriptions to workers not polled
at this tick, and V unresolved subscriptions to workers just polled.
Every report in V is absent at this tick by the poll contract.
Every item in U may or may not yet be complete and its label is
unknown. The [endpoint proof](../direct_tick_fold/PROOF.md) bounds
all possibilities by treating every member of U as present and
unknown, retaining K and omitting V. If this forces the same choice
for all completions, that choice equals full disclosure. Otherwise
poll one or all unresolved workers, move released answers to K and
the rest from each polled worker to V, and repeat. Three peers bound
the number of poll rounds. At the next tick previously polled but
unresolved items again belong to U.

Inductively the selected workers, requests and subscription bits
remain the same, since the no-refund cap depends on earlier choices
alone. This does not promise identical visibility or an identical
intermediate learned state. The worker may reveal an already completed
bit later than its original deadline. If a later action might need it,
the bound keeps it among the unknowns until its worker is polled.
The final drain reconstructs all subscribed reports for finite delays.
With missing outcomes the simulation simply withholds every response.
A credit-issuing rule, a different reward-dependent budget or an
order-sensitive learner would require a new proof.

Each worker retains the last physical tick it received, initially -1.
A request names a poll, unsubscribed assignment or subscribed assignment
by kind 0, 1 or 2. For a gap below 70 the byte is 3*gap+kind. A larger
gap uses 210+kind and the absolute ordinal in a second byte. A zero
gap is possible when a poll precedes the assignment at the same tick.
It cannot be a second poll or a second assignment. Terminal drain and
shutdown have separate command bytes. Replies use the exact pending-set
codec with one count byte. Both endpoints remove only disclosed
positions, in descending position order. The relative index needs an
unbroken stream and a previously known release list. It cannot identify
a new live user's request without additional input.

Every separate immediate assignment uses at least one byte under this
nonempty, whole-byte, per-command framing convention. It is not an
information bound for a deployment with preinstalled worker order,
silent actions or grouped future commands. The static alternative sends
the same explicit assignments. Its lack of polling is part of the
comparison. All runs charge the 33 startup and terminal bytes per
domain plus both directions of each poll, escape and drain. Timing
files include wall and process costs separately.
