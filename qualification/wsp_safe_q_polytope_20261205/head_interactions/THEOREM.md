# Exact finite-coalition attribution of an already evaluated three-head edit

Let v(S) be the already-qualified linear expected root-utility difference between the checkpoint containing precisely the selected subset S of the fixed WAIT, READ, REPAIR head edits and the same true-trained baseline. Set v(empty)=0. The environment, public schedule, all unselected parameter words, and the complete legal graph are fixed by the input evidence.

For nonempty S, define the Harsanyi coefficient

    d(S) = sum_{T subset S} (-1)^(|S|-|T|) v(T).

For player i among three heads,

    phi_i = d({i}) + (d({i,j}) + d({i,k}))/2 + d({i,j,k})/3.

Equivalently, phi_i is the uniform six-permutation average of i's marginal contribution. The coefficients of sum_i phi_i simplify exactly to v({WAIT,READ,REPAIR}). The dividends similarly sum exactly to v(all). These identities concern functions of the same coalition values; adding independently widened output intervals is unnecessary and would lose cancellations.

Every reported quantity first collects its rational coefficient for each of the eight coalition variables. With given intervals [l_T,u_T], a positive coefficient uses [c*l_T,c*u_T], a negative coefficient reverses endpoints, and a zero coefficient disappears. All operations use Fraction, including the mean over the 64 fixed TRAIN schedules. The resulting envelope is valid even when coalition errors are correlated, but may be conservative because the original shared probability uncertainty is not re-solved jointly. We do not treat these numerical envelopes as sampling confidence intervals.

Positive interactions or Shapley attribution do not certify all-state safety, clipped NDU safety, unique neuron causality, a minimum edit, or performance on new schedules. The all-state fields from the existing qualification are retained separately. We do not choose a new candidate or use the new blind256 data. This is 0-forward, 0-fit descriptive analysis of a fully observed fixed eight-coalition game.
