# Experimental HIA deterministic archive stage

This directory removes GNU ar from two existing archive-construction profiles.
The actual ELF admission, symbol extraction, GNU symbol index, decimal member
headers, padding and object copies run in archive_emit.hepta. The source is
compiled by the qualified ef784 native source producer, with the existing
resource-budget startup adapter. There is no ar fallback in either production
entry below.

This is an isolated archive-stage candidate. It does not change toolchain.json,
the locked component inventory, existing product HIA kernels, or the default
build path. It does not claim that the CLI, installer, full build host or Agentd
host has exited Python/Rust. The kernel is an additional experimental component,
not an extra product module counted in the locked inventory.

## Exact boundary

| Owner | Work |
| --- | --- |
| New HIA kernel | ELF shape and bounds, symbol checks/names, archive index and offsets, big-endian index words, ASCII decimal fields, headers, NUL/newline padding, exact copies |
| archive_stage.py | Hash selection, sealed memfd and ctypes loading, 32-byte framing, reads, no-replace file publication and JSON receipts |
| rebuild_archives.py | Capture/hash-check qualified objects, call HIA, GNU ld ordinary index extraction and linking, compare bytes, distinct archive-stage receipt |
| build_kernel.py | Python Core admission/orchestration; existing GNU as/objcopy startup adapter; native HIA compilation; GNU ld linking |
| Original build | Historical B0/B1/B2/B3 and ELF namespacing, reused as input evidence rather than claimed as newly rerun |
| Validation only | GNU ar crsD and GNU objcopy as independent oracles/fixtures |

The two profiles are:

- pure: one hia.o member, exporting one codex_hia_ name.
- fd: adapter.o followed by policy.o, exporting either codex_hia_fd_transfer /
  codex_hia_fd_transfer_policy_v1 or codex_hia_fd_sync /
  codex_hia_fd_sync_policy_v1 in that order. The adapter's sole undefined
  symbol must match its paired hidden policy import; mixed pairs are rejected.

The production bridge contains no subprocess call. The rebuild entry invokes
only its recorded GNU ld command. It uses --undefined to force normal index
lookup, without --whole-archive, so linking checks actual member extraction.

## Borrowed-buffer protocol

The public f0 signature is (readbuf, mutbuf, mutbuf) -> u32, represented by the
existing six-argument SysV borrowed-buffer ABI. Caller-owned source, output and
workspace regions must be disjoint. Workspace length must be zero.

The source begins with four little-endian u64 words: version 1, profile 1 or 2,
first object byte count, second object byte count (0 for pure). Raw objects
follow. No host-provided symbol list, ELF offsets, headers or index is accepted.

Objects contain 64..1,048,576 bytes. Total source length must match exactly and
is at most 2,097,184 bytes. Output is bounded by the profiles to 2,097,406 bytes;
the bridge allocates 2,097,664 bytes. No global toolchain buffer limit changes.

Admission covers the observed ELF64 little-endian x86-64 relocatable shapes:
six sections/three symbols for pure or policy, nine sections/three symbols for
the FD adapter. Header, section-name/type topology, section-name strings,
symbol-table placement/link/count, null entries, global function binding,
text-relative function extent and the hidden FD import are checked. All
interpreted ranges are bounded before access. This is not a general ELF
archiver or a replacement for the existing full Cargo ELF gate.

Pure export names contain 11..127 bytes, begin with codex_hia_, and use only
lowercase ASCII letters, digits and underscores. FD names are exact. An opaque
trailing object payload is permitted within the cap and copied exactly.

Success returns the exact archive length. 0xffffffff rejects malformed input,
unsupported shapes, nonempty workspace or invalid extents. 0xfffffffe reports
insufficient capacity after input admission. All validation and capacity checks
finish before the first output write. Rejection leaves all output/workspace
bytes unchanged; success writes only the returned extent. The host rejects
nonzero high 32 bits from the native wrapper rather than truncating ABI errors.

The emitted format is the current deterministic GNU short-member profile:
8-byte magic, one "/" index with big-endian u32 count/offsets and NUL names
padded internally to even size, 60-byte ASCII headers, zero time/uid/gid,
index mode 0, member mode 644, and newline padding for odd object sizes.
GNU long-name tables and 64-bit archive indexes are outside this contract.

## Run the actual entries

Use a clean ef784f65c50bcc3c72ffffbb715caadcf0f96b44 checkout, a qualified B3
image with SHA256 8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a,
and explicit producer/manifest/cold selection accepted by the existing helper.
All output directories must be fresh and outside the repo.

