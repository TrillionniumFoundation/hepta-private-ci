# HIA assembly, canonical Core and source locations

The optional `canonicalize_assembly(source, source_name="input.hepta",
include_provenance=True)` API returns complete original/canonical parser-map
pairs under `hepta.hia.assembly-normalization-provenance.v1`. It preserves exact
Core bytes and follows the installed parser/renderer selection. It does not
infer ownership, grant execution or substitute a source map for Core admission.
Selected native position producers use the explicitly declared
`hepta.hia.assembly-position-record.v2` protocol described in
`HIA_ASSEMBLY_CORE_NATIVE.md`; the default migration fields remain unchanged.

## Explicit v2 authoring

The public frontend accepts explicit hia-asm.v1 and hia-asm.v2 for primitive
Core v6/v7/v8/v9. Rendering always produces canonical v1 text and rechecks exact
canonical Core byte equality. The v1 grammar keeps its existing meaning.

The v2 header enables hash comments outside JSON strings, entry-block parameter
copying with (*), typed constant literals (three:u8 = const 3), and typed direct
calls (result:u8 = call helper(x)). Only the explicitly named entry block may
copy parameters. Types, overflow modes, ownership changes, release operations,
effects and returned-loan origins remain explicit. Original and expanded text
both obey the existing finite byte and line limits.

These conveniences use the hosted frontend. The native selfhost compiler
continues to receive canonical v1 text after public admission.

## Exact source maps and migration

assemble_program_with_map returns admitted Core plus an independent source map
binding original UTF-8 bytes and canonical Core. It records function/block IDs,
operations, value definitions and uses, branch and short-call references, and
returned-loan origins. Expanded parameters link to their formal definitions.
Columns are one-based Unicode codepoints; UTF-8 byte offsets are zero-based and
end-exclusive, preserving CRLF. Checker context provides exact error locations
and related live borrows; diagnostic text is not parsed to guess a location.

Ordinary Agent imports publish every map node through immutable bounded pages
and expose the index in the candidate diagnostics artifact. The declared import
format must match the source header. Selected Typed and complete producers keep
their independently declared formats.

canonicalize_assembly re-admits input and canonical text, requires exact Core
byte equality, and binds both sources and the Core schema/digest in a migration
receipt. It does not implicitly change a Core feature version. Future semantic
migrations require a separately checked behavioral relation.


The optional hosted call `canonicalize_assembly(source, source_name="input.hepta",
include_provenance=True)` adds a `normalization_provenance` document with schema
`hepta.hia.assembly-normalization-provenance.v1`. The default migration result
keeps its existing fields. Both the original source and rendered canonical v1
text are parsed and admitted; their canonical Core bytes must be identical.
Each provenance row joins the two actual parser spans by its complete structural
Core path. Repeated names and operands retain their separate indexed paths.

The document binds the exact original UTF-8 bytes, canonical text, admitted Core
and both complete parser maps by SHA-256. Its spans preserve the original CRLF
and Unicode columns. An expanded entry parameter retains the original `(*)`
span, its formal-definition `origin_path` and the exact formal source span;
the other side identifies the explicit canonical parameter. Typed constants
and short calls retain their actual literal or callee spans as
`expanded_attributes`. Canonical calls also record the exact decoded JSON
function member's original string-token span, including escaped spellings.
Empty attribute objects carry no semantic attribute node; their spelling
remains inside the mapped instruction span.

The join requires the complete parser-node inventory derived from the admitted
Core, unique paths, matching node identities, valid formal origins and exact
UTF-8 byte/column bounds. Missing, duplicate or changed matches refuse with
`E_HIA_ASSEMBLY_PROVENANCE`; a changed canonical Core refuses with the existing
roundtrip error. No name search or inferred source position supplies a missing
match. This provenance describes assembly normalization. It grants no admission,
native instruction location, load mapping or execution authority.

HIA_LANGUAGE_REGISTRY.json and HIA_LANGUAGE_REGISTRY.md are generated from the
live grammar, opcode, target and proof declarations. HIA_MCP_SCHEMA_PROJECTION.json
preserves the exact installed tool schemas.

## Canonical v1 assembly

