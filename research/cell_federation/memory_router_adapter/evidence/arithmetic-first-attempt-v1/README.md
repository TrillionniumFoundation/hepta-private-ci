# First arithmetic attempt: protocol parsing failure retained

The registered command was launched once against source
9287b18aa93fd04e305fcb7d42748ed4957b8f17. Its child exited 1 while parsing
the frozen PROTOCOL.json. The file lacks its final object-closing brace.
This is a document-generation defect; it is not a failed Memory model or
a failed mathematical assertion.

The exception occurs before case-list construction and the attempted/
completed ledger in verify_arithmetic.py. Therefore all nine arithmetic
cases remain unattempted. No ARITHMETIC.json was produced. These zero
case counts follow from the complete traceback and frozen control flow;
there is no invented per-case execution ledger.

Actual job: 1a2bbbe67c5-49c7-5add. The child emitted zero stdout bytes and
1218 stderr bytes. Its full process wall time was 41701708 ns; reaped child
user/system time was approximately 0.030038/0.008561 seconds. These scopes
exclude the wrapper's preparation and log-storage work. New Memory, Cell,
HIA and native API calls were zero.

ARITHMETIC_FIRST_ATTEMPT.zip retains the original invalid protocol, all
nine exact source files, complete command/streams/receipt, before/after
bindings, original source plans and diffs, and independent V1/addendum
reviews. The original reviews remain source/proof reviews; they are not
turned into executed numerical controls. All original bytes remain.

The same original formatting helper also omitted a final brace from the
plan's FMT.json and SOURCE_COMMIT.json metadata. Their raw original files
are retained. The complete successful source-preparation job output and
Git objects remain independently available; the format defect does not
change that source history or the observed formatter process outcome.
The archive inventories malformed JSON representations by path/hash.

A static recovery record checks that appending exactly "}\n" to the original
protocol produces a valid object equal, field-for-field, to the original
prepared payload, including all nine case IDs and every numeric value.
That candidate is retained separately. This parsing/byte-binding work
does not run any arithmetic case, model, or old wrapper.

A subsequent source revision must explicitly bind the corrected protocol.
Any later arithmetic attempt needs its own prospective command, source
review and output directory. This first attempt remains failed; it is
never relabeled as the success of that continuation.
