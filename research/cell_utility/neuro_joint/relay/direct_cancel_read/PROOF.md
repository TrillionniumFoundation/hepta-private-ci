# Read-only information required for the simplified airline advice task

The fixture provides an account-matched request with a simulated
reservation identifier and reason. An agent calls the local reservation
lookup once, then queries distinct flight-number/date pairs one at a
time. The public policy is pinned by hash in tools.py. Its clock is
interpreted in the same naive local time as the fixture. The requested
response is only eligibility for further discussion. Nothing is changed
and no confirmation is manufactured. Neither a new LLM nor a real
customer appears in this experiment.

## Exact model

After the first tool call, let B be one if the booking is at most 24
hours old, the cabin is business, or travel insurance covers the supplied
synthetic reason. Let X be the set of distinct leg keys. Observing a
status gives one of three classes. D means departed (flying or landed),
C means airline-cancelled, and N is any other supported status.

Refer if there exists D. If there is no D, request further confirmation
when B or some C holds, and otherwise decline. Invalid records and
unknown returns are separately audited and excluded from the following
valid-input statement. A deployed policy may have stopped before an
invalid leg. Its resulting decision on an invalid record must remain
visible as uncovered. No attempt is made to infer live entitlements
from this simplified fixture.

For a fixed nonempty X allow its statuses to vary independently over
D, C, N, without an external cache. Any universally error-free
decision on an input with no D must have queried all of X. Otherwise
one unqueried status can change to D while leaving the entire observed
path unchanged. Similarly, on an input containing D, a certificate must
contain at least one D, since otherwise all unqueried entries can be N.
One such query suffices once it locates D. The exact hindsight minimum
number of leg queries is therefore one for a referral, and the number
of distinct legs otherwise. The initial reservation call is extra.
Placing D first post hoc is generally impossible before observation.
For two legs a fixed first choice can miss the only D. This proof
also applies to every seed of a randomized algorithm required to be
error-free on all inputs. Exhaustive tests inspect certificates by
varying every hidden entry for all lengths one through four and both
values of B. Status independence is a decision-tree specification,
not an empirical claim about actual dates or the fixed simulator.

## Ranking and separation

The fitted ordering reads all valid training statuses, deduplicated
for date counts by exact flight/date key. If a day has h departed
of m observed keys, its score is (h+1)/(m+2). Missing dates score
one half. Equal scores retain the reservation's order. For independent
leg departures of known probabilities and equal read costs, descending
probability minimizes expected calls. Swapping adjacent legs i,j
changes the conditional expected calls by p_j-p_i given that the pair
was reached. The suffix is unchanged after the two failures. That
optimality need not hold for correlated flight legs, estimated rates
or unequal costs. The deterministic shuffle uses an ordering by
SHA-256 over UTF-8 cancel-shuffle-v1/ followed by flight number, slash
and travel date. No outcomes enter that shuffle.

Account sets and reasons are defined in PLAN.md. Training and
evaluation use separate accounts. Overlap in flight/date pairs is
explicitly audited. Such overlap can influence date aggregates even
though deployment performs all required read calls and does not look
up an exact key from training. Further breakouts inspect flight number
overlap with different dates. Repeated exposure across tasks is counted
without adding observations to an independent-sample claim. All six
strategies run separately per account request. An additional full-read
audit runs after all strategies and cannot provide calls to them. The
fit is reconstructed once in the scoring process and compared with
its prior lock. Private records remain local and only aggregate tables
are written.
