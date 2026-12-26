# One startup echo, two loss units

Root 0 instantiates its own account of 30 before admitting a
response. Endpoint 1 receives and echoes an eligibility bit in
one byte, appended to the first setup message and its ordinary
reply. The original header length remains unchanged. Both peers
know the profile out of band just as they know the session tag.
The consumer reads the extra byte before replying. The root
checks both the ordinary receipt and the echoed authorization
before subsequent service. An incomplete exchange terminates
the session. The appendix has separate parsing and checking,
outside the original header's coverage.

Compared with separate transmission the two extra bytes are
still sent. Exactly two application writes disappear per launch.
At eight units per write this saves sixteen even in a launch
without a single address. A preconfigured broadcast-only launch
still saves two more units when no service is used. These are
counts at the application boundary on reliable local streams.
One application write may produce multiple system or network
operations. Two writes need not produce two packets.

## Balance and duplicates

Use the [same spending order](../direct_flight_permit_live/PROOF.md).
Prepay before reading any address, and require a mandatory status
on the next support frame. A continuation depends only on a
previous acceptance and eligibility. Full blocking failure
issues a negative receipt. Artificial logical discards happen
after receiving and checking the planned bytes in full. Missing
or conflicting bytes abort service. A required second copy
therefore cannot disappear silently, even when a fixture says
to discard a copy. One accepted response can avoid at most six
ordinary corrections of six bytes each. Only actual savings can
fund the next approved response. Each row is independently
recomputed with the same immutable archive of ordinary costs.

| Profile | Answer bytes | Signal bytes | Deferred status bytes | Extra writes | Prepay |
|---|---:|---:|---:|---:|---:|
| One reply | 2 | 0 | 1 | 1 | 11 |
| Joint copies | 4 | 0 | 1 | 1 | 13 |
| Distinct writes | 4 | 0 | 1 | 2 | 21 |
| Imposed retry | 4 | 1 | 1 | 3 | 30 |

The joint discard of one logical copy preserves a second
copy. Losing the entire application write removes both. Losing
the first of two distinct writes preserves a copy, but a common
outage removes both. The imposed retry assumes a reliable trigger
and a reliable second delivery. It cannot demonstrate that
ordinary independently repeated attempts achieve reliability one.

## A paid, single opportunity

Condition on the current history and a fixed potential saving
S in [0,36] if any reply succeeds. The model below assumes that
a discard leaves enough framing information to issue the status
at the same cost. It excludes changes in later permissions or
information. If a complete application write fails with
probability q, the single reply and joint pair both succeed with
probability 1−q. With independent failures on distinct writes,
a split pair succeeds with probability 1−q².

The incremental expected value of splitting a joint pair is
q(1−q)S−8. It can be strictly positive only for S>32 and then
exactly for

    (1−sqrt(1−32/S))/2 < q < (1+sqrt(1−32/S))/2.

At q=1/2 the maximal gain over the joint pair is one unit for
S=36. The premium over the single reply is ten, so the gain is
at most 36/4−10 = −1. Under this model paying for a split pair
cannot beat the single reply on one such opportunity. If each
*logical copy* independently fails even within one write, the
joint pair instead gains q(1−q)S−2 over the single reply. This
different model allows a gain for S>8.

With a shock probability d that drops both writes and residual
independent failure q otherwise, the benefit term falls to
(1−d)q(1−q)S. Under identical complete failures the second
write has no benefit. More generally, at fixed first failure
probability, the improvement is S times the probability that
the first fails and the second survives. Marginal failure rates
alone give no positive lower bound under unrestricted dependence.
For example, equally frequent perfect co-failure and perfectly
alternating success have the same half-failure marginals and
opposite conclusions at S=36. These models are conditional
comparisons. The actual deterministic stress runs establish no
failure probabilities.
