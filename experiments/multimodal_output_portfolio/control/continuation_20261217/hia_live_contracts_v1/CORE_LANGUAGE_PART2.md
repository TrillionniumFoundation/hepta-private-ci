before allocation.
`try_new` maps that rejection to `(empty,false)`. Any other allocator refusal
also yields `(empty,false)` for `try_new`; `new` aborts. Empty owners are consumed
logically without invoking native `free`; no allocation or deallocation event
is recorded. A non-null native allocation retains its actual release call.

Allocation/refusal and release are observable core effects. The LLVM backend
preserves calls through declaration-level `"no-builtins"` plus call-site
`nobuiltin`; merely applying the call-site marker did not preserve events under
the measured LLVM optimizer. Native evidence separately intercepts allocator
calls and NULL returns, including a missing-free machine-code negative control.

The backend may omit zero writes only when the complete verified function has
scalar parameters/results and every block uses an explicit closed whitelist
that excludes all calls, byte loads and byte stores. Unknown instructions,
unknown boundary types and unknown terminators disable this optimization.
These local owners cannot escape or expose their byte contents; `malloc`
replaces `calloc` while preserving the allocation attempt, NULL branch, live
storage and explicit free. All functions that can observe bytes retain zeroed
allocation. This is an implementation optimization, not an uninitialized-buffer
operation in Core. The allocator must supply a fresh, nonaliasing region or
NULL, and free must accept either allocation family or NULL. It does not promise
that different allocator implementations fail on the same physical request.

Native allocation lowering also exposes the helper's exact length invariant:
the owner length is the requested size on success and zero on failure. For an
infallible constructor, the requested length is used only after its success
guard; for a fallible constructor an explicit success-dependent select is
used. This is true for zero, oversized and NULL-refused requests too. Every
byte access still emits a bounds guard. LLVM may eliminate a redundant guard
when it derives the same length relation, without an unchecked operation,
`llvm.assume`, or recognition of a particular benchmark loop.

Loans carry a root owner or external borrowed parameter and a parent loan.
Reborrowing suspends use of the parent until the child ends. A view can cross
blocks and loop iterations only with its root and parent capability. Incoming
loan graphs must normalize to the same graph at a join. This supports local
stored capabilities in the executable CFG; it does not enable arbitrary
source-level lifetime records, self-referential objects or escaping borrows.

Owned call arguments are consumed. Borrowed call arguments remain with the
caller. A callee cannot end its caller's loan. Primitive v1–v7 prohibit borrowed
results. Primitive v8 admits declared parameter-bound results: the caller gets
a child loan and its parent remains suspended until that child ends. Aliased exclusive arguments reject. Owned results may
return; returning an owner with outstanding loans rejects. Multiple internal
results are permitted.

### Recursive byte-owner chains in v7

Primitive v7 adds `chain = Nil | Node(buffer, chain)`. Each node exclusively
owns one byte-buffer payload and its successor. Runtime node count may grow
through a loop; the representation is not a statically expanded nominal
layout. Composite v2 can store this primitive capability in its existing
record, enum and task forms. Earlier primitive versions reject the type and
operations, and composite v1 keeps its previous grammar. A composite-v1 nominal type
or generic parameter already named `chain` keeps its old meaning; composite
v2 reserves that name for the primitive.

| Instruction | Resource transition |
| --- | --- |
| `chain.empty()` | Produces a linear Nil capability without allocating |
| `chain.try_push(tail,payload)` | Consumes both inputs; returns `(chain,buffer,bool)`. Success returns the new node and an empty buffer; header refusal returns the unchanged tail and payload with false |
| `chain.pop(chain)` | Consumes the chain; returns `(tail,payload,true)` and frees its header, or `(Nil,empty,false)` for Nil |
| `chain.is_empty(chain)` | Observes emptiness without consuming the capability |
| `chain.head_read/mut(chain)` | Borrows the first payload with chain-root provenance; Nil traps before dereference |
| `owner.move/drop(chain)` | Transfers or consumes the whole owner; live head loans forbid either operation |

Both owners returned by `try_push` or `pop` must be consumed on every ordinary
path, including refusal/empty paths. Live head loans also forbid consuming
calls, returns, push and pop until those loans end. Destruction traverses and
releases nodes iteratively in the VM and native lowering; data depth does not
add one call frame per node. The VM charges each destruction step and each
24-byte node header to its evaluator budgets, together with payload bytes.
These are requested live object bytes, not process RSS or allocator overhead.

This extension does not admit arbitrary recursive nominal layouts, a generic
`List<T>`, shared/cyclic graphs, raw pointers or a public chain ABI. Complete
operation/effect rules, fallible construction semantics and executable inputs
are in [HIA_RECURSIVE_CHAIN_V7.md](HIA_RECURSIVE_CHAIN_V7.md).

