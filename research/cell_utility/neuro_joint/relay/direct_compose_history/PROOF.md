# Sender-local public fixture history

Each link has a sender dictionary and a separate receiver dictionary.
All three links are cleared on every synthetic task boundary,
including links without a frame. No content from another task or
teacher contributes. One task with its four repeated trials is a
conditional within-fixture reuse model only. The stronger per-trial
treatment clears before every group, and the per-frame treatment
additionally clears each active link before a body while retaining the
all-link task resets. The original protocol sends at most one body
per sender per group. Therefore per-trial and per-frame history
cannot have a single hit. No independent customer should be identified
by an observed task key. This is a deliberately isolated public
simulation, with no exposure to actual customers or data transport.

Start with equal empty tails. Let T be the last 32768 bytes of the
concatenation of canonical bodies whose final receipts have arrived
in that link and task. The sender compresses using T. The receiver
reconstructs with its matching T. For raw and independent controls
no history is ever retained. For history mode a cold frame uses
ordinary zlib. Mixed tries independent zlib and raw, plus the
history format when possible, and chooses minimum data bytes.
Every frame carries the same seven-byte header of mode and
history-present flag, a two-byte sequence number and a four-byte
length. The frame is only a proposed update until acknowledged.
Do not wrap the sequence. Allow at most one pending frame per link.

On first decode, stage the bytes. Send an acknowledgment. On sender
commit, the receiver appends those bytes once and returns the final
receipt. The sender advances T only after that receipt. Both tails
then equal the concatenation suffix, proving the induction step.
A lost acknowledgment repeats the identical packet, which can
reuse only its own pending bytes. A missing final receipt repeats
the commit and receipt without appending a second time. Two missed
final receipts close the simulated link and no consumption is
credited, even though the receiver may have staged and applied once.
The fixture retains the count of such receiver applications. Missing
history with the next sequence still available produces a negative
reply, a two-way reset, and one fresh independent zlib retry. A
second malformed packet closes the link. No cross-session restart
or guarantee under combined faults is claimed.

The harness compares decoded bytes to independent local originals.
A deliberately different equal-length dictionary is tested on one
known synthetic zlib example. A history-present bit and length by
themselves cannot establish a content match. No integrity service
is assumed or evaluated. The tests verify functional parity only.
All activated choices are fixed before packet generation, and
equality of every decoded sparse state preserves each earlier
decision by induction.

Charge reset and echo three bytes each, plus three bytes apiece for
acknowledgment, commit and final receipt. One undisturbed packet costs
data bytes plus sixteen. Losing its first acknowledgment adds the
same body plus ten. Losing just the final receipt adds six. A
receiver-cache loss after a history hit costs another header and
independent body, a negative reply and a reset exchange. Each
reported fault replaces one clean transfer at a time with a cloned
prestate. Sums over these separate probes are hypothetical, not an
operating path that continues after a closed link. The successful
control has one shared invocation of each dispatch and request.
All accounting is in memory. No real delivery time or payment
is inferred.

Shuffle complete groups using Python Random seeds 997 through 1012
without reordering any group internally. Count late revisits after
intervening task resets as later opportunities with no retained data.
Keep all sixteen permutations separate from the older ordering.
These perturbations illustrate sensitivity to locality and do not
represent new users or independent task successes.
