# HIA native components

This directory restores 44 checked HIA component sources and their build and
compatibility tests from commit `c51d6b43e34fcad84dede68f4824ed89780e31b4` onto the
current product mainline. Subsequent domain migrations extend that initial set;
`toolchain.json` and `joint_module_roles.json` define the current inventory.
`joint_module_roles.json` records each selected source
blob, hash, entry profile and intended consumer. Existing historical source and
experiment records remain in Git history; their test results are not current
qualification results.

## Build contract

`toolchain.json` pins the exact Hepta compiler revision and the module inventory.
`codex_baseline` identifies the original Rust oracle revision, not the moving
product branch. Of the initial 44 modules, twenty-five use Core v8 and nineteen
use the v9 word memory extension. The v9 extension must remain available when updating the pin.
The supported native link target is currently Linux x86-64 GNU.

```sh
python3 hia/build.py --hepta-root /absolute/path/to/Hepta --output /absolute/path/outside/this/repository/native
```

The normal path builds three native compiler generations (B1, B2, B3), requires
identical compiler bytes, compiles every locked component, and writes namespaced
ELF objects, static archives and source-bound link records. `--seed-only` is an
explicit development mode and cannot satisfy the Cargo native link contract.

Each consumer enables `hia-native` and supplies `CODEX_HIA_NATIVE_LIB_DIR` pointing
to that exact build directory. The shared Cargo helper checks the source, compiler,
archive, target and ABI bindings before linking a captured artifact. It does not
silently use a different compiler or substitute a Rust implementation for a
failed native reply. Rust consumers retain host I/O, allocation and the remaining
product responsibilities during migration.

## Explicit native source producer

The build driver also accepts `--native-source-producer /absolute/selection.json`.
This option is mutually exclusive with `--seed-only` and fails on any selection,
cold-qualification, process, resource, framing or artifact mismatch. It does not
retry compilation with the ordinary loader.

The selection has exactly these fields; each SHA256 pins the bytes at its absolute
path before execution:

```json
{
  "schema": "codex.hia.native-source-selection.v1",
  "producer": {"path": "/absolute/hia-source-build", "sha256": "<64 lowercase hex>"},
  "manifest": {"path": "/absolute/producer-build.json", "sha256": "<64 lowercase hex>"},
  "cold_report": {"path": "/absolute/cold.json", "sha256": "<64 lowercase hex>"}
}
```

Use the official pinned Hepta `tools/build_hia_source_build.py` output and its
matching successful `tools/replay_hia_selfhost_cold.py` report. The repository
still rebuilds real B1/B2/B3, requires the locked fixed point, and checks the
producer's complete official source manifest against that cold qualification.
Core checking and the exact `selfhost_elf` header projection happen before the
native source CLI compiles the selected components. Closed HIAREL01 packages
cover every locked module and platform policy; every returned source and
object is checked. Missing or partial output cannot produce link receipts.

An inventory that exceeds either the 128-member or 64 MiB wire bound is
partitioned in its locked order into contiguous packages. Every package retains
those original bounds and the 1 MiB member bound. GNU startup uses the distinct
`codex.hia.native-source-producer-batches.v1` receipt; selected native ELF startup
uses `codex.hia.native-source-producer-batches.v2` and one captured HIA startup
image shared by all children. Selected HIA source layout also supports these
batches, with complete ordered layout emission and its own batch receipt.
Each producer receipt binds every original child receipt and complete
source/result package. Cargo and portable source preparation replay the ordered
union, current sources, staged objects and deterministic partition.

The driver exposes component outputs only after every child succeeds and the
aggregate passes its original 10-second child-CPU and 20-second cumulative wall
limits. All children share one wall deadline; the fixed per-child startup limits
remain unchanged. Native layout continues to require explicit native startup
selection. The Python host retains partitioning, cumulative budget admission,
custody and receipts; full native delivery and actual product consumers have
separate qualification gates.

With the default GNU archive and ELF naming backends, this mode writes `codex.hia.native-build.v2`,
a distinct `native-selfhost-source-bundle-v1` mode and v2 pure/FD link records.
Selecting the HIA archive backend below uses v3 receipts; selecting HIA ELF naming uses v5.
Selecting the independently admitted HIA shared linker uses v6 for either source producer.
Both preserve that same
truthful source compilation mode. The native
execution receipt binds the captured selection, official ELF and manifest, cold
report, complete input/output packages, executable actually run, and current
producer/budget/Cargo helper sources. Cargo checks these identities in addition
to its existing lock, B1/B2/B3, source, symbol, machine-text and archive checks.
Without any selection, the ordinary compiler and GNU archive/naming path keeps its
v1 representation. Every path binds the shared Cargo admission dependencies.

