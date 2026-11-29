# Exact confirmation arithmetic for four fixed strata

This is a pure component of the unexecuted two-head confirmation design. It draws
no entropy and receives no model, hidden array, or original observation. The
four labels are fixed to11/IID,11/OOD,23/IID,23/OOD and each requires512 paired
binary64 differences. A partial cohort cannot produce a complete family result.

## Statistical contract

For independent D_i in[-5,5] and the null E[D]<=delta, each nonnegative factor
(5+D_i)/(5+delta) has expectation at most1. Independence and Markov give

    Pr(product_i(5+D_i)>160*(5+delta)^512) <= 1/160.

Delta is exactly Fraction.from_float(1e-8), not the decimal rational1/100000000.
Only this exact rational product decides the mean test. Logs, bootstrap, and
approximate confidence endpoints do not substitute for it. A positive sample
mean alone is insufficient.

The bad-tail event is the strict D < Fraction.from_float(-.05). With zero events,
the null p>=1/100 is rejected because160*99^512<100^512. The same inequality is
false at504 and true at505;512 is predeclared. Any observed bad tail fails the
tail criterion even if the mean product passes. Four mean and four tail tests
each use1/160; the union bound is8/160=1/20. No independence across tests or
strata is needed for that family bound. Within-stratum independence is required.

The generator-specific uniform bound is established separately in the pinned
BOUND_AND_STATISTICS.md. This module checks supplied values against[-5,5] but
does not prove that arbitrary observations or data-dependent accepted samples
come from that population. Whole-study operational abstention is permissible;
resampling, replacing failed worlds, increasing N, or favorable pooling is not
part of this component.

## Exact binary64 words and finite work

The input digest is over complete little-endian binary64 words, preserving-0.
Arithmetic uses exact Fraction conversion. The output carries an exact dyadic
sample mean, all decision flags and counts, and a fingerprint of the full
product numerator and its denominator exponent. It avoids both floating
product overflow and huge decimal-integer serialization. Retained original
world records remain necessary to replay these fingerprints.

A represented difference has denominator exponent at most1074; each positive
5+D factor has numerator length at most1078 bits. A512-factor numerator has at
most551936 bits. The fixed threshold and exact comparison cross-products fit
below2^20 bits. Every explicit arithmetic product/comparison checks this cap;
the complete result including its successful work ledger must fit64KiB.

Counters describe explicit Fraction/BigInt calls, not machine-level arithmetic
operations. Imports, input generation, hashing, all CPU, I/O, failures and
outer serialization must also be charged by the eventual owned driver. A
budget exception or final-byte-cap rejection does not mark a family completed.

## Authority remains separate

This component does not evaluate the original NumPy empirical mean/worst gate.
The eventual runner must report that unchanged gate, source/candidate identity,
all frozen outcomes, original head-construction costs and whole-run closure.
All freshness, numerical-profile, source and adoption authority flags remain
false here. Pure statistical success is not an actual model-quality result.

Nine manufactured controls cover constant-gain exact references, small positive
means that fail the product, a harmful tail with an otherwise passing mean,
overflowing naive products, zero factors and subnormal inputs, signed-zero
identity, exact binomial sample-size boundaries, incomplete/corrupt inputs,
interruption and the final certificate cap. No earlier mathematical suite is
rerun and no fresh schedule is generated.
