# Source closure amendment V1: exact lazy comparison exclusion

The first source-only preparation job `1a2be9edea9-49c7-d352`
failed while parsing a function-local `import torch`. It did not execute a
control, compile a source, import a model module or make a model call. Its
original plan directory, command, durable exit 1 and stderr are retained.
The first source version `15493a0bdda411612ada96c0a22ff82206a6e9b6`
is retained; this successor does not change the three numerical controls,
their ordering, thresholds or call budgets.

The excluded nodes are exactly lines 556 and 557 of
`tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py`,
whose complete 30,078 bytes have SHA256
`43355c46a635dce0973c44000d853f2c19cd19ac0340e17600bb2866aade3963`.
Both imports occur inside the top-level function `compare_upstream`:
`import torch`, and the named imports `affine_coefficients, renewal_scan`
from `tools.hcsn.direct_stem_20261227.upstream.model`. The preparer checks
the complete source digest, function, exact AST node kinds, names, line
numbers and absence of any further import in that function. It retains the
entire native_renewal source unchanged. All other imports remain in the
conservative graph or are rejected as unregistered dependencies.

The actual control path uses the already frozen scalar and integer
interfaces. It does not call the old upstream comparison qualification.
The old module's optional comparison is reachable only through a different
qualification path; importing its scalar definitions does not execute the
function body. This statement is limited to the frozen caller graph. It is
not a claim that the optional function cannot be called by arbitrary Python.

To enforce the qualification boundary, the entry installs a first
`sys.meta_path` finder before importing any control modules. It rejects
`torch` and every submodule, and the exact upstream package and every
submodule, before their loaders run. Installation refuses already-loaded
forbidden modules. The finder records rejected attempts; before/after
receipts require the same finder to remain first and the attempt list empty.
The existing actual `sys.modules` source checks independently continue to
reject those modules. An attempted optional import therefore fails the
qualification even if a caller were to catch its import exception.

The source manifest records the two exclusions explicitly. It does not
label them as observed loaded modules or as a complete dependency package
for the old upstream qualification. Runtime source observations remain
separate from static closure. The qualifier retains import-fence before/after
receipts and the outer process still keeps any early or late failure.

This change adds no new control, model prediction, native API request, Cell
update or ledger operation. The successful V3 compiled binary and all
scientific sources remain unchanged. Only source preparation and import
coverage enforcement change; W01–W03 still require independent review of
the final successor source package and exact invocation before execution.