## Frontend representations and current exclusions

Frontend output versions are deliberate and narrower than the complete
standalone ISA:

| Producer | Current emitted program | Scope boundary |
| --- | --- | --- |
| `hia lower` / `hia_program_source.lower_source` / `lower_program`, with the default `core_schema` | Primitive v1 | Checked source scalars, closed specialization, scalarized records, byte owners, built-in `Result`, and the explicit local single-byte-slice view profile; immediate borrowed projection helpers are inlined; no source-to-chain, nominal/task or interprocedural stored-region lowering |
| The same source entrypoints with `--core-schema hepta.hia.program.v8` / `core_schema="hepta.hia.program.v8"` | Primitive v8 | The same finite source layout and local-view profile, with real internal calls and canonical `return_loans` for a byte-view result bound to one explicit incoming borrowed parameter, including one stable nested byte field of a concrete record; no stored-region return or public borrowed-result ABI |
| `core.from_executable_core` / `from_scalar_core` | Primitive v1 | Explicit source-authenticated conversion of the admitted historical envelope subset |
| `hia_program_source.lower_c_multi_owner` and the source migrations passed through `lower_program` | Primitive v1 | Their actual generated Hepta must fit the same source frontend; successful legacy C/C++ migration alone does not establish this |
| `cpp_project_migrate` / `hia import-cpp-project` | Primitive v1 | Captured, actually instantiated scalar C++ template bodies and supported declarations, via the same checked source frontend |
| Direct primitive JSON | The declared v1–v8 | Every operation, edge and resource obligation is independently checked |
| Direct composite JSON | v1 → primitive v6; v2/v3 → primitive v7 | Structural elaboration of the respective nominal grammar, including v3 initialized-field states, followed by full primitive checking; no implicit v8 upgrade |

Version support by the verifier does not silently increase a producer's source
language coverage. An explicit upgrade can change an existing primitive
program's version while retaining its operations; it cannot translate a source
construct that the frontend rejects.

Concrete source records are scalarized into an ordered collection of scalar
and owned leaves. A concrete `Result<A,B>` becomes a Boolean tag and both
payload layouts. An inactive owned payload is a real empty owner which the
lowering consumes on the selected match path. This avoids hidden pointer
tagging and unchecked union access; it is an internal representation, not a
promise of C/Rust/C++ enum ABI compatibility.

The source frontend implements finite, closed specialization of generic
functions and records. It first checks the original AST, discovers concrete
instances from actual calls and record types, constructs concrete AST nodes,
checks them again and lowers them to this same core. It generates no source
text for reparsing. The `Copy` and `Owned` constraints therefore resolve to
concrete scalar, record, byte-owner or `Result` layouts; no unchecked generic
form enters the executable schema. `source_report` lists the instantiated
functions/records and distinguishes templates with no concrete use.

Specialization has a combined 128-instance function/record budget and a
32-level concrete type-depth limit. Same-type recursive calls reuse one
instance. Recursion that continually grows its type arguments rejects when a
budget is reached. These finite checks establish no theorem about all possible
future substitutions or termination of the resulting program.

With default primitive v1 lowering, immediate borrowed-return helpers have a
narrower rule: the body must be one explicit `return read ...` or
`return mut ...` projection of an incoming borrowed parameter or its record
fields. The adapter inlines that projection as checked borrow/reborrow
operations and ends local loans after their use; reading a Copy field produces
an independent scalar value. This v1 route does not emit a borrowed function
result.

Explicit primitive v8 lowering retains borrowed helpers as actual Core
functions and calls. Each borrowed result must have one declared incoming
`read` or `mut` byte-buffer/slice parameter, or one stable nested byte field of
an explicitly borrowed concrete record parameter as its origin; the producer emits
the canonical `return_loans` binding and the Core verifier checks the actual
return paths, caller aliases and resource transitions. The helper body remains
subject to the finite source profile. Stored lifetime returns, general
stored-reference layouts and borrowed-record returns remain outside the
explicit local-view subset. Both source versions preserve the public scalar-entry
eligibility recorded before scalarization; a flattened aggregate or borrowed
signature does not acquire a public scalar C ABI. This explicit source choice
does not change composite v3's primitive v7 normalization.

The explicit v8 source route retains those helpers as actual Core calls and
returns, with named primitive `return_loans`. A borrowed concrete record may
contain multiple byte-buffer fields and scalars, but each return must directly
project the same nested byte field. The returned child keeps its caller's
argument loans alive until immediate consumption; different field origins
across return paths reject. Scalarized mutable fields retain explicit
writeback results. See [the v8 contract](HIA_RETURNED_LOANS_V8.md) for the
independent Rust and actual native validation scope.

