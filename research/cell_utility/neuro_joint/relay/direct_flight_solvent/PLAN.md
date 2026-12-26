# How much must be reserved before an order is known?

Use only the [prior](../direct_flight_phasebank/README.md)
full-bank phase choices and the same repeated placement rows.
Keep all quote policies and both roles, primary matched.
Use shared threshold 15 and both observable histories. Compare
a prearranged double-only filter and the previously specified
continue-after-success formula. Include the zero phase and
all phases of the bank. Freeze the order convention before
any window. There is no user debit or token transfer.

## Receipt and credit paths

One scheduled reply has two bytes plus one write priced at
eight. Reserve that expense and the entire acknowledgment
before any attempt. No overdraft or update on an unasked
window. A failed attempt spends the whole reserve. A successful
one releases only the verified gross saving on acceptance of
the matching delayed status. Use the following contracts.

* Status alone, no public gross release during the batch.
* Implicit clock. Keep one byte. Use the outer reliable ordered
  barrier to identify the pending issue and a code for an
  accepted gross saving in the range 0 to 36 or failure.
* Explicit sequence byte and gross byte, plus the earlier
  three-byte gross-feedback variant as control. Retain the
  cost of every field. Check old receipt replacement, event
  gaps, malformed codes, duplicate status and end-of-day
  settlement. State the limitation of replaying a detached
  subfield after losing the outer context.

Do not couple future quote selection to the ledger balance
except for rejection at insufficient funds. Declining changes
the receipt history causally, including in precomputed policy
tables. A withheld tentative return must never fund the next
proposal. The ledger is a simulation based on trusted reported
savings, without external payment or proof of actual consumption.

## Proof and replay

For every position-dependent policy and every supported binary
status sequence, compute exact minimum initial capital needed
for no budget rejection. Do it both for the observed order and
the worst permutation, retaining a witness placement and
status pattern. Show why this amount suffices and one less can
fail. Verify on a small brute-force example. Include preparation
for the common phase, fixed bank, optional dedicated writes and
cold registration separately. A declared bound is conditional
on the finite set of available deployments and their sizes.

For actual budgeted paths use balances 0, 10, 11, 22, 44, 88,
176 and the derived no-rejection bound. Replay all-failure,
all-success and alternating status under the recorded order and
its reversal. Include the old placement separately. Report asks,
rejections, preallocated costs, credited and withheld gains,
minimum balance, remaining balance, fees, counterfactual missed
positive opportunities and net actual savings compared with the
same contract at full budget. Do not treat a run without requests
as evidence of financed service. Use compact aggregate data and
a replay digest for auxiliary paths.
