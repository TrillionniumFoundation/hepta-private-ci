# Why exact union has a different information cost

Suppose one party holds any k distinct public keys drawn from a
known N-element universe, all in the same period and category. It
must send a fixed-size message independent of the other parties'
sets so the receiver can infer the exact aggregate category count
for every legal peer input. Consider two different k-subsets S,T
and a key x in S outside T. Put just x at the receiver and give all
other parties empty sets. The desired answers are k and k+1. Thus
the sender's messages for S and T must differ. A fixed number of
bits needs at least ceil(log2 C(N,k)). A prefix-free binary protocol
with bounded worst-case length has the same lower bound by extending
prefixes to that length. A simple request with a fixed epoch contains
no set information and cannot improve this bound. The test enumerates
all singleton peer inputs for N up to eight. Numeric N=9,000 examples
are illustrative single-period universes and do not stipulate the
actual flight support.

This argument only lower-bounds a one-way worst case. Queries
depending on the receiver's set, a synchronized directory of prior
observations, average-length compression, probabilistic estimates
and an application-specific distribution are different settings.
In particular the bound neither proves optimality of the codecs in
this experiment nor prices any particular candidate's privacy.

## Protocol

Use an established star around one designated Cell. An epoch-only
4-byte request elicits a reply before a 4-byte acknowledgement. For
the counts arm the reply is an epoch and 34-byte table. For the
union arms it is an epoch, one-byte format and 4-byte body length,
then one complete public key map. Each body starts with a 4-byte
key count. Literal mode gives each key a one-byte number length,
UTF-8 flight number, 4-byte calendar ordinal and one-byte status
category. Dictionary mode adds a 2-byte number count and a sorted
list of length-prefixed UTF-8 numbers. Every key then uses a 2-byte
dictionary index, 4-byte ordinal and one-byte category. Compressed
modes use level 9 zlib separately for each complete body, including
the count and dictionary. There is no unpriced shared dictionary.
Every format and epoch is checked. Repeated keys across parties must
have the same category. The code rejects disagreement. A category
does not recover the original raw status, and stability within a
category suffices for these tables.

The root combines counts by addition in the baseline. In the exact
variants the root unions the maps including its own, then counts
categories by period. Every distinct key contributes one observation
since equality of categories was checked. Finally the root serves
each other Cell a 34-byte aggregate table with the same request/tag/
acknowledgement overhead in all arms. All counts are range checked
by the original unsigned struct packer. No hidden service discovery,
transport encoding, compression negotiation, permission exchange,
timeouts or recovery cost is included. Each run uses an isolated
epoch namespace. Isolation and the role schedule are prearranged.
All maps are simulated in memory. Public keys can reveal individual
interests even without an account field. Failing permission, these
union arms are ineligible. They illustrate the cost of enabling the
centralized reference.

## Cost threshold

Use the two already-scored direct_cancel_graph losses, dense and
central. For each training condition with n evaluation tasks define
G = n (loss_dense − loss_central). The committed means are rounded
to 10^−12, giving absolute error at most n times 10^−12 for this
difference. Neither the star root nor the encoding changes either
model. Against counts-only, a union message schedule with extra
B positive bytes per refit has positive net value at byte rate b
only if G>bB plus any other added costs. The JSON cap is computed
from the rounded differences and ignores other costs. Reusing a
table for r equally profitable evaluation cohorts would multiply G
by r but pay for bytes once. Rebuilding after each cohort repeats
both costs and gains, so it cannot reverse their ordering. No
stationarity or causal extrapolation is asserted.