The original disposable-compiler limits remain effective: CPU 10 seconds,
address space 256 MiB, stack 8 MiB, regular-file writes 16 MiB, 32 descriptors,
zero core size, non-dumpable process, and 20 seconds wall time. The native batch
gets one such budget for the entire batch, a stricter aggregate limit than
starting a fresh budget per module. Per-member source/output and compiler
workspace remain 1 MiB. A fixed Linux x86-64 assembly entry adapter sets and
reads back the limits after exec, then transfers control to the original entry.
Its constants follow the pinned native observer; a pre-exec dumpability setting
alone would not survive an ordinary exec. The driver accepts only the qualified
producer's closed static ELF layout, retains its original bytes, records the
changed execution image separately, and runs sealed captured bytes with an
empty PATH. With native ELF naming selected, the HIA object emitter and
launcher extractor described below provide these exact startup bytes. The
unselected route retains the original GNU assembly path.

Remaining boundaries and the next concrete code work are:

| Boundary still in use | Next implementation and acceptance condition |
| --- | --- |
| Python config capture, opaque source transport and the unselected ELF wrapping path | Native ELF naming selects the HIA startup-object emitter, launcher extractor and producer entry packer described below. The explicit source-layout selector also moves package validation, headers and offsets into HIA. Migrate config capture and transport while retaining the existing post-exec limits and complete executable comparison. |
| GNU as for unselected adapter routes; GNU ld for B0 and unselected shared fixtures | Selected native naming emits the fixed FD-transfer, FD-sync and startup-budget objects. Selected HIA shared linking emits pure-object libraries and the two closed FD adapter/policy profiles, with whole bytes compared to independent GNU oracles. General linking and the remaining assembler routes require separate implementations and acceptance. |
| Python JSON evidence, source/cold custody and Cargo admission parsing | The explicit static-link receipt selector below emits the original bounded canonical text in HIA and binds it through Python/Cargo admission. Other receipt formats, actual process supervision and durable publication retain their existing owners. |
| CPython B0 and official cold replay; Rust Agentd runtime I/O | These remain real dependencies. Producer success does not establish a Python-free cold installer or an HIA-owned Agentd event loop, clock, readiness, UDS listener or durable database. |

## Explicit HIA archive backend

The same build and validation entries accept
`--native-archive /absolute/native_archive.selection.json`. The checked selection
is `hia/native_archive.selection.json`; a selected file must contain exactly the
same bytes. This selection is independent of `--native-source-producer`. Omitting
it retains the existing GNU `ar crsD` backend.

```sh
python3 hia/build.py \
  --hepta-root /absolute/path/to/Hepta \
  --output /absolute/path/outside/this/repository/native \
  --native-archive hia/native_archive.selection.json
```

Add `--native-source-producer /absolute/source-selection.json` to select the
native source CLI as well. `hia/validate.py` forwards both options independently
and records each selected path and hash. `--seed-only` cannot select HIA archives.
An invalid selection, compilation, archive call or receipt fails the build;
there is no selected-path retry through GNU ar.

After the actual locked B1/B2/B3 rebuild, the chosen native compiler freshly
compiles the frozen `experimental/native_archive/archive_emit.hepta` source as
the auxiliary `native_archive_kernel`. The auxiliary is outside the product
module inventory. Its compiler, source, contract, object, flat image and the
unchanged pinned official observer sources must match the checked selection.
When both selections are enabled, the source CLI batch includes this one
auxiliary alongside the locked product modules and platform policy.

The HIA kernel admits the closed ELF object profiles and emits the deterministic
GNU archive bytes: the big-endian symbol index, member offsets, fixed-width
headers, names, zero timestamp/uid/gid, file modes and padding. Pure archives
contain `hia.o`; the FD archive contains `adapter.o` then `policy.o`.
Every member byte is retained. The named shared ABI fixtures are then linked
from these archives with ordinary symbol-index extraction and an explicit
undefined entry symbol. GNU ar is absent from this selected production path.

Archive calls reuse the pinned `tools/hia_selfhost_child.py` through its original
`qualify_hia_selfhost.invoke` driver. Each call retains CPU 10 seconds, address
space 256 MiB, stack 8 MiB, regular-file writes 16 MiB, 32 descriptors, zero core
size, a non-dumpable process and 20 seconds wall time. The production call uses
zero workspace and a capacity of total object bytes plus 512; that capacity
must fit the original 1 MiB observer bound. The frozen standalone kernel's
larger two-object contract does not expand the production budget.

With GNU object naming, this path writes `codex.hia.native-build.v3` and v3 pure/FD link receipts.
Selecting HIA object naming uses v5 while preserving every archive binding.
`build_mode` continues to identify the actual ordinary or source-CLI compiler;
`archive_backend=native-hia-ar-v1` is a separate choice. Per-archive receipts
bind the exact member inputs, request packet, unchanged source observation,
full output buffer and untouched suffix, native result and original limits.
The backend receipt binds the completed inventory and each recipe hash.
Cargo admits those captured bytes and the selected kernel/observer identities
before its existing ELF, machine-text, archive-member and bootstrap gates
publish an archive into `OUT_DIR`. Existing v1/v2 rejection controls remain in
force; the v3 controls also reject rehashed false budgets, statuses or fallback
claims.

Python still performs Core checking, selection, framing, file I/O, process
supervision, source custody and JSON receipts. The original Python observer
loads the sealed HIA image and owns the syscall/FFI boundary; its use is recorded
as `runtime_python=true`. With only the archive backend selected, GNU
as/objcopy prepare the source producer's budget adapter, GNU objcopy names
product ELF symbols, and GNU ld links images. The naming and shared-link
selections below migrate their own bounded operations independently. This change does not establish a Python-free cold installation or
an HIA-owned Agentd main loop.

