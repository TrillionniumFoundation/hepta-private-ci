# Source-built v95 compiler compatibility

`historical-v95-source` is an explicit compiler selection for the retained v95
Store. It starts with the actual B3 from a completed matching current-source
cold replay. The complete original cold report, nested qualification, three
actual cold generation images and current source inventory are read again.

The selected HIA program is the complete `examples/hia_bootstrap/selfhost.hepta`
from commit `27549d17f7603646caacb91298291e1c3ff8c7e7`, Git blob
`d798af72bcb3614b871c940291a3ff0407216927`. Its new retained path is
`examples/hia_bootstrap/agent_store_compiler_v95.hepta`. The 474,960-byte source
has SHA256 `4280fe2c1b14ee1345e92dd55927b5f4dc2cca35f34da02cca85832151a61359`
and contains all 127 functions, 1,502 blocks and 8,188 operations. The current
Core verifies the complete program before its first native compilation.

Four actual calls produce G0, G1, G2 and G3. G0 is produced by current B3;
each later generation is produced by its actual predecessor. G1, G2 and G3
must each equal the complete 641,344-byte compiler with SHA256
`acb6478d1a466d17210611c5fcbbd5aeec3109b0813e917f0bb5c8419f3c33a9`.
The normal 20-second wall, 10-second CPU, 256-MiB address-space and 8-MiB stack
limits remain in the existing native child. All four full 1-MiB output buffers,
source inputs, requests, stdout, stderr, images and receipts are retained and
independently reconciled. A missing bootstrap, substituted predecessor, changed
output tail or unequal successor rejects the selection. No historical machine
image is an input, and there is no failure-triggered compiler fallback.

This selection exists because the current compiler and original v95 compiler
have different valid machine layouts. The historical compiler contains its
original call-budget and multi-result implementation; current emission uses a
different scalar register reuse and recursion profile. Replacing the expected
v95 raw hashes would also invalidate its fixed function-offset word filters.
The compatibility compiler instead reconstructs those original raw bytes from
their complete HIA sources. The 46 retained original Store files, build plan,
word-filter frames, four module pins, final root pin and original three tests
are unchanged.

The Store builder and qualifier accept
`--compiler-profile historical-v95-source`. The default selector remains
`matching-current-cold`. CI explicitly chooses the source-built compatibility
profile for the unchanged v95 Store gate. Initializer, batch and cost-sequence
companions still use their normal matching current B3 constructors. The final
qualifier rereads the full four-generation selection after the original three
transaction, recovery and query tests. This does not activate a default Store,
replace SQLite, prove all-input compiler equivalence or promote a release.

Before integrating this profile, a separate development probe on source
`be1cdd6483a938057673aeb8be72b65a3ed3be2e` used its matching cold B3 to
reproduce all original raw/filter/module/root pins and run all three original
Store tests. That observation belongs to the probe's exact source and inputs;
the integrated profile requires a new complete current-source cold replay.
