# Preserve the original decorated collect call

The actual source loader admits and executes `@torch.no_grad()` on the original
`collect` definition. Python AST source segments omit that decorator, so the
previous manufactured source reconstruction missed it. V2 passed its five stated
controls but incorrectly rejected this actual wrapper before evaluation.

V3 changes only collect namespace admission. It accepts a plain original
function or one wrapper with the current runtime's exact no_grad wrapper code,
globals, two closure cells, original underlying namespace, and exact no_grad
clone method/type. The called function is still the wrapper. Rank and six
retain their original namespace checks. The outer source loader remains the
authority for the original body/decorator AST and numeric runtime.

Two new control groups reuse the pinned manufactured fixture without rerunning
its five tests: one actual decorated source with wrapper/body call observation,
and five foreign/spoof/wrong-context/extra-wrapper refusals before model work.
No private model or data is included. No existing CCA computation is repeated.
All prior qualification and actual failure records remain valid history.

The actual runtime must still use the separately authenticated source loader,
model, cache, and profile. This is source-bound Python execution, not a sandbox.
The restored evaluation and statistical algorithms are unchanged.