## Explicit HIA ELF naming backend

The actual build and validation entries accept
`--native-elf-naming /absolute/native_elf_naming.selection.json`.
The file must equal the checked `hia/native_elf_naming.selection.json` bytes.
This choice is independent of the source producer and archive backend, giving
eight combinations. It cannot be combined with `--seed-only`. Any selection,
kernel compilation, observer, normalization or receipt error fails the selected
build; there is no retry through GNU objcopy.

```sh
python3 hia/build.py \
  --hepta-root /absolute/path/to/Hepta \
  --output /absolute/path/outside/this/repository/native \
  --native-elf-naming hia/native_elf_naming.selection.json \
  --native-archive hia/native_archive.selection.json
```

The chosen ordinary or source-CLI compiler freshly compiles
`experimental/native_elf_naming/normalize.hepta` after the real locked B1/B2/B3
fixed point. Its source, contract, emitted object, flat image and the
unchanged official observer must match the explicit selection. The primary
naming and archive auxiliaries stay outside the product manifest; a selected
source CLI batch includes each of those selected auxiliaries exactly once.

Before that component producer starts, the actual B3 compiles six additional
auxiliaries through the ordinary native observer:
`experimental/native_elf_remainders/fd_rename.hepta`,
`experimental/native_elf_remainders/launcher_text.hepta`,
`experimental/native_producer_entry_packing/pack_entry_window.hepta`,
`experimental/native_fd_adapter/emit_adapter.hepta`,
`experimental/native_fd_adapter/emit_sync_adapter.hepta`, and
`experimental/native_budget_adapter/emit_adapter.hepta`.
This explicit `ordinary-native-auxiliary-bootstrap` phase prepares the launcher
extractor and entry packer before they can launch the source compiler. It is
required whenever native ELF naming is selected. These auxiliaries are outside
both the product manifest and the source CLI batch.

Each selected auxiliary executes the exact .text bytes from its freshly pinned
object as flat-x86-64. The naming, archive, FD and launcher calls use the
unchanged official observer; entry packing uses its separately pinned cumulative
observer and driver so all windows share one process and one deadline.
The independent object inspection requires f0 at the start of .text, no
undefined symbols and no external relocations. Python copies the section
unchanged; each selection pins its image hash as well as its original object.
Python and Cargo compare the captured image with the admitted object's text,
require the flat request format and record ld_invoked=false for the kernel.
They reject the old shared-kernel records instead of falling back. No GNU ld
output is a selected auxiliary identity, and no shared-linker selector is
required. The source, contract, compiler and object pins remain unchanged.

Archive selection/backend records are v2 and naming selection/backend records
are v3. Remainder selection, backend, kernel and emission records are v6;
the archive and primary naming kernel/emission records remain v2.
These versions describe the execution transport;
algorithm modes and top-level build/static-link schemas above stay unchanged.
The Python observer still owns loading, borrowed-buffer transport and FFI.
The original ABI and CPU/memory/stack/file/descriptor/core/wall limits remain
unchanged. Product shared linking remains independently selected; omitting the
shared selector retains GNU ld for products.

The primary HIA normalizer admits the closed ELF64 little-endian x86-64
relocatable profile, renames its unique global `f0` to the product symbol, and
emits the same bytes as GNU objcopy. Scalar entries additionally remove the
proved-empty `.rela.text` section. Machine text and symbol value/size remain
unchanged. It refuses extra symbols, imports, nonempty relocations,
noncanonical sections or padding, invalid names, overflow and trailing bytes.
It validates the full input and capacity before changing output.

The primary request is four little-endian u64 words (version 1, object
profile, object length, name length), then the name and original object.
Its input and output capacity remain bounded by the original 1 MiB observer
limit; capacity is the request length and workspace is empty.
`native-elf-naming-budget` remains a common stage in every consumer mode,
including maximum-input and actual scalar GNU oracle comparisons.

The FD-transfer object emitter constructs the original nine-section object; the FD
naming auxiliary admits that exact object and renames both
declared symbols and preserves every instruction and the real PC-relative
relocation target, type and addend. The FD-sync emitter constructs the original
944-byte object, including both synchronization symbols and their machine code.
The startup-budget emitter constructs the
original 960-byte object, preserving all 244 startup instruction bytes and its
zero entry placeholder. All three object emitters accept only the 16-byte version-1
request with a zero reserved word. The launcher auxiliary admits its exact
eight-section object and copies its 244-byte `.text`. These kernels check all fixed
metadata before writing, preserve unused output bytes and require empty
workspace. Their production capacity is the expected output size plus a
23-byte untouched suffix. A changed assembler profile fails closed.

