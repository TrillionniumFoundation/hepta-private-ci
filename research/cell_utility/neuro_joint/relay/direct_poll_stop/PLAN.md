# Causal retirement against an equally fitted fixed stopping time

Use only airline. The retail first-five route is constant in the previous
fixed-budget study and supplies no new choice contrast. Freeze the common
airline global warm prior from the original training keys, the same o4
fallback, five overrides without refunds, and descending upper-endpoint
polling. Split all 33 existing training keys into even and odd sorted-key
groups of 17 and 16 tasks. Use four calls per task in the nominal recorded
calendar of each group. Train on delays 0, 60, 600, 3600 seconds and
permanent loss. No held outcomes enter fitting. The full training prior
is shared across both training groups. Group fits are sensitivity checks,
not validation. All archives have been analyzed before.

Compare three families of exactly 69 candidates each, including immediate
retirement. Retirement is permanent and uses o4 for the current and all
future dispatches. All candidates can subscribe at most until the known
last useful dispatch. A planned fixed stop omits the unnecessary final
subscription, favoring the fixed policy.

* Fixed time m from 0 through 68 permits m initial decisions.
* Availability k from 1 through 68 retires before committing this choice
  if k or more paid o4 responses have arrived. Zero stops before starting.
* Signed feedback k in {-34,...,-1,1,...,34} retires before committing
  when paid o4 successes minus failures first reaches at least positive k
  or at most negative k. Zero stops before starting.

Triggers are evaluated after the normal polls for the current choice.
They cause no extra free poll. A complete response batch is incorporated
before testing. The archive timekeeper exposes neither future dates nor
the lag. All rules see only the same prior and reports requested so far.
Charge earlier polling costs even on a stop, and drain every remaining
subscription. Model permanent losses by empty replies. Run a common
hard envelope of 220 extra bytes above the no-feedback baseline and 96
serial decision-poll rounds per group. Also report the looser case with
only the five-change and lifetime limits. The common guard retires before
polling if worst reply sizes, all current peers and a final drain with one
extra subscription could exceed either budget. Sessions have at most 68
dispatches, so no ordinal escape is required. Test the guard and show
actual spending separately. A common allowance does not force equal spend.

Optimize success minus 0.1 per switch from the domain incumbent, minus
the same price per extra byte and per sequential decision poll. Primary
price is 0.001 success units each, with 0 and 0.005 sensitivities.
Pool all training tasks, weighting each of the five lag settings equally.
Resolve equal total net score by lower sum of charged bytes and rounds,
fewer overrides, then candidate order (zero, then increasing magnitudes
with positive before negative). Also fit each training group alone.
Freeze fits and then the held actions and charged communication before
scoring. On 17 held tasks evaluate all fitted policies, immediate fallback
and full commitment at the five lag settings. Over all finite common lags
from 0 to 3600 seconds, report exact win, tie and loss lengths against the
training-fitted fixed retirement at the same budget and price. Include
the arithmetic bounds, worst lag and optimistic hindsight comparator.
Do not choose a production policy from this reused evaluation.
