# Which service calls could possibly be recovered by copying visible values?

Predicting the right method does not supply its arguments. We inspected field
types in the first training file (321 calls, 1,192 string values) before this
plan. Reuse only SGD train/dev, with the same roster, no private materials and
no execution. The dev actions have already been evaluated but not their values
as prediction targets. Derive aggregate counts only. Do not store text, names,
parameter keys, parameter values, dictionaries, individual labels or traces.

## Observable protocol

Observe complete visible utterances before the next service call. Use the
first annotated method and parameter dictionary, after a user turn, read as
targets only after building inputs. Do not read latent service sets, frames
without calls, state annotations, spans, tool results, current response or
future turns as inputs. Earlier teacher service calls are visible history.
Report all 7,666 calls on the already used 2,482 conversations. No new split.
Account for parallel calls, empty dictionaries, field counts, types and
repeat calls. Rerun on the 13,239 call positions of the previously exposed
test set using the same constraints and no test service schema.

## Bounds on a specified class of predictors

Assume the exact service, method and key set are given by an oracle. A literal
value can be copied when the normalized value is a contiguous token sequence
in one allowed utterance, without crossing a boundary, or exactly one
normalized previous scalar argument. Use lowercased ASCII letter/digit runs,
no stemming or number parsing, reject values with no token. This is lenient
about punctuation, case and spacing. For each scope count covered values and
calls for which every target value can be recovered. These are upper bounds
for this normalized copy class on this corpus only, not a ceiling on systems
that can compute or generate new values.

Scopes in order are current user message, all user messages, all prior visible
text including current user, plus earlier argument values. Finally allow an
in-memory map of constants for each exact parameter key, learned only from
training. This last map contains normalized strings seen for that key in at
least five distinct training dialogues. This permissive oracle still chooses
the right value among all alternatives. Compare the normalized ceiling with
one requiring exact case-sensitive substrings and exact previous values,
without the learned map, using the same source boundaries.

## A real causal baseline conditional on the oracle keys

Use the last value of the same service and key if available in an earlier
call. Otherwise abstain. Compare with backoff to the most frequent normalized
value from the five-dialogue map for that key, ties broken lexically.
Report attempted fields, correct fields, all-fields correct, wrong proposals
and no proposal. Check that guessed values always fall inside the applicable
upper bound. Contrast first and later calls, seen and unseen key names. On
fixed full input histories give a finite lower bound by counting conflicts
in the complete normalized object for equal history and oracle key tuples.
No result qualifies as autonomous tool success. Reproducing a teacher is
insufficient for usefulness, consent or payment.