Selected builds write `codex.hia.native-build.v5` and v5 pure/FD static-link
records. The compile mode remains truthful;
`object_naming=native-hia-elf-name-v2` and the archive backend remain independent
choices. Primary and remainder selections bind pinned source, contract,
object, flat image and observer identities. Auxiliary compilation evidence binds
this build's actual B3, the full 1 MiB output and workspace, requests, returned
buffers and guards. Operation evidence binds the complete input/output roles,
actual observer results and original CPU, memory, stack, file, descriptor,
core and wall limits. Cargo and Python admission also prove that the admitted
launcher bytes are the startup code in the actual execution ELF. Source CLI
receipts use v6 for selected object emission, extraction and entry packing; unselected source
CLI receipts remain v2. Existing build rejection controls remain active.

`native-elf-remainders-budget` is an additional common validation stage in
all/default/native modes when naming is selected. It compares the FD and
launcher kernels with fresh independent GNU oracles, witnesses the actual live
observer's six soft/hard resource limits, and rejects short, invalid and over-budget inputs.
For source CLI builds it runs the actual sealed execution image again with
empty PATH, queries its live limits while it awaits stdin and compares the
complete resulting package. The official observer and fixed assembly adapter
retain nondumpability. The source-bound observer receipts and recorded actual
prctl trace provide that evidence; pointer-only strace lines are not treated
as decoded resource values.

All three admitted objcopy transformations have left this selected production
path, including scalar normalization, FD dual-symbol naming and launcher text
extraction. The source producer and archive choices remain independently
selectable. Python owns Core checking, file I/O, process supervision and JSON
custody receipts. Package framing uses the explicit HIA source-layout selector
below or the retained Python path when that selector is omitted. Python observers
own loading and the FFI boundary. HIA emits the FD-transfer, FD-sync and startup-budget
adapter objects on the selected path. The retained
assembly sources remain independent reference inputs; their full object bytes
are checked with fresh GNU oracles. The separately selected shared linker
determines whether pure product images use HIA or GNU ld. Unselected routes
and the unchanged upstream bootstrap keep their declared GNU dependencies.

With native source compilation and native ELF naming both selected, HIA entry
packing is already connected through `NativeElfRemainders.pack` and
`native_producer_budget.wrap`. The kernel admits the original closed
176-byte, two-program-header ELF profile, aligns the launcher to 16 bytes,
inserts the original-entry continuation and updates the entry and load-segment
file/memory sizes. It emits bounded ordered windows with unchanged output tails.
The complete operation uses one child, a 10-second CPU limit and one cumulative
20-second deadline; the limits are not restarted for individual windows.

The host retains the original early header check, immutable source and launcher
capture, complete ordered coverage checks, file I/O, evidence and memfd sealing.
The unselected path retains its Python packing implementation. Current build
admission binds the selected kernel, original and emitted images, window records,
observer identities and complete output before execution. The remainder budget
gate also replays the actual sealed producer with its original live resource
limits. These checks accompany the independent component and original wrapping
oracles; component fixtures alone do not qualify an integrated product.

The remaining migrations include config capture, opaque source transport,
other receipt formats, upstream bootstrap assembly, general linking and
the default CLI/cold installer. The source-layout selector below owns the
selected package framing. Agentd's event loop and durable writers retain their
existing owners.

## Explicit HIA pure-object and closed FD shared linker

Build and validation accept
`--native-elf-shared /absolute/native_elf_shared.selection.json`.
The bytes must exactly equal `hia/native_elf_shared.selection.json`.
Source compilation, archive generation, symbol naming and shared linking remain
four independent selections. An invalid selection or failed native call aborts
the selected build; it never invokes GNU ld as a fallback.

```sh
python3 -B hia/build.py --hepta-root /absolute/locked-hepta --output /absolute/new-build \
  --native-elf-shared hia/native_elf_shared.selection.json \
  --native-archive hia/native_archive.selection.json \
  --native-elf-naming hia/native_elf_naming.selection.json
```

The production kernel is
`experimental/native_elf_shared_stream/link_shared_stream.hepta`.
It is auxiliary source owned by **hepta-private-ci**. The original pure profile
was frozen at task Git commit `0509ea45e8a1f13edf43ec715aa3d671ddea5204`.
The current selection separately anchors the source commit containing the closed
FD extension and its exact source, contract, object, image and observer hashes. The compiler
checkout remains the unchanged locked Hepta revision. This source is not
inserted into that checkout or represented as upstream compiler source.
Each build compiles it through the actual locked B3; a selected native source
CLI compiles the same auxiliary in its complete source package. The auxiliary
does not add a product module or a product Cargo link.

For each admitted pure product, the HIA kernel owns the entire ELF64 x86-64
ET_REL admission and ET_DYN emission, including program/section tables, GNU hash,
dynamic symbols, strings and flags. It implements the observed closed GNU
command `ld -m elf_x86_64 -shared -z defs -z noexecstack -z relro -z now --build-id=none --hash-style=gnu`.
Raw `f0` and namespaced objects are handled independently; scalar empty
relocation normalization remains in the existing naming route. Named shared
output is bound to the actual selected archive member. With native archives,
its completed archive recipe is also required before the shared call.