~~~sh
python3 -B hia/experimental/native_archive/build_kernel.py \
  --hepta-root "$ARCHIVE_HEPTA_PIN" \
  --compiler "$ARCHIVE_INPUT_BUILD/bootstrap/B3.image.bin" \
  --producer-selection "$ARCHIVE_INPUT_BUILD/native-producer/selection.json" \
  --output "$ARCHIVE_KERNEL_OUTPUT"

python3 -B hia/experimental/native_archive/rebuild_archives.py \
  --kernel-build "$ARCHIVE_KERNEL_OUTPUT/kernel-build.json" \
  --kernel-build-sha256 "$ARCHIVE_KERNEL_RECEIPT_SHA256" \
  --input-build "$ARCHIVE_INPUT_BUILD/build.json" \
  --input-build-sha256 "$ARCHIVE_INPUT_RECEIPT_SHA256" \
  --output "$ARCHIVE_STAGE_OUTPUT"
~~~

Receipt hashes are explicit selections. The rebuild entry writes archive-build.json
with its own schema and truthful ownership; it never fabricates a new native-build
receipt. It captures and rechecks input artifacts. Generated archives/libraries
must match the selected original bytes or fail. Individual files use no-replace
publication. An archive/receipt pair is not a filesystem transaction; publication
remains a host boundary.

The lower-level archive_stage.py accepts --profile pure --object hia.o or
--profile fd --object adapter.o --object policy.o, plus kernel receipt path/hash,
--output and --receipt.

## Independent validation

validate_archive.py uses GNU ar only as an independent test oracle. Controls
cover source/output/workspace guards, complete small-object truncation sweeps,
targeted FD policy truncations, header/section extents, u64 overflow values,
symbols/names, exact/short capacity, odd tails and both maximum object sizes.

validate_bridge.py observes the production bridge with PATH empty and strace.
Valid pure/FD cases and rejected late objects, occupied outputs, wrong hashes,
modified libraries, wrong source binding and obsolete receipt schemas must
show only the initial Python exec, without child executables.

~~~sh
python3 -B hia/experimental/native_archive/validate_archive.py \
  --kernel-build "$ARCHIVE_KERNEL_OUTPUT/kernel-build.json" \
  --kernel-build-sha256 "$ARCHIVE_KERNEL_RECEIPT_SHA256" \
  --reference "$ARCHIVE_INPUT_BUILD" --output "$ARCHIVE_ORACLE_OUTPUT"

python3 -B hia/experimental/native_archive/validate_bridge.py \
  --kernel-build "$ARCHIVE_KERNEL_OUTPUT/kernel-build.json" \
  --kernel-build-sha256 "$ARCHIVE_KERNEL_RECEIPT_SHA256" \
  --reference "$ARCHIVE_INPUT_BUILD" --output "$ARCHIVE_BRIDGE_OUTPUT"
~~~

The isolated 264f qualification used 77 pure modules plus FD: 78 original
archives, 89 fresh GNU ar comparisons, 3,120 kernel ABI calls and 8 observed
bridge processes. Rebuilding all archives and 78 ordinary index-based GNU ld
links produced 156 byte-identical outputs.

Unmodified original consumer gates passed against these outputs: Seek's
2,327 valid + 86 invalid cases and 135 boundary calls; Token's 74,552 calls
including full-width results, concurrency and 16 isolated traps; FD's 127 calls
including real files/pipes and ordinary static archive links with actual EINTR.
The test view retains its historical build receipt byte-for-byte and has a
separate ARCHIVE_REBUILD_PROVENANCE.json recording the replacement by newly
generated identical artifacts. It is not claimed as a new full bootstrap.

## Concrete remaining work

1. Integrate an explicit archive-backend selection into the main pure/FD builders.
   Bind this HIA source, compiler/producer receipt, executed library, bridge and
   archive-stage receipt into the real build receipt and Cargo admission. Keep
   B1/B2/B3 and budget gates, and fail without ar fallback. This experiment
   intentionally leaves the separately frozen builder/validator delivery alone.
2. Implement HIA ELF namespacing next: preserve .text, rename f0, rebuild .strtab
   and affected offsets, and apply the already-proven scalar empty .rela.text
   normalization. FD adapter renames require a separate exact profile. GNU
   objcopy remains an independent oracle, not the new production implementation.
3. Move request framing, canonical receipt bytes and durable publication into
   a native HIA entry with explicit IO ownership. The Python FFI/receipt bridge
   and GNU ld remain registered transitional boundaries; completing archive
   algorithms does not remove them.
