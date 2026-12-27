# Full-catalogue readout lock

[Protocol](PLAN.md) · [Projection and direct fit](model.py) · [Scoring](score.py) · [Training record](frozen.json) · [Tests](test_methods.py)

A local object check with lazy fetching disabled still found all 20 dev
dialogue files absent after the first fit. Only the dev schema had been
fetched. The 50,623 earlier training calls cover 52 of 53 service-method
pairs. The dev catalogue declares 30 pairs, 15 of which match a training
catalogue entry exactly. It is not legitimate to select a service using
dialogue annotations. The binary gate matches the earlier 127-file model.
The conditional ridge head contains 54,325 Q24 coefficients. Unseen pairs
receive score zero in the direct head and can receive nonzero scores
through the descriptor projection. Tied maxima count as a miss.

Use [the pinned public Git checkout](../dialogue/PLAN.md) with schemas
and local train objects. No credentials or model calls are required.

~~~bash
python3 -B -m transfer_domain.methods.model "$SGD_TREE" | cmp - transfer_domain/methods/frozen.json
~~~