The exact high-level source frontend scope is recorded by its rejection tests
and current qualification report. The source adapter does not yet emit the
nominal/task input described below. Custom destructors, escaping lifetimes,
background asynchronous tasks, channels, foreign calls, inline assembly,
atomics, MMIO, floats and 32-bit word models remain excluded from standalone
HIA. Historical backend support does not enable a standalone operation.

`tools/qualify_hia_migration.py` exercises actual frontend output: a C
compilation-database input with two byte owners, a migrated C++ scalar value
class, and freshly generated output from the closed C++ exclusive-owner
migrator. The owned-class path loads the generated Hepta module and its
consumer, lowers their real checked AST to standalone HIA, and compares all
475 existing lifecycle/fault vectors against a separately compiled original.
The target links the generated HIA object and a scalar C observation driver;
it does not link the original C++ implementation. Declaration/member inventory,
source/IR/artifact hashes and allocator traces remain separate evidence. This
qualifies the declared normalized owner protocol, not arbitrary C++ class
bodies, STL templates, class-layout ABI compatibility or migration labor cost.

The concrete C++ project frontend additionally accepts a real captured C++20
compilation database, translates Clang's instantiated scalar template bodies,
resolves overloads by declaration identity, and accounts for every active
declaration. `tools/qualify_cpp_project_hia.py` separately checks original C++,
the interpreter and direct HIA native output. See `CPP_PROJECT_HIA.md` for the
finite profile, ODR checks and explicit ABI/equivalence limits.

The separately integrated
[C++ composed implementation migrator](CPP_COMPOSED_MIGRATION.md) translates
the actual composite Clang AST for its bounded class profile with two to four
byte-buffer owners. Its source-owned LLVM qualification builds the newly generated
Hepta implementation without linking the original C++ object. That is a
distinct source/native route; it does not, by itself, establish standalone
Core lowering for every generated source construct. The
[composed C++ contract bridge](CPP_COMPOSED_RAII.md) has a different purpose:
it retains the foreign C++ implementation and composes scoped calls into it.
Its library compatibility results are not implementation-migration results.

## Nominal products, enums and cooperative tasks

Standalone `hepta.hia.composite.v1`, `hepta.hia.composite.v2` and
`hepta.hia.composite.v3` inputs have
exactly `schema`, `module`, `types`, and `functions`. Each automatically exports
original scalar-signature functions. An explicit narrower export list can be expressed in its normalized
primitive Core; the nominal input itself does not accept `exports`.
Function/block/instruction
structure follows the primitive grammar. Composite v1 admits primitive v1
through v6 instructions; composite v2/v3 admit v1 through v7. Their checked
resource rules still apply. Parameter,
result and instruction-output types may additionally name declared nominal
types. A generic application is `{"name":"Pair","args":["buffer","usize"]}`.
A declared type has `name`, a unique `params` list and `kind`:

| Kind | Additional declaration fields | Executable meaning |
| --- | --- | --- |
| `record` | `fields`, each with `name` and `type` | Product of primitive values and capabilities |
| `enum` | `variants`, each with `name` and `fields` | Checked discriminant plus variant payloads |
| `task` | `state`, `result`, `poll`, `cancel` | Concrete, linear cooperative protocol |

Named record/enum types are nominal even when layouts match. Type and layout
resolution rejects unknown names, wrong generic arity, recursive by-value
layouts and resource-budget expansion. Type definitions, instantiations,
nesting and flattened fields have explicit finite limits. Unused declarations
are checked for shape, type references and cycles; generic layouts are fully
checked at concrete instantiation. Composite input provides generic nominal type parameters;
bounded generic function specialization belongs to the existing source adapter.

`record.make` consumes linear fields into a record. `record.unpack` consumes a
linear record and returns all fields. `record.get` may copy a non-linear field;
it cannot duplicate an owner, loan or nested task. Stored owner/parent/child
loans retain their primitive provenance through packing, branches and
unpacking. The parent remains suspended while its child exists and owner drop
still requires all loans ended. These are local records; stored loans cannot
escape a function or be kept in task state/results. Enum payloads containing
loans are also rejected in this profile.

`record.borrow` accesses a primitive `buffer`, `readbuf` or `mutbuf` field without
unpacking the record. It takes one record argument,
`attrs: {"field": "name", "mode": "read"}`
or mode `mut`, and one `readbuf` or `mutbuf` output respectively. The record
remains live. Elaboration borrows the original field capability, preserving
its owner and parent identities; it does not copy an owner or manufacture an
address. The ordinary primitive loan checker rejects competing mutable loans,
use of a suspended parent and destruction while a child loan remains live.
A record can therefore contain two byte-buffer owners while one is read and
the other is mutated by checked bulk-memory instructions. Borrowing an aggregate fie
