# Canonical transformations without cross-session state

A submitted sparse document consists of sorted triples of table name,
row identifier and a string. That string is itself the standard JSON
serialization of the matching typed record with sorted keys and
ordinary spaces. Parsing the outer document and then each inner
string therefore yields a list of complete nested records. Recreating
each inner string with that same serializer and the outer compact
serializer recovers the former bytes. This proof assumes canonical,
finite, round-trippable JSON inputs of the fixed simulator. It would
not preserve arbitrary JSON whitespace, duplicate keys or alternative
numeric spellings. Test every actual frame after reconstruction.

For MessagePack, keep list order, distinct booleans and integers,
UTF-8 and double precision including the sign of zero. The pinned
records must fit the MessagePack scalar range. The field variant
uses a dictionary of sorted public property names in the root
and definition objects of the database model schema. Only named
properties are used. A known key maps to its integer index and
unknown keys stay literal strings. Integer codes and strings are
disjoint even for strings consisting entirely of digits. Decode
recursively with the same public book. The encoder never populates
the book from any row, teacher, history, customer or evaluation
outcome. A new record needs no special reference. A missing book
chooses independent zlib before any packet, and a mismatched version
refuses the session. The handshake assumes the scheme number names
a trusted prevalidated implementation.

Every fixed non-raw format carries its own four-byte length. The
mixed format constructs all candidates and prepends a one-byte
mode to the shortest frame with a fixed order for equal lengths.
It cannot beat the uncharged sum of per-frame minima and may be
larger than a fixed codec. The raw length was already sent before
the decision to request a payload. Include the same three session
handshakes, per-frame acknowledgment and dispatch control sizes as
direct_compose_patch. Charge one additional shared field book with
a four-byte length at a cold receiver for field and mixed profiles.
Sender-side public schemas and generic code are preinstalled.
For N repetitions the total is N times the recurring body and
control count plus one setup and, for cold profiles, one book.
No savings from reusing a trace or state across users are allowed.

Clock five repetitions after warm-up, rotating the start mode.
Each measures all requested states, an explicit copy of each frame
and complete decoding checked against raw bytes. Separate setup
includes one schema extraction and four generic codec constructors.
It does not include archive parsing or agent simulation. CPU and
wall measurements are local, with actual library versions recorded.
Rates inferred from serialized quantities are conditional calculations
only. No external state transmission takes place.