# Compact HIA assembly for Core and Agent authoring

`hepta.hia_agent_assembly` provides a deterministic spelling of primitive HIA
Core. It changes representation, not arithmetic, ownership or execution rules.
The complete translated document passes `verify_program`. No high-level source
language or migration frontend is used or installed.

The accepted primitive text schemas are v6, v7, v8 and v9. Select v9 explicitly
for `buffer.load.u64.le`, `buffer.load.u64.be`, `buffer.store.u64.le` and
`buffer.store.u64.be`; their whole-range, endian and effect rules are defined in
[the word-memory contract](HIA_WORD_MEMORY_V9.md). Target producers and proof
profiles have separate support bounds, which must be read from the selected
installation before emission or verification.

## Explicit syntax

```text
hia-asm.v1 hepta.hia.program.v8 sum_core
fn sum(a:u32,b:u32) -> (u32) effects() entry(entry)
block entry(a:u32,b:u32)
  answer:u32 = int.add.wrap(a,b)
  ret(answer)
end
```

The same complete program in Core JSON is:

```json
{
  "schema": "hepta.hia.program.v8",
  "module": "sum_core",
  "functions": [
    {
      "name": "sum",
      "params": [
        {
          "name": "a",
          "type": "u32"
        },
        {
          "name": "b",
          "type": "u32"
        }
      ],
      "returns": [
        "u32"
      ],
      "effects": [],
      "entry": "entry",
      "blocks": [
        {
          "id": "entry",
          "params": [
            {
              "name": "a",
              "type": "u32"
            },
            {
              "name": "b",
              "type": "u32"
            }
          ],
          "ops": [
            {
              "op": "int.add.wrap",
              "args": [
                "a",
                "b"
              ],
              "out": [
                {
                  "name": "answer",
                  "type": "u32"
                }
              ],
              "attrs": {}
            }
          ],
          "term": {
            "op": "ret",
            "values": [
              "answer"
            ]
          }
        }
      ]
    }
  ]
}
```

Blocks use `id`, `params`, `ops` and `term`. Instructions use `op`, `args`,
`out` and `attrs`; `out` contains named typed values and is `[]` for an
instruction without results. Empty lists and attribute objects remain explicit.
The entry block repeats the function parameters in names, types and order.

`hia capabilities` identifies this document and `HIA_PROGRAM.md` in the actual
checkout or installed package, including their byte hashes. The command
`hia catalog --schema hepta.hia.program.v8` supplies the exact-version object
fields and this complete example. Core JSON examples are versioned independently
of the existing v6/v7/v8 assembly targets; discovery does not grant admission or a
native execution ABI.

Use `assemble_program` and `render_assembly` from the actual local module for the
versioned grammar and complete roundtrip. Functions declare all parameters,
results, effects and entry blocks. Blocks declare explicit typed parameters,
ordered operations and a terminator. Operands, results, branch arguments and
resource origins remain typed and named. Attributes, when required by an opcode,
are explicit JSON objects. A syntax spelling is never a substitute for complete
Core admission.

Primitive v8 function headers may declare `return_loans(["input",null])` for
borrowed results. Contracts identify original formals; absence and an explicit
contract are different. Mutation, owner moves/drops, initialized byte ranges,
loan endings and control-flow joins retain their Core rules. Unsupported types,
operations or capacity must be rejected, not interpreted under a different
schema or a producer-selected ABI.

## Agent import and editing

Discover current catalog/profile identities and references with `hia_describe`.
Retain authored text with `hia_artifact` using the schema's UTF-8 source form.
For `hia_candidate`, use the returned complete artifact reference with explicit
`hia-asm.v2` import format for v2 authoring, or `hia-asm.v1` for canonical v1
source. The declared import format must match the source header. The paired
Runtime catalog must advertise that same input format. Artifact retention and verified Core admission are
separate operations. Core JSON import likewise uses an artifact reference and
its explicit format; an inline object is not a replacement for that contract.

For local hosted use, the installed `hia` entry provides `import-assembly`,
`render-assembly`, `verify`, `edit-query`, `edit-apply` and object `build` commands.
Consult the actual command help for argument/field names. Edits bind the exact
source snapshot and revision; stale or invalid candidates publish no changed
program. Every accepted edit undergoes complete Core verification.

