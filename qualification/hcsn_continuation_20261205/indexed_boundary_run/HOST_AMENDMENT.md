# Pre-execution host amendment

The earlier source and protocol are frozen in
`qualification/hcsn_reset_identification_20261204/indexed_boundary_oracle/`.
At the start of this continuation, that directory and its tracked baseline
tree contain only `oracle.py`, `PROTOCOL.md`, and `FROZEN.json`; they contain no
result or execution log. This inspection establishes absence of an archived
result in the inspected repository, not that no unarchived remote run ever
occurred.

The original execution location was the existing ROG CPU. The parent has now
requested execution of this unresolved oracle from the available checkout.
This run uses the current execution-host CPU because the HeptaRuntime tool
route is unavailable in the parent session. It must not be represented as a
ROG, Colab, or Kaggle run or as exact fulfillment of the original host clause.

The host change is declared **before the oracle is launched or any of its new
fixture results are observed**. The original frozen documents are retained
byte for byte. The scientific fixtures, finite-difference steps, quadrature
settings, tolerances, completeness rules, and negative controls are unchanged.
The actual four numerical thread environment variables are each set to one.
The frozen Python source runs once with a 180-second external timeout. No
package installation, GPU request, training, automatic retry, or budget
extension is introduced.

Only `--output` points into this new continuation directory. All scientific
inputs still point to their original files. `execution_started.json` is
exclusively created before dispatch; `stdout.log`, `stderr.log`, and
`execution_receipt.json` preserve the outcome. Existing artifacts cannot be
overwritten by the launcher. Failure or timeout is retained as such.

## Source audit before execution

The source, protocol, original reference, and mathematical appendix all match
the frozen byte sizes, SHA-256 digests, and Git blob identities. The appendix is
stored in the checkout under the unsuffixed filename
`normalized_flux/INDEXED_MOVING_BOUNDARY_EXACT_SUBCASE.md`; its bytes match the
seal's `INDEXED_MOVING_BOUNDARY_EXACT_SUBCASE_v2.md` identity exactly.

Static review found no blocking scientific discrepancy: the physical debt PDE
keeps separate calendar and remaining-maturity derivatives; indexed coupon,
principal, recovery and equity rollover cash flows are included; independent
IG/Levy laws retain the away-drift defective mass; the fixed-value derivative
includes the changing optimal initial boundary. Independent numerical
quadrature and finite differences are genuine checks of the closed formulas,
although their stated numerical error estimates are not rigorous global error
bounds.
