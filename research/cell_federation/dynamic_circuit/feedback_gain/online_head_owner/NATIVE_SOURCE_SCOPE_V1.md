# New native wrapper scope

The source pin for the new isolated API leaf is
`08e013ee3bb077a906c60fa9c4798ada5dadbebc`. It contains the actual public
Memory head bound and the newly integrated tensor-derived feedback gain.
This source publication is not a build or execution result.

The binding module is a separately versioned copy of the prior research bridge:
it changes the declared API source pin, exposes an immutable artifact borrow,
retains four raw selected head bounds, and puts the actual role on each raw
prediction request. The original bridge is unchanged. Full selected configuration,
manifest, raw query bytes, actual constructors and their attachment records remain.

The new gain wrapper calls MemoryFeedbackGainV1::derive on that same actual
artifact, with fixed recorded HCSN coefficients and the actual anchor words.
Its sixteen returned matrices and common profile are retained. The matrix digest
is SHA256 of all 16 x 64 u64 words in row-major little-endian order.
Physical error numerators and denominator use canonical decimal strings, avoiding
a u64 JSON narrowing. Native weight word Q represents physical weight one.
This API call includes its internal profile construction and checks; those are
not separately counted outer calls. No source-use or owner authority is granted.

The shared Config/Endpoint and bounded file modules will be compiled directly
from the unchanged old source paths, with those paths included in the source
closure. Compare, journal, main and the held-lease Python port are separate
source stages. No finite controls or new predictions have run here.