The FD profile transports a fixed `HIAFDL01` header and unchanged object bytes.
A raw packet contains one canonical policy; a named packet contains the existing
fd_transfer or fd_sync adapter followed by its matching policy. HIA validates
the entire section and symbol layout, one internal `R_X86_64_PLT32` call with
addend -4, all extents and padding, then aligns text, resolves that call and
emits every ET_DYN byte. It rejects unknown imports, duplicate or extra exports,
unsupported sections and relocations before writing output. This interface does
not accept general multiobject linking.

FD output retains the explicit GNU `--hash-style=both` layout. Named output
exports only the adapter, keeps the policy local, and retains `-Bsymbolic`,
RELRO, NOW and the non-executable stack. Raw policy output uses the same hash
profile without `-Bsymbolic`. The ordinary pure profile remains GNU-only.
The host frames exact input bytes without parsing, relocating or emitting ELF.

Every borrowed source, output and workspace buffer is still at most 1 MiB.
An original raw object may fill 1 MiB; GNU naming may grow the full artifact
slightly, and the complete shared library may exceed 1 MiB. The source suffix
is therefore transported in at most 1,024 immutable workspace bytes. Output is
emitted in at most two bounded windows with checked total size and offsets.
The derived full-artifact ceiling is 2 MiB, not a larger borrowed buffer.
Legacy naming remains bounded by the actual filesystem filename domain;
the independently selected HIA naming backend retains its own narrower symbol
contract.

One restricted observer process executes the complete operation. CPU 10 s,
address space 256 MiB, stack 8 MiB, file writes 16 MiB, 32 descriptors, zero
core size and nondumpability apply once for all windows. A cumulative 20 s
deadline starts before host custody reads and is checked after completion;
segments cannot reset it. A refused or truncated operation may retain
`output.partial.bin` as failure evidence but cannot publish a complete
library or successful emission receipt. Official cold replay, bootstrap and
source-CLI budgets are unchanged.

Selected builds use `codex.hia.native-build.v6` and v6 pure/FD static-link
records. They retain the independently recorded compile, archive and naming
modes. The shared backend receipt binds repository-owned source, the actual
compiler and auxiliary object, the captured runtime observer, exact process
limits, every request/window and the complete output. Python and the common
Rust admission helper recheck that custody. Pure and FD calls have separate
recipe schemas, bound to the same selected HIA kernel and complete stream
custody. FD recipes bind the actual adapter and policy objects, their exact
two-member archive, the input packet and both raw/namespaced outputs. The backend
inventory includes the admitted pure products followed by the two locked FD
components. A selected FD route does not execute or claim a GNU ld command.

`native-elf-shared-budget` is a common stage in all/default/native modes
when selected. It exercises the actual selected kernel with maximal raw and
long-name objects, two-window outputs, fresh independent GNU expected bytes,
real dynamic loading/calls and invalid-input refusal. Its FD cases additionally
exercise the actual two-object products, maximum packets and unsupported
sections, symbols and relocations. Refusal must produce no usable shared ELF.
The original build admission tests additionally rehash damaged process, budget,
window, source, packet and archive records and require rejection. Matrix aggregation requires both
consumer modes to use the same canonical shared selection and binds that gate
to the actual v6 build. The common Bazel build-helper group includes the new
Rust helper at compile time as well as the builder's runtime inputs.

The selected pure and closed FD shared paths no longer execute GNU ld. B0
seed creation remains an explicit GNU linking boundary. With native ELF naming
selected, HIA emits the fd_sync adapter; unselected adapter routes retain GNU as.
General ELF/multiobject linkage remains unsupported. Python
still owns selection/custody,
bounded input/output transport, process supervision and JSON receipts. It also
copies the already admitted auxiliary object's text unchanged into a flat
image; it does not emit shared ELF bytes. The restricted observer still uses
Python/ctypes for loading and calling that flat HIA image. The upstream bootstrap, the unselected assembler routes and the default
CLI/cold installer remain independent host boundaries.

## Explicit HIA source-package layout

Build and validation accept
`--native-source-layout /absolute/native_source_layout.selection.json`.
The selected file must equal `hia/native_source_layout.selection.json` exactly.
This option requires both the explicit native source producer and native ELF
naming. Archive and shared-link selection remain independent.

```sh
python3 -B hia/build.py \
  --hepta-root /absolute/locked-hepta \
  --output /absolute/new-build \
  --native-source-producer /absolute/source-selection.json \
  --native-elf-naming hia/native_elf_naming.selection.json \
  --native-source-layout hia/native_source_layout.selection.json
```

The auxiliary `experimental/native_source_package_layout/layout.hepta` owns
metadata validation, original error precedence, ordered member names, wire
headers and source offsets. It admits 1 to 128 members, at most 1 MiB per source
and at most 64 MiB for the complete package. These package bounds do not enlarge
the 1 MiB borrowed input/output buffers. Python captures the original object
types and opaque source bytes, allocates the bounded package, and copies those
bytes into the admitted ranges.

Each build first compiles the layout kernel with its actual locked B3 and checks
the exact object and flat image. The complete source-CLI batch then compiles that
same auxiliary and must reproduce the bootstrap object byte for byte. The
auxiliary remains separate from the product module inventory.

