# HIA authored clock memory: finite ABI v1

This is a new lowering of the directly authored sparse delay weights. The CPU
model and its 65 ingests are separate evidence; no native claim exists until
this source has been assembled and its own frozen calls have completed.

## Domain and dependency

- Slots S: 2..33; channels C: 1..8; N=S*C.
- Values: exact signed i32. The kernel moves their 32-bit representation.
- Grid tick: unsigned integer 0..2^63-1. Existing nonempty state must admit one
  next tick; an empty state may start at any tick in this domain.
- Clock step: two positive u32 integers. The host verifies their reduced
  rational form and the complete canonical Gene document.
- Clock and gene tags: opaque 32-byte identities. The native kernel compares
  them but does not authenticate events or compute the Gene hash.
- Three disjoint owned buffers: config readbuf, input readbuf, state mutbuf.
- Entry: clock_memory_ingest(config,input,state) -> u32.
- No interpolation, resize, persistence, external transaction, or event
  authentication is performed by this entry.

All integers below are little endian. Every reserved byte is zero.

## Config: 128 + 16*N bytes

| Byte offset | Width | Meaning |
|---:|---:|---|
| 0 | 4 | MCV1 |
| 4 | 4 | version=1 |
| 8 | 4 | S |
| 12 | 4 | C |
| 16 | 4 | N |
| 20 | 4 | record width R=4*C+32 |
| 24 | 4 | config length |
| 28 | 4 | state length=96+S*R |
| 32 | 32 | canonical Gene identity |
| 64 | 32 | canonical clock-contract identity |
| 96 | 4 | positive step numerator |
| 100 | 4 | positive step denominator |
| 104 | 4 | input length=128+R |
| 108 | 4 | number of nonzero entries=N |
| 112 | 16 | reserved |
| 128 | 16*N | entries (destination,source,selector,weight), each four u32 |

Entries are ordered by destination j=0..N-1. For j<C, source=j,
selector=1 (new input), weight=1. Otherwise source=j-C, selector=0
(previous state), weight=1. All implicit matrix entries are zero. This
completely specifies F and G. The execution reads source, selector, and
weight from each admitted parameter entry; it does not ignore the weights.

## Input: 128 + R bytes

| Byte offset | Width | Meaning |
|---:|---:|---|
| 0 | 4 | MIV1 |
| 4 | 4 | version=1 |
| 8 | 4 | C |
| 12 | 4 | reserved |
| 16 | 8 | new tick |
| 24 | 4 | expected state count |
| 28 | 4 | reserved |
| 32 | 8 | expected old cursor; zero for empty state |
| 40 | 8 | reserved |
| 48 | 32 | expected Gene identity |
| 80 | 32 | expected clock identity |
| 112 | 16 | reserved |
| 128 | 4*C | new channel values |
| 128+4*C | 32 | new event identity reference |

## State: 96 + S*R bytes

| Byte offset | Width | Meaning |
|---:|---:|---|
| 0 | 4 | MSV1 |
| 4 | 4 | version=1 |
| 8 | 4 | S |
| 12 | 4 | C |
| 16 | 4 | valid count 0..S |
| 20 | 4 | reserved |
| 24 | 8 | current tick; zero when empty |
| 32 | 32 | Gene identity |
| 64 | 32 | clock identity |
| 96 | S*R | newest-first records, values then 32-byte event reference |

For nonempty state current tick >= count-1. Record i has the derived tick
current_tick-i. All bytes of records i>=count must be zero. They are unavailable,
not observations with value zero. After a successful call the newest record is
the input, previous valid records shift by one, the oldest may be discarded,
count becomes min(count+1,S), and current_tick becomes the input tick.

## Host ownership and replay

Before native entry the owner must verify the whole canonical Gene, external
latest state identity/cursor, fixed config and artifact identity, buffer extents,
and nonaliasing leases. Expected count/cursor plus tags inside the ABI alone
cannot detect another same-tick state or a rollback of both state and anchor.
The host must compute the new canonical state identity from returned records.
No signature or exactly-once external-action claim follows from a hash tag.

## Rejects, bounded arithmetic, and writes

10: header, extent, tag, reserved, canonical unused state, or parameter error.
13: stale expected frontier, noncontiguous tick, out-of-domain tick, or exhausted
clock. A normal rejected return preserves every state byte.

Every rejection occurs before the first state write. After validation:
- N<=264, R<=64, config<=4352, input<=192, state<=2208 bytes.
- All record offsets and loop bounds are within those exact validated extents.
- Each u32 word is multiplied only by an admitted one, in u64 arithmetic.
- The one tick increment is checked before writes and at most 2^63-1.
- Reverse destination order prevents an old predecessor being overwritten
  before it is consumed. Event records also shift from oldest to newest.
- Writes then update count and cursor. A platform crash is outside the normal
  return guarantee; durable owner transactions remain necessary.

This entry implements the algebraic finite grid memory. It does not assert
finite-dimensional sufficiency for the theta continuous-memory process, semantic
learning, or real-device task performance.

