# Observable reward, calendar expiry and policy-dependent state

A selected search with a valid answer certifies feasibility but may
not certify global minimum price. The chosen-only controller therefore
uses one feasible-count per endpoint and no price label. Uploader
earnings, terminal labels and alternate evidence are absent from its
decision inputs. A verified experiment starts the eight candidate
days from the same published morning state. On any request where all
eight decisions coincide, the success term is identical. On a
disagreement both answers are needed and sufficient. Subtracting
the K=1 total therefore cancels every unknown term. Signal acquisition
costs for the deployed policy are still charged in full.

A decision on date d may read a report from an earlier evaluated day
i only if i + lag ≤ d in evaluated indices, the calendar age is at
most the declared lifetime and the report was not dropped. In the
two-step, one-calendar-day condition, every possible arrival is already
stale. No decision may differ from the cold-start rule in this control.
The two-step, three-calendar-day rule can admit an arrival across the
one-day gap. Check the historical eligibility again from the issued
observations without inspecting any unselected labels.

For the verified leader, let R_d(K; x_d) be the daily success total
less synchronization cost from the deployed morning state x_d.
The contrast to the best single period, always evaluated on that
same sequence of morning states, is

    max_K Σ_d R_d(K; x_d) − Σ_d R_d(K_d; x_d).

This is an external comparison on one trajectory. A fixed-period
deployment instead has its own recurrent states x_d(K). Its total
can differ, since a period alters queried actions, thereby changing
later evidence. Report both contrasts. The actual deployment comparison
must also include every control message, observation and audit query.
No claim of a regret guarantee is made for these deterministic rules.

There are 4,608 selected service calls and 252 shared warm-up calls
per deployment. A one-byte command sent to seven peers at five bytes
of framing and confirmation per message costs 42 bytes each day. The
chosen-only count report costs another 42. The verified daily report
consumes 35 + 7 × 48 × 5 bytes plus two per selected non-root
observation record. The evaluator can re-use a deterministic result
when different policy replicas ask for the same query. No such reuse
is counted in the per-policy utility. All clocks and mock retrieval
counts must distinguish benchmark work from this accounting model.