A request key identifies an actual operation, not a retry counter. After a known
rejection, changed arguments require their proper new identity. After acceptance
or an unknown outcome, observe the original operation rather than inventing a
new key to replay it. Profile, worker, source and catalog identities are distinct;
copy their actual returned values and administrator pins.

## Native and host boundaries

The selfhosted compiler admits a documented bounded assembly profile. The native
stdio application implements `capabilities`, `verify`, `compile`, `render-assembly`,
`assemble` and `check-assembly`
with explicit flat/ELF/executable build profiles. That is not native Agent editing
or persistence. Hosted authoring, artifact capture, JSON transport, hashing,
authorization, SQLite and durable recovery remain host-owned until independently
replaced and qualified. See the repository reference
[HIA-native Agent stdio entry](HIA_AGENT_STDIO_NATIVE.md) for the command-specific
input/output and profile contracts.

The installed package carries this actual discovery document as a source-bound
resource. Missing resources or an altered administrator source identity must not
fall back to cwd, HOME or a different checkout. A passing representation test or
finite native witness is not general native-only delivery or production approval.

## Twelve-tool v2 qualification

`tools/hia_agent_native_qualification.py --source-format hia-asm.v2` authors a
baseline and an explicit wrapping-arithmetic simplification in v2 syntax. The
same public tools import, inspect, verify, emit, evaluate, adopt and roll back
those candidates, then check the keyed `hia_slot_status` snapshot against the
restored baseline. The client preserves each declared v2 import; it does not
silently substitute a Core-JSON input.

The default command uses the local service for domain testing. Supplying an
explicit `--mcp-command-json` selects the actual Runtime transport. The paired
Runtime integration observer's `--assembly-v2` scene additionally checks import
and slot-snapshot replay after restarting its real Rust controller, without a
replacement worker job. Every result belongs to that exact source pair.

This scripted integration checks language and tool interoperability. It does
not claim a model-training result or an automatically profitable optimization
policy. For an explicitly installed checked execution owner, the separate
[bounded checked release profile](HIA_CHECKED_RELEASE.md) binds the stronger
proof-and-load acceptance requirements.


## Explicit instruction locations in x86 objects

The hosted opt-in API
`hepta.hia_program_native.emit_assembly_machine_with_map(source, ...)`
returns the ordinary `HIAProgramMachine` together with a separate
`hepta.hia.assembly-object-source-map.v1` document. The existing
`emit_program_machine` API and emitted object bytes retain their behavior.

This path accepts primitive v1/v2 assembly. It retains the original and canonical
parser positions described above, then observes each real lowering invocation
against the exact instruction object in that emitter's admitted Core. Temporary
observers belong to one emitter instance; they do not replace global classes or
native lowering decisions. Reordered functions and blocks retain their original
structural paths. Positions come from actual byte cursors, not generated symbol
names, repeated instruction text, or estimates of instruction sizes.

Every nonempty instruction range names both a zero-based `.text` section offset
and an offset into the actual ELF64 ET_REL file, with exclusive ends. The observer
checks the final rel32 branch patches against the recorded slots and reads the
produced ELF section table; the section bytes must exactly equal final emission.
Source, canonical source, parser maps, normalization provenance, Core, machine
plan, emitter implementation, text and object identities remain bound in the
result. An object can still contain unresolved PLT32 relocation operands.

An operation that emits no bytes, such as `loan.end`, has `status: no_code` and
an empty location list. Prologues, terminators, padding, wrappers, trap stubs and
individual non-instruction tokens receive no inferred source location.
`locate_assembly_object_instruction(source, object_bytes, core_path, ...)`
re-emits and compares the exact supplied object before returning a nonempty
instruction range; changed source/plan/object bindings and unmapped paths refuse.

This API does not recover composite or module origins from already lowered Core.
It does not map shared-library offsets, virtual addresses or loaded addresses.
Those domains require their own actual transformation and loader observations.
The mapping grants no admission or execution authority and is not a backend
refinement proof.