The selected kernel uses the unchanged pinned observer and its original limits:
10 seconds CPU, 256 MiB address space, 8 MiB stack, 16 MiB file writes, 32
descriptors, no core dumps, nondumpability and a 20-second wall deadline. The
layout call uses no workspace. Selection, observer, extent or source-custody
failure rejects the build.

The unified validator includes `native-source-layout-abi` when this path is
selected. Its 563 raw ABI cases retain the independent original package oracle,
including error ordering and complete ordered package bytes. Python and Cargo
admission also reject coherently rehashed invalid source-layout records. Each
consumer mode binds the actual selector, build, image and ABI result.

The unselected route keeps its original package implementation. Python still
owns configuration capture, opaque-byte transport, process supervision and JSON
receipts; source layout alone does not replace the cold installer or the product
state owners.

## Explicit HIA static-link receipt emission

Build and validation accept
`--native-link-receipt /absolute/native_link_receipt.selection.json`.
The selected file must equal `hia/native_link_receipt.selection.json` exactly.
The selector is independent of the source producer, archive, naming, shared-link
and source-layout selections. It requires the original native B1/B2/B3 build;
seed-only builds reject it.

```sh
python3 -B hia/build.py \
  --hepta-root /absolute/locked-hepta \
  --output /absolute/new-build \
  --native-link-receipt hia/native_link_receipt.selection.json
```

The auxiliary `experimental/native_link_receipt/emit.hepta` validates and emits
the original ordered `codex.hia.static-link.v1` through `v6` text. The existing
field names, order, source/object/archive identities and final LF stay intact.
Python captures the already selected fields; the HIA kernel validates the
bounded field frame and writes the actual receipt bytes. The unselected path
keeps its existing writer. A selected failure rejects the build without a host
emission fallback.

The frame has a 32-byte header, 17 to 64 unique fields, keys of 1 to 64 bytes and
values of 1 to 1024 bytes. Input and output extents are at most 65536 bytes, and
workspace is exactly zero. The kernel validates the complete frame before
checking output capacity or writing output. Rejections preserve the complete
output buffer; successful calls preserve the unused output tail.

Each selected build compiles the auxiliary with its actual locked B3 and checks
the exact object and unchanged flat text image. A selected source producer
compiles it in the same complete source batch. The auxiliary is separate from
the product module inventory. Calls retain the original observer's 10-second
CPU, 20-second wall, 256 MiB address-space and 8 MiB stack limits, with the
original file, descriptor, core-dump and nondumpability restrictions.

The build retains the field frame, observer request and result, complete output
buffer, per-module emission record and canonical binding to the original build
report. Python and Cargo admission recheck these inputs and all original link
fields. The unified validator adds `native-link-receipt-abi` for the selected
path, and matrix admission requires its complete locked-module inventory and
resource/refusal results. The existing Cargo receipt test also exercises
coherently rehashed invalid emission evidence.

This selector owns static-link text emission. Configuration capture, observer
supervision, JSON evidence, file I/O, durable publication, FD receipt formats,
upstream bootstrap and the default cold installer retain their existing owners.
Its records do not claim whole-product qualification.

## Validation and migration

Use the current compiler and current consumer tests to qualify a new tree. The
Python ABI programs under `tests/` support independent native execution and
source-bound original Rust oracles. Some historical-oracle drivers additionally
need their explicitly recorded old Git objects and dependencies. They must not
be counted as current-product acceptance merely because their source is present.

Run affected Rust packages through `just test -p <package>` for both feature
selections. The full release, stateful owners, durable recovery, platform matrix,
installation and legacy retirement remain separate acceptance requirements.
Five components (`utf8_boundaries`, `uuid_matches`, `template_parser`,
`ndu_fixed`, `memory_cell_q12`) are retained only for comparison; their successors
own the intended product paths. `memory_cell_q12_dot` replaces `memory_cell_q12`.
NDU production multiplication uses `types_fixed` operation 6;
the independent historical `ndu_fixed` oracle remains part of validation.

The canonical product architecture, domain ownership and development process
remain in `docs/DEVELOPMENT.md` and its existing registries.

The unified validator checks each registered consumer's complete Cargo feature
route to its native link owner. An upper consumer declares its intermediate
packages with `via`; each edge must resolve to the recorded package path and
forward `hia-native`. The final optional bridge must enable the specific module.
A transitive dependency without that feature route does not qualify a consumer.

Linux runtime tests include the existing ignored directory-fsync failure cases.
The validator builds the SHA-bound fixture retained at
`qualification/cell-split-combined-20261209/directory_fsync_fault.c`, verifies its
nine marker-scoped filesystem behaviors, and supplies it only to
`codex-hepta-runtime` test invocations. This source remains an active test input.
Other owners receive no inherited `LD_PRELOAD`; a missing or failed fixture blocks
runtime qualification while independent owner tests continue.


## Descriptor platform component

Pure HIA modules retain their one-member static archives and zero-import object
checks. `platform_components` is a separate inventory for an explicitly bounded
platform adapter. The FD profile contains exactly `adapter.o` and `policy.o`;
the adapter has one internal call to the HIA policy and supplies the read/write
syscall boundary. Both objects, that relocation, source inputs, compiler
generations and captured archive bytes are checked before linking. The ordinary
pure-module helper does not include or admit this platform profile.

