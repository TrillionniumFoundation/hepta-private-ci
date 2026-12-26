# Query reuse, validity and a restricted lower bound

Given a pinned inventory, a public search depends on ordered endpoints,
date and action. The declared filter additionally depends on the profile.
After the first authorized lookup, retaining three prices and three
candidate-list digests plus the profile-independent observation masks
is sufficient to reproduce the previous decision, trajectory check and
relative success calculation. The adapter exposes only the requested
profile's filtered result and the same evidence that its original action
would have supplied. It cannot return the full itinerary list from this
projection. The application here asks for the minimum price.

Use a 46-byte key with the 32-byte inventory identifier, ten-byte ISO
date, expiry segment, two airport indices and action. The 10-byte fixed
prefix of each entry stores serving/audit origin, original raw count,
original search sweeps and evidence count. Each of three profiles
requires a signed four-byte fare (−1 for absent) and 32 digest bytes.
Each observation requires two bytes. A projected entry including key
therefore occupies 164 + 2 × observations bytes. This is packed
representation size, excluding Python container, temporary objects
and simulator memory.

For a validity segment let P and V denote the distinct keys requested
by the primary and auditor. In a black-box contract that requires an
actual search response or previously observed projection with exactly
the same key, every key in P ∪ V must be fetched at least once. A
shared first-miss table attains the bound regardless of within-batch
service order. Two separate tables pay |P| + |V|, a difference of
|P ∩ V|. Audit-miss counts alone can overstate incremental work when
a later serving request consumes a key first fetched by the auditor.
The net increase over standalone full is |V minus P|, whereas the
number of hits crossing the role boundary can count a key repeatedly.
This is not a lower bound when answers may be inferred from other
queries, when serving the complete itinerary is required or when a
full public inventory is directly accessible to the policy.

At .10 per physical search and .0001 per additional communication
byte the audited advantage relative to an independent comparator R is

    cheap_full − cheap_R − .10 (misses_all − misses_R)
          − .0001 (wire_full − wire_R).

The initial 252 queries are included in both counts. If the two
policies have different standalone key sets, their serving costs
cannot be canceled. Offline control instrumentation is reported
outside this hypothetical fee.

On any inventory, calendar or expiry change discard prior entries.
This alone cannot detect an update whose publisher reuses an old
version label. A synthetic changed-price/seat fixture illustrates that
failure explicitly. Nothing here establishes safe reuse on a live,
personalized, non-repeatable or write-capable service.
