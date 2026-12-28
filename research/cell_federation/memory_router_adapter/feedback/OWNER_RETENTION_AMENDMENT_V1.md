# Explicit bounded collector reads after the original live failure

This amendment changes only two post-execution file reads and their imports.
The original source is commit aa213483366181ed36d011c622f3f9b2437ddb94.
The full original V2 source package and first failed run are preserved in
evidence/feedback-live-first-v1/EVIDENCE.zip.

Both reads already target control files published with the 1 MiB control
limit. They now explicitly pass the existing MAX_CONTROL constant:

* live_retention.finish reads final.owner.json.
* live_qualify.case_once reads COST_AND_FINAL.json or its existing unknown
  completion counterpart.

The required positional argument was absent in the original version. This
caused TypeError after the complete L01 trajectory had returned. The actual
original owner and cost files are respectively 225274 and 85842 bytes, both
within the unchanged 1048576-byte bound. No bound is increased and no default
is added to the shared read_bounded API.

No scientific function, gain/noise condition, stale-read age, deadline,
ownership/authority behavior, state publication, context initialization,
fixture, sample count, retry rule, or model/host call budget changes.

The original suite remains failed, its original null fields stay null, and
posthoc restored bindings live in a separate readback report. The two
original 60-transition contexts and G01 are not repeated. Only an independently
frozen prospective continuation may run L02-L04, which were not attempted.

Static normalization of these two changes removes just the added MAX_CONTROL
arguments and imports and recovers the original AST exactly. This is a narrow
source comparison, not a new model or numerical execution. The exact original
130 source manifest is retained; 128 files remain byte-identical after this
amendment. The 102 kernel predecessor sources remain byte-identical.

The original G01 qualification remains useful only after its actual loaded
source closure is independently compared against the successor sources.
A changed overall source manifest digest must not be silently ignored.