The HIA policy owns exact-transfer progress, short transfers, EINTR, EOF,
backpressure, cancellation and explicit resume. The synchronous Rust bridge
keeps the original File and buffer alive, passes the descriptor through unchanged,
and returns errors without a Rust write fallback. The exec-server no-follow
consumer retains path resolution, open flags, regular-file checks, truncation,
scheduling and File ownership. A successful prefix can remain after an error.
This component provides no open, close, seek, fsync or crash recovery.

The unified gate records pure-module and platform-component counts separately,
resolves actual consumer feature routes for both, and runs the FD archive
admission and real syscall tests. The descriptor tests include independent
states, exact offsets and bytes, nonblocking pipes, terminal states, and a
statically linked process under actual kernel EINTR injection. A component build
alone does not qualify its consumer or the forty product domains.

## Durable synchronization consumers

The separate `fd_sync` platform component owns the `fsync` syscall result and
EINTR retry on the admitted Linux x86-64 GNU native target. Consumer crates
select `codex_utils_hia_native::fd_sync::sync_all` through `hia-native`; the
existing default feature path continues to use `File::sync_all`.

| Consumer | Synchronization boundary |
| --- | --- |
| Supervisor | Restart and handoff journals, leases, signed-intent and release publication, and authority bundles |
| Inference control | Encoded records and authorized parent-directory creation |
| Learning Ledger | Initialization, append, seal, recovery, witness and run-start journals, and recovery nonce reservation |
| Learning Artifacts | Payload publication, definition and state snapshots, publication history, and orphan cleanup |
| Prompt Registry | Metadata publication, payload extents, and recovery of unselected tails |
| NDU | Projection journal temporary files and post-rename parent-directory acknowledgement |
| ControlPlane | Runtime decisions, planner append/recovery/compaction, and scope-lane WAL initialization/append/truncation |
| Memory | Active-database pointer publication and checkpointed recovery candidate file/directory acknowledgements |

The Rust owners retain descriptor lifetime, locks, serialization, publication
ordering, rename, poison state and recovery. A native synchronization failure
returns to the same existing failure boundary. Each owner preserves its existing
precommit error behavior and post-rename indeterminate or poisoned states until
recovery. The original owner tests and
failure fixtures remain active in both feature modes. The consumer registry
records these specific routes independently from whole-domain migration status.

## Cognitive revision domain

The `cognitive_revision` module owns complete draft validation and the pure
revision decision after the existing row query, decode and authorization checks.
The memory owner keeps SQLite transactions, source staging, CAS updates, commits,
leases and recovery. An inconsistent native reply is a distinct boundary error;
it cannot invoke the store-corruption recovery path or release an active owner.

Memory qualification admits its actual compiled inventory before either feature
mode executes. All 313 original test identities must remain present. It executes
every ordinary test and all seven original manual qualification parents, including
the unchanged 1,000-operation reopen and process-replay workloads. Three exact
child helpers run only through their source-bound parents and are reported
separately from passed tests. Additional ordinary tests are included automatically.
The seven parents use a 30-minute qualification watchdog in a memory-only external
nextest configuration; their original child deadlines and product latency checks
remain in force. Both modes run serially with retries disabled and retain their
actual JUnit cases, compiled selection, and bootstrap crash evidence.

## Timestamp construction

The `timestamp_validation` module owns the range and leap-second decision used
by `Timestamp::from_timestamp` when the `hia-native` feature is enabled. It
accepts a 32-byte request and produces a 48-byte reply, including an exact echo
of the requested seconds and nanoseconds. Malformed requests, invalid workspace
extents and short output buffers leave the output unchanged. The Rust boundary
admits the result before constructing the existing Timestamp type.

The constructor gate compares 8,112 inputs against the complete unchanged Time
crate retained from its original revision. It runs original, current default
and current native sources in checked and optimized configurations, compares
complete result frames and textual Timestamp observations, and exercises both
native exports with malformed, guarded, short-buffer and concurrent calls.
The constructor, deadline, cache and metadata-lookup source projections compose
without replacing or editing their frozen original files. Calendar formatting,
parsing, local-zone handling and the surrounding Time owner remain separately
tracked migration work.

## Operations claim decisions

The `operations_claim_transition` module owns five pure decisions used by the
existing `claim_operation` and `claim_next` paths: exact-claim eligibility,
owner-generation selection, attempt-limit and increment checks, full-width
counter increments, and signed lease deadlines. Each decision runs at the
original observation point. The operations owner retains SQLite transactions,
row selection and decoding, clock-frontier checks, authorization, quarantine,
signed SQL bindings, commits, and crash recovery.

The two claim paths retain their distinct generation rules. Exact claims compare
the ledger and outbox generations; next claims advance the selected outbox
generation. The host still checks the durable clock before selecting an exact
candidate, including when the requested operation is absent or the stored row is
malformed. Native evaluation must preserve these error priorities and transaction
outcomes.

The borrowed-buffer protocol uses a 64-byte request and an 80-byte reply. Reply
admission binds the schema, decision kind, all five request words, reserved
bytes, and the decision-specific status shape before the owner uses a result.
A rejected native reply is a boundary error and cannot invoke a Rust decision
fallback.

