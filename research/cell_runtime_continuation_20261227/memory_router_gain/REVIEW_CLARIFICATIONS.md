# Review clarifications for the frozen V1 derivation

The V1 document and API addendum remain byte-for-byte unchanged. Independent
HCSN review confirmed the two-input inequality, active-version semantics and
integer budget thresholds, and identified the following scope qualifications.
They refine the general statements without changing the proposed interface
(temp=1, gap factor=1/4), its kappa=3/64 or any displayed numerical budget.

## General temperature families

For varying row parameters the sufficient memory-output gain is controlled by
the ratios a_i * abs(eta_i) / tau_i, uniformly over the declared family. A
positive lower bound on tau_i is a convenient sufficient restriction when
a_i and nonzero eta_i are fixed. It is not a universally necessary restriction:
eta_i may be zero, or eta_i may shrink with tau_i. Thus the V1 general-temperature
paragraph must be read with that qualification. The feature contribution must
also retain its own uniform bound; controlling the memory ratio alone does
not establish the existing fast contraction. The concrete proposed interface
keeps tau_i=1 and all prepared feature weights fixed.

## Meaning of the 57/64 bound

The value 57/64 is an output Lipschitz upper bound for G considered as a map
from the product domain (v,f,u) to the eight cell-state outputs. It is not a
contraction proof for a larger state-update operator that also evolves u or
the memory weights. Such an operator needs the actual memory update rule
and its feedback gain. The V1 same-input head-edit bound does not provide
that rule or an input gain.

## Authority of the actually executed historical version

The future adapter must bind current authority and source-revocation checks
to the actual complete version selected by parameter_age, including its
memory-output provenance. Checking only the active or staged candidate is
insufficient when execution selects an older version. The P-times-nu term
bounds numerical parameter drift; it grants no authority to execute a
revoked, missing or otherwise ineligible historical memory source.

A failed check must preserve the relevant refusal and existing owner failure
semantics. Substituting another version would require an explicitly governed,
recorded selection decision; the mathematical tracking bound does not permit
a silent substitution. This requirement concerns future memory integration:
the current frozen HCSN prototype has no memory-drive provenance adapter.
