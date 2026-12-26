# Equivalence of the four-word update

The read-only membership array has eight little-endian 256-bit rows.
The state has 384 rows immediately followed by eight decision rows.
Each row occupies 32 bytes. A freeze frame consists of opcode zero
and eight 64-bit row indices. An update frame consists of opcode one
and zero to 2,048 records. Each record contains four 64-bit values
for cell in [0,7], action in [0,1], endpoint in [0,127] and nonzero
four-bit evidence. Each of eight queries has at most two responses
requested by at least one of the paths, each with at most 128 relevant
endpoints. The host is responsible for authorizing the profile, date
and semantic validity of each record. The native boundary verifies
the shape and all indices before writing and assumes disjoint,
correctly borrowed input and output buffers.

Freeze copies rows from the first 12,288 bytes to the final 256
bytes only. The largest source word starts at 383 × 32 + 24. Its
last byte is 12,287. Update targets only the support region. The
highest target word begins at 127 × 96 + 64 + 24 and ends at the
same bound. Membership and decision indices use 32 × cell plus a
word offset at most 24. Frame sizes, strides and indices are checked
before multiplication. The largest accepted event frame has 65,544
bytes. The loop decrements 32 by eight, or advances a validated whole
record at a time. Empty updates return without touching state.

For a word of 64 coalition bits, let D be the frozen direct choices,
M the observing cell's membership mask and E the set of entitled
recipients. Set E = M AND D for a direct return or M AND NOT D for
a transfer return. For each profile, set all E bits on a positive
flag. Clear all E bits on a complete negative. Otherwise leave them
alone. These are independent Boolean operations per column. Applying
them word by word is identical to the earlier single 256-bit integer
recurrence. Membership is checked before applying facts, so columns
that only chose an action but excluded the uploader never receive
the update. The eight frozen decision rows survive every update.
Inductively, the next batch sees the prior committed state.

The host wraps the unchanged selective simulation in a private
function namespace with one binding replaced, the constructor for
the decision engine. The original module and source remain unchanged.
The full path must consume those choices in actual searches and
supply exactly the locked audit result. Compare all 576 choices,
event lists, updated states and private states between backends.
Separately replay identical frame sequences in memory. The native
batch driver is a C loop shared by C and HIA. The per-frame driver
crosses the Python foreign-call boundary for each invocation.
Python also has an unpacked integer loop without byte admission.
These distinctions prevent treating restoration, packing, runtime
crossings or compiler costs as free.
