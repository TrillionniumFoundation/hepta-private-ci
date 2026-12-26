# One command namespace per direction

The earlier live recognizer reads an ordinal if the first byte is at
least 238. With a roster containing the route 1→2, take the general
half for slot 2, first side, transfer airport 0, time 1, party price
0 and direct high 256. Time is not a whole minute. The tag EE and
the first seven bytes of this otherwise valid nine-byte record are

    EE 01 00 00 01 00 00 01

The legacy recognizer sees event 1, slot 0 and a direct price of
16777217. The buyer is exactly peer 1 and the first group is current.
The compact receiver sees a partial record. An authorized quote and
a separately decoded command can each be valid while their previous
joint grammar fails.

## Disjoint ranges

For this reliable ordered stream reserve FF for commands and FFFF
for the terminal pair after support 144. Each link knows its peer
i and direction. All earlier complete, compact and partial data
start below FF. Fix the choice of data grammar before a session.
These data grammars must never switch implicitly on a live link.
Every session has 576 batches j of eight owners. Event e = 8j+b
identifies the buyer b. The receiving peer on a buyer decision knows
b=i. A request must come from b, an invitation or seller result
must be directed to a distinct peer. The receiving root knows the
source link for requests and treats the root's own request locally.

An eight-byte inquiry or invitation begins with FF, followed by a
two-byte integer e + 4608 floor(slot/256), the low slot byte and the
full four-byte unsigned price. The code is in [0,9216). Check the
slot's range, price validity, expected four-batch window and direction.
A seller outcome is a three-byte command with two-byte integer
9216 + 2e + success. Its interval ends before 18432. A buyer decision
uses 18432 + 29j + digit. There is one rejection and precisely
7 + choose(7,2) = 28 valid nonempty seller masks for the known
buyer. The last code is 35135, below 65280, so no command has FFFF
as a prefix. A second-byte FF is always terminal, with no ambiguity
at the adjacent support boundary. These fixed-width decision codes
can recover the entire event, not only the current four-batch index.

A receipt for a command is a two-byte event. An acceptance or buyer
outcome on a dedicated response turn uses a two-byte event and one
bit-valued byte. These two forms are never multiplexed with data.
A seller's initial invitation, response and receipt take 8+3+2.
Its result command and receipt take 3+2. A buyer sends 8, gets a
three-byte decision and returns two bytes. If accepted it reports
3 and receives 2. Thus each participating nonroot party still costs
18 bytes and five application writes. Refusals stop before the last
two messages. The local state machine excludes duplicate invitations,
replayed outcomes, missing decisions and a support response arriving
while a seller is still awaiting the outcome. After a failed or
interrupted exchange a client cannot infer completion from the
proposal. No reordering, loss recovery or identity service is promised.