The raw ABI gate uses the source revision, tree, dependency manifest, and
`Cargo.lock` recorded by the original-claim fixture. Supply that checkout with
`hia/validate.py --operations-original-workspace /absolute/path/to/original`;
the validator verifies its identity before building the reference implementation.
The current consumer lock remains a separate input. The current operations
package and its SQLite boundary cases must also pass through `just test` in
both default and `hia-native` modes; an ABI comparison alone does not qualify
the durable store.

## Memory retrieval rank fusion

The `cognitive_retrieval_rank` component consumes the seven existing owner
channel lists after their unchanged SQLite queries. It deduplicates each channel
before assigning ranks, sums the original integer `1_000_000 / (60 + rank)`
contributions, and orders by descending total followed by the original
`MemoryKey` order. The host maps keys to indices in exactly that string/revision
order and admits the returned permutation, bounds and score/rank consistency.

Each current channel produces at most 32 raw entries: FTS and recency queries use
their existing SQL limit, while graph and typed-relation generators stop at the
same bound. A producer exceeding that bound fails at the native boundary; raw
lists are not truncated before deduplication. The maximum union is 224 keys.
An all-empty set is valid. Native failure never invokes the Rust ranking path.

The borrowed ABI has a 72-byte source header containing version, key count and
seven channel lengths, followed by key indices. Output contains a 16-byte header
and an 80-byte row per key: index, score, channel mask and seven ranks. Scratch
space is 80 bytes per key and belongs only to the call. Invalid frames and short
buffers leave output unchanged; scratch may change while detecting an unused
declared key. No mutable store state crosses this boundary.

The registered raw ABI gate compiles the unchanged original rank function and
sort statements from the Git-blob-bound fixtures. It checks empty, duplicate,
overlap, tie, maximum-size, malformed and concurrent calls. Current owner tests
also compare full rank results using multibyte identifiers and revision ties,
exercise malformed replies, and retain the original SQLite retrieval and
revalidation suite in both feature modes. Complete build and consumer admission
remain required for the current tree.

## Supervisor restart calculations

The restart claim follows the retained `0fc06cae1e521eb71c55a3556e6d2ccfa4b9721a`
owner: a pending restart keeps its original window and attempt after expiry.
The canonical journal already rejects a pending zero attempt or eligibility before
its window; the native calculator now enforces the same state bounds.

The `supervisor_restart` module computes the pure claim decision at the existing
journal observation point and the exact exponential backoff. The supervisor
continues to own clock reads, journal decoding, publication and recovery. Pending
claims reuse their persisted attempt and remaining delay before backoff is
recomputed; invalid bounds and clock rollback retain their original error order.
The backoff preserves the complete `Duration` range, nanosecond carry, the shift
cap, and checked overflow behavior.

Its borrowed-buffer ABI uses an 88-byte request and a 120-byte reply. The Rust
consumer admits the exact schema, step, request echo, reserved word and status
shape before using a reply. Invalid input, insufficient output capacity and a
nonempty workspace leave buffers unchanged. A native boundary error is returned
to the caller without a Rust calculation fallback.

The raw gate compiles the unmodified calculation blocks from the retained Rust
fixture, whose source revision, blob and hashes are recorded beside it. The
unified validator supplies its selected Rust compiler explicitly. Consumer tests
must additionally cover the real journal bytes, reopen behavior and original
process recovery cases in both default and `hia-native` modes.

## Automation interval calculations

The `automation_interval_math` module computes the existing fixed-interval
baseline, first-after and latest-not-after timestamps, and the initial capped
catch-up count. Agentd reaches these decisions through its actual scheduler and
completion paths. Each calculation stays at the original point in
`advance_schedule`; the owner retains policy reads, calendar/DST handling,
transaction ordering, SQL writes, signed database conversions and recovery.

The borrowed-buffer ABI uses a 64-byte request and an 80-byte reply. Calculations
preserve the complete unsigned 64-bit range, checked arithmetic failures and
the original private helper behavior for zero divisors. Reply admission binds
the operation, every input word and the status shape. A malformed native reply
returns the existing `Corrupt` error without a Rust calculation fallback.

The raw ABI gate compiles the exact original Rust expressions from fixed source
fixtures and checks both native entry symbols, boundary inputs, refusal behavior
and concurrent calls. The current Automation package must also pass its complete
default and `hia-native` suites, including the scheduler tests that reopen the
store between missed-run admissions. These checks qualify the calculation and
its current consumers; persistent ownership remains in the existing Rust store.

## Explicit GNU hash profile

The pure legacy shared links and independent GNU oracles select
--hash-style=gnu. The HIA emitter implements that closed GNU-only layout.
This preserves the frozen GNU 2.46 profile when a distribution configures its
linker to emit both SysV and GNU hash tables by default. Whole-file equality
remains required; no section is stripped or ignored during comparison.

The compiler's B0 seed, auxiliary bootstrap and platform FD paths remain
separate boundaries. This change does not modify the locked compiler checkout
or claim that every GNU version has been qualified.
