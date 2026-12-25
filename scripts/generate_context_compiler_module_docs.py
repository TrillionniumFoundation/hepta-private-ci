#!/usr/bin/env python3
"""Generate the context.compiler technical truth set from one manifest."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "docs/modules/context.compiler/MODULE_MANIFEST.json"


def load_manifest() -> dict[str, Any]:
    with MANIFEST_PATH.open(encoding="utf-8") as stream:
        return json.load(stream)


def manifest_digest(manifest: dict[str, Any]) -> str:
    canonical = json.dumps(
        manifest,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def git_output(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def source_anchor(manifest: dict[str, Any]) -> dict[str, Any]:
    paths: set[str] = set()
    for root in manifest["sourceRoots"]:
        candidate = ROOT / root
        if candidate.is_dir():
            output = git_output("ls-files", "--", root)
            paths.update(line for line in output.splitlines() if line)
        elif candidate.is_file():
            paths.add(root)
        else:
            raise RuntimeError(f"missing source root: {root}")
    for caller in manifest["productCallers"]:
        path = caller["sourcePath"]
        candidate = ROOT / path
        if not candidate.is_file():
            raise RuntimeError(f"missing product caller: {path}")
        if caller["nativeSymbol"] not in candidate.read_text(encoding="utf-8"):
            raise RuntimeError(
                f"missing product caller symbol {caller['nativeSymbol']} in {path}"
            )
        paths.add(path)
    objects = [
        {"path": path, "blob": git_output("hash-object", "--", path)}
        for path in sorted(paths)
    ]
    canonical = json.dumps(
        objects, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return {"sha256": hashlib.sha256(canonical).hexdigest(), "objects": objects}


def render_product_callers(manifest: dict[str, Any]) -> str:
    rows = [
        "| Phase | Source | Symbol | Current state |",
        "|---|---|---|---|",
    ]
    for caller in manifest["productCallers"]:
        rows.append(
            f"| {caller['phase']} | `{caller['sourcePath']}` | "
            f"`{caller['nativeSymbol']}` | {caller['state']} |"
        )
    return "\n".join(rows)


def render_role_support(manifest: dict[str, Any]) -> str:
    rows = ["| Registry role | Product state |", "|---|---|"]
    for entry in manifest["roleSupport"]:
        rows.append(f"| `{entry['role']}` | {entry['state']} |")
    return "\n".join(rows)


def render_status_table(manifest: dict[str, Any]) -> str:
    labels = {
        "coreImplementation": "Core implementation",
        "productComposition": "Product composition",
        "v2ProviderClosure": "V2 provider closure",
        "currentHeadQualification": "Current-head qualification",
    }
    rows = ["| Dimension | State | Evidence-based interpretation |", "|---|---|---|"]
    for key, label in labels.items():
        state = manifest["status"][key]
        rationale = manifest["statusRationale"][key]
        rows.append(f"| {label} | **{state}** | {rationale} |")
    return "\n".join(rows)


def render_sequence(manifest: dict[str, Any]) -> str:
    labels = [step.replace('"', "'") for step in manifest["sequence"]]
    lines = ["flowchart TD"]
    for index, label in enumerate(labels):
        lines.append(f'    N{index}["{label}"]')
        if index:
            lines.append(f"    N{index - 1} --> N{index}")
    return "\n".join(lines)


def render_byte_table(manifest: dict[str, Any]) -> str:
    rows = [
        "| Object | Owner | Exact material | Digest / witness | Security meaning |",
        "|---|---|---|---|---|",
    ]
    for entry in manifest["byteIdentities"]:
        rows.append(
            "| {name} | {owner} | {material} | `{digest}` | {securityMeaning} |".format(
                **entry
            )
        )
    return "\n".join(rows)


def render_proof_namespaces(manifest: dict[str, Any]) -> str:
    rows = ["| Namespace | Source | Contract |", "|---|---|---|"]
    for entry in manifest["proofNamespaces"]:
        rows.append(
            f"| `{entry['namespace']}` | `{entry['sourcePath']}` | {entry['contract']} |"
        )
    return "\n".join(rows)


def render_consolidation_guide(manifest: dict[str, Any]) -> str:
    """Retain the incoming guide without changing Current qualification facts."""
    guide = manifest.get("source16dConsolidation")
    if guide is None:
        return ""
    if not isinstance(guide, dict) or guide.get("schema") != "hepta.source16d-document-consolidation.v1":
        raise ValueError("invalid source consolidation guide")
    text = guide.get("sourceText")
    notes = guide.get("routeNotes")
    if not isinstance(text, str) or not isinstance(notes, str):
        raise ValueError("missing source consolidation text")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if digest != guide.get("sourceSha256"):
        raise ValueError("source consolidation guide digest mismatch")
    if guide.get("sourceCommit") != "16d1daa65192b152b232d3536f0a87d1fea7b11f" or guide.get("sourcePath") != "docs/modules/context.compiler/TECHNICAL.md":
        raise ValueError("source consolidation guide identity mismatch")
    if guide.get("qualification") != "historical-source-navigation-only":
        raise ValueError("source consolidation guide is not runtime qualification")
    fence = "~~~~~"
    while any(line.startswith(fence) for line in text.splitlines()):
        fence += "~"
    tick = chr(96)
    return (
        "\n## 18. Source16d consolidation and current routes\n\n"
        + notes + "\n\n### Retained incoming parent guide\n\n"
        "The following fenced text is the complete guide from Source commit\n"
        + tick + guide["sourceCommit"] + tick + ", at " + tick + guide["sourcePath"] + tick + ".\n"
        + "Its original UTF-8 bytes have SHA-256 " + tick + digest + tick + ". The fence marks an\n"
        "unaltered historical parent, including its original status, branch names and\n"
        "commands; the current route decisions above govern the consolidated code.\n\n"
        + fence + "markdown\n" + text + ("" if text.endswith("\n") else "\n") + fence + "\n"
    )


def render_technical(manifest: dict[str, Any], digest: str) -> str:
    surface = "\n".join(f"- `{entry}`" for entry in manifest["publicSurface"])
    roots = "\n".join(f"- `{entry}`" for entry in manifest["sourceRoots"])
    commands = "\n".join(
        f"{index}. `{command}`"
        for index, command in enumerate(manifest["qualification"]["commands"], start=1)
    )
    open_items = "\n".join(f"- {entry}" for entry in manifest["knownOpenItems"])
    return f"""<!-- GENERATED FILE: edit MODULE_MANIFEST.json and run {manifest["generatedBy"]} --write. -->
# `context.compiler` technical development guide

## 1. Provenance and implementation state

- Module: `{manifest["module"]}`
- Reviewed base SHA: `{manifest["reviewedBaseSha"]}`
- Working branch: `{manifest["branch"]}`
- Source manifest: `docs/modules/context.compiler/MODULE_MANIFEST.json`
- Canonical manifest SHA-256: `{digest}`
- Source fingerprint SHA-256: `{source_anchor(manifest)["sha256"]}`
- Work package: `{manifest["workPackage"]["id"]}` / `{manifest["workPackage"]["state"]}`
- Generator: `{manifest["generatedBy"]}`

{render_status_table(manifest)}

The state words above are deliberately independent. A complete core library does not imply that
the product host has supplied exact final-request bytes, a qualified tokenizer, durable terminal
composition, or a successful receipt for the current Git SHA.

## 2. Scope and trust boundary

`context.compiler` selects admitted context under a deterministic budget, verifies the realized
selected bytes, emits a canonical context payload, rechecks a monotonic admission snapshot
immediately before dispatch, and authenticates provider terminal evidence. It does not own network
I/O, provider credentials, model execution, or the provider-specific request encoder.

The strict V2 boundary treats admission verifiers, provider framing policies, exact tokenizers and
provider evidence verifiers as qualified host capabilities. Missing capabilities and identity
mismatches fail closed. Candidate-level registered token costs may guide preselection, but they are
not accepted as proof of the final provider request token count.

### Proof namespaces

The canonical IMPLEMENTATION_MAP.json retains the repository-wide inventory schema.
CONTRACT_MAP.json records the component-specific proof contracts and source identities.

{render_proof_namespaces(manifest)}

These contracts are not interchangeable aliases. The explicit developer-payload mode does not
claim complete provider-request coverage. Cargo and Bazel both compile the same `src/lib.rs`
extension entry; the unchanged prior runtime remains in its private compatibility module.

## 3. Authoritative source locations

The canonical operation inventory remains in IMPLEMENTATION_MAP.json, maintained by
scripts/hepta-implementation-maps.py. This generator owns CONTRACT_MAP.json, which records
the distinct proof contracts, caller bindings, source fingerprint and partial product boundary.
Neither map issues execution or activation authority.

The context.compiler developer slot remains within each host input ceiling, at most 999 bytes
and 999 tokens. Its typed Core fragment preserves the exact developer text. Core checks the
rendered UTF-8 byte charge, the bound source token count and any smaller model window; the
conservative byte charge is not a provider-tokenizer qualification receipt.

{roots}

Public strict-path surface:

{surface}

## 4. End-to-end target sequence

```mermaid
{render_sequence(manifest)}
```

The current product source reaches compilation, durable staging and the physical exact-encoded-body
provider-policy gate. The strict path intentionally remains marked **partial/incomplete** until
current authoritative admission is refreshed in that same pre-transport ceremony and Agentd makes
the resulting `ContextDeliveryReceiptV2` the sole durable terminal record.

## 5. Byte and digest identity model

{render_byte_table(manifest)}

These four identities must never be collapsed:

1. The canonical context bundle is a compiler-owned binary payload with complete segment coverage.
2. Prompt fragments are a product projection used during host composition.
3. The provider final request is the exact byte string submitted to the provider and tokenized.
4. The wire semantic digest binds canonical send semantics and is not a byte-for-byte request hash.

`verify_provider_request_coverage_v2` requires one and only one canonical-context segment. Every
other byte must belong to an approved typed-framing segment; offsets must be contiguous, nonempty
and cover the request exactly, and every segment digest is recomputed.

## 6. Core invariants

### 6.1 Admission and snapshot succession

- Admission records and snapshots are accepted only through a verifier identity.
- `VerifiedAdmissionSnapshotSuccessorV2` binds its predecessor digest and current verification
  digest.
- Reset snapshots, stale observation times, revocation-epoch rollback, revocation resurrection and
  authority-domain changes are rejected.
- `prepare_delivery_from_successor_v2` accepts the typed successor, not an unrelated independently
  verified snapshot.

### 6.2 Canonical serialization

- `CanonicalContextSerializerV2` is compiler-owned and deterministic.
- Its identity is derived from the canonical serializer domain, template digest and tool-schema
  digest.
- The payload contains a canonical envelope, typed item headers and exact selected item bytes.
- `CanonicalContextCoverageV2` covers byte zero through the final byte with no gaps or overlaps.
- Each selected item appears exactly once and carries its item ID, role and content digest.
- The low-level arbitrary prepared-payload pattern is not used by the strict API.

### 6.3 Exact final-request tokenization

`ProviderTokenizerIdentityV2` binds:

- provider identity;
- provider model identity;
- tokenizer binary digest;
- tokenizer version digest;
- vocabulary digest;
- normalization-policy digest.

`FinalProviderRequestTokenizationV2` additionally binds the final request digest, request coverage,
wire-semantic digest, model-profile digest, exact token count and exact request byte length. The
tokenizer identity digest must equal the profile tokenizer digest. A missing tokenizer, a digest
mismatch, zero tokens or a count above the model limit blocks dispatch.

### 6.4 Provider evidence and durability

The existing V2 observer validates `ProviderInvocationReceipt`, provider/model identity, exact
ephemeral input binding, provider witness and terminal disposition before minting
`ContextDeliveryReceiptV2`. Product completion requires Agentd to persist the preparation and
receipt as the sole serving/terminal path. A parallel V1 runtime digest may remain for migration,
but it is not sufficient to mark V2 provider closure complete.

## 7. Failure model

All strict APIs are fail-closed. Representative rejection classes are:

- unverified, stale, reset or rollback admission snapshots;
- selected-byte mismatch, duplicate realization or oversized content;
- noncanonical serializer identity;
- segment gaps, overlaps, digest mismatches or unapproved framing;
- provider/model/tokenizer identity mismatch;
- tokenizer failure, zero count or final-request budget overflow;
- provider receipt without an exact input binding or terminal evidence;
- any proof object carrying non-deny authority.

No error path silently falls back to approximate token counting.

## 8. Test strategy

The focused suite includes:

- canonical serializer golden behavior;
- Unicode, embedded control-byte and large-input cases;
- mutation-based adversarial payload and segment-map rejection;
- framing gap, overlap, duplicate-context and unapproved-kind rejection;
- tokenizer binary/version/vocabulary/normalization identity mismatch;
- final-request budget overflow;
- typed snapshot reset, rollback and revocation-frontier checks;
- deterministic generated-corpus property coverage;
- existing compile, attachment, delivery and provider-evidence tests.

## 9. Qualification and immutable receipt

Workflow: `{manifest["qualification"]["workflow"]}`

Artifact: `{manifest["qualification"]["receiptArtifact"]}`

Qualification commands:

{commands}

The workflow writes a JSON receipt that is bound to `GITHUB_SHA`, records every command and exit
status, hashes the generated truth set, and uploads the receipt even on failure. Documentation must
continue to say `currentHeadQualification: absent` until an exact-head artifact shows every required
command succeeded.

## 10. Known open product items

{open_items}

## 16. V8.2 pre-coding implementation-readiness overlay

This generated guide retains the repository-wide readiness overlay for `{manifest["module"]}`.
The canonical [parallel development plan](../../readiness/PARALLEL_DEVELOPMENT.md) and
[source baseline policy](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md) define the
module's lane, owned contracts, required fixtures, fallback and rollback. The
[module execution dossier](../../../qualification/module-execution-dossiers/detail/context.compiler.md)
records this module's current source composition and outstanding qualification requirements.

These navigation bindings do not turn source presence into runtime acceptance. Ordinary authorized
repository work does not require a separately issued runtime envelope; any actual runtime admission
still checks its current source receipt, contract/readiness binding, expiry and authority delta.
Activation, independent acceptance, promotion and release retain their separate evidence gates.

## 17. Source implementation receipt

- Canonical manifest: `docs/modules/context.compiler/MODULE_MANIFEST.json`.
- Manifest SHA-256: `{digest}`.
- Current source fingerprint SHA-256: `{source_anchor(manifest)["sha256"]}`.
- [Contract map](CONTRACT_MAP.json): exact source objects, proof namespaces and product callers.
- [Implementation map](IMPLEMENTATION_MAP.json): repository operation inventory and source observations.
- Qualification workflow: `{manifest["qualification"]["workflow"]}`.
- Expected immutable receipt artifact: `{manifest["qualification"]["receiptArtifact"]}`.

This receipt is source navigation evidence. The generated maps and a workflow definition do not
prove that the current candidate passed execution qualification. Product composition remains
`{manifest["status"]["productComposition"]}`, V2 provider closure remains
`{manifest["status"]["v2ProviderClosure"]}`, and current-head qualification remains
`{manifest["status"]["currentHeadQualification"]}`. The source record grants no deployment,
external-effect, activation or release authority.
""" + render_consolidation_guide(manifest)


def contract_map(manifest: dict[str, Any], digest: str) -> dict[str, Any]:
    anchor = source_anchor(manifest)
    return {
        "schema": "hepta.context-compiler-contract-map.v1",
        "schemaVersion": 1,
        "module": manifest["module"],
        "productionImplementation": manifest["productionImplementation"],
        "sourceBase": {
            "commit": manifest["reviewedBaseSha"],
            "tree": manifest["reviewedBaseTree"],
        },
        "nativeOperations": manifest["nativeOperations"],
        "proofNamespaces": manifest["proofNamespaces"],
        "generated": {
            "manifest": "docs/modules/context.compiler/MODULE_MANIFEST.json",
            "manifestSha256": digest,
            "generator": manifest["generatedBy"],
            "reviewedBaseSha": manifest["reviewedBaseSha"],
            "reviewedBaseTree": manifest["reviewedBaseTree"],
            "branch": manifest["branch"],
        },
        "status": manifest["status"],
        "statusRationale": manifest["statusRationale"],
        "workPackage": manifest["workPackage"],
        "sourceAnchor": anchor,
        "sourceRoots": manifest["sourceRoots"],
        "publicSurface": manifest["publicSurface"],
        "proofObjects": [
            "CanonicalContextCoverageV2",
            "CanonicalSerializedContextProofV2",
            "VerifiedAdmissionSnapshotSuccessorV2",
            "VerifiedProviderRequestV2",
            "FinalProviderRequestTokenizationV2",
            "ContextDeliveryPreparationV2",
            "ContextDeliveryReceiptV2",
        ],
        "byteIdentities": manifest["byteIdentities"],
        "targetSequence": manifest["sequence"],
        "productComposition": {
            "callers": manifest["productCallers"],
            "adapterTruth": manifest["adapterTruth"],
            "roleSupport": manifest["roleSupport"],
            "legacyPath": manifest["legacyPath"],
            "current": "partial",
            "closureCondition": (
                "Authoritative admission, exact-body preparation, physical dispatch and V2 terminal "
                "persistence execute as one qualified sole path."
            ),
        },
        "qualification": manifest["qualification"],
        "knownOpenItems": manifest["knownOpenItems"],
    }


SOURCE_16D_DOSSIER_ADDENDUM = "\n## 10. Native V2 contract and original source verification cases\n\nThe design inherited from source commit\n`16d1daa65192b152b232d3536f0a87d1fea7b11f` remains part of this dossier.\nIts operation descriptions are contracts, not a claim that every conceptual name\nis a native function or that a source test has run on the combined head.\nThe current generated truth matrix and exact-head qualification requirements above\nremain in force.\n\nThe compiler owns no authoritative store or model-call handle. Admission records\nbind item role, content, source generation, request scope, secret classification,\nverifier identity and expiry. Verified snapshots retain the complete cumulative\nrevocation frontier; successors cannot reset that frontier. Mandatory instruction,\nschema and evidence groups are non-tradable floors. If a floor, exact serialized\npayload or final provider request cannot fit, the applicable API refuses instead\nof treating approximate registered costs as exact-tokenizer evidence.\n\n- CTX-01: a well-formed admission record is insufficient unless the configured verifier accepts it; role/content/source/generation, request scope and secret classification cannot be rewritten after verification, cross-scope reuse is rejected, and a verifier-authenticated secret admission is rejected before compilation.\n- CTX-02: a tiny context budget preserves mandatory fields or explicitly refuses compilation; final serializer framing overhead is also checked against the real token budget.\n- CTX-03: compile-to-attach and attach-to-pre-dispatch revocation changes fail closed against a newer verified snapshot; snapshot scope/authority domain cannot drift, successor snapshots cannot remove a previously revoked admission, snapshot epoch/time cannot roll back, and admission is expired when `observed_unix_ms >= expires_unix_ms`.\n- CTX-04: actual selected bytes must match compiled content digests, the final payload is tokenized after serialization, and provider invocation evidence whose `ephemeral_input_sha256` differs from that exact payload cannot receive a delivered receipt.\n- CTX-05: canonical mandatory-group definitions are digest-bound even when two policies happen to select the same item set.\n- CTX-06: a delivered receipt requires a valid canonical provider invocation/terminal receipt, independent provider-evidence verification, exact provider/model identity, exact payload binding, and provider-owned `ephemeral_input_witness_sha256` authenticated against the current pre-dispatch preparation. `Delivered` does not mean exactly-once external execution.\n- CTX-07: revocation ids, mandatory references and raw candidate/realization bytes exceeding their native ceilings fail closed before packing or serialization.\n\nThese seven original oracles are retained with the source test suite. They are\nsource-level consistency checks, not measurements of the pilot target or a new\nindependent provider-owner qualification. Pilot capacities and latency targets\nremain unmeasured until a target-host receipt records them. Native bounded arrays,\nbyte limits and checked arithmetic continue to enforce their declared ceilings.\n\n## 11. Distinct proof formats in the 16d source union\n\nCargo and Bazel use `src/lib.rs`; the removed `src/root.rs` was a wrapper.\nThe public contracts below have separate byte layouts and receipt identities:\n\n| Entry or namespace | Actual role and preserved boundary |\n|---|---|\n| Crate-root provider-request APIs | Preserve `CanonicalSerializedContextV2`, exact final request coverage, duplicate-realization rejection and detailed final-token-budget errors. |\n| `provider_bound` | Preserve the current canonical-payload proof format and its existing Intelligence and Agentd callers. |\n| `qualified_codec` | Preserve the current explicitly identified serializer/tokenizer codec contract. |\n| `provider_bundle_v2` | Preserve the incoming canonical-bundle format, including its additional per-item content-digest field and original tokenizer, successor and receipt identities. It is not the root request format even where a textual format tag is shared. |\n| `provider_request_compat_v2` | Preserve the source attachment-first error order and legacy `InvalidTokenCount` result for over-budget requests. Successful preparation delegates to the current validator; the root API retains its detailed budget error. |\n| `CanonicalContextSourceV3` | A sealed, borrowed metadata view over validated root V2 canonical bytes. It is not a new payload format, a raw-byte decoder, delivery evidence or dispatch authority. |\n\nNo format is an interchangeable alias for another. The V3 constructor validates\nthe compilation and profile before bounded parsing; its original wrong-format,\nordering, overflow, content and redacted-Debug cases remain registered.\nThe source grouped `ContextDeliveryRequestV2` enters through\n`observe_delivery_request_v2`, which delegates to the current independently\nverified delivery observation. The compiler still performs no provider effect.\n\nThe incoming 54 direct test items and one complete property-test macro are\npreserved, including eight bundle cases, nine V3 cases, four compatibility error\ncases, 25 grouped-delivery cases and three delivery-evidence cases. This is a\nstatic source mapping for the merge. The original combined package, strict checks\nand concrete host acceptance must still complete for the actual final head.\n\n## 12. Recovery, adapter ownership and acceptance\n\n`ContextDeliveryPreparationV2::reopen_canonical_archive` is registered through\nthe existing preparation-archive module. It rejects unknown fields, a wrong\nschema, invalid identities and mismatched restaged attachment, serialization or\nprofile. A reopened archive remains historical preparation evidence with deny-all\nauthority; it does not renew admission or manufacture a current provider receipt.\n\nAdmission, tokenizer, serializer and delivery-verifier implementations remain\nexplicit host trust boundaries. The runtime/provider owner consumes its own\ncurrent final-use authority immediately before physical dispatch and preserves\nauthenticated exact-attempt evidence for the independent verifier. A consistent\n`Delivered` receipt is not a claim of exactly-once external execution.\n\nRollback restores compatible profiles and invalidates stale compiled state.\nImmediate revocation and stop, all applicable external gates, operator acceptance,\nindependent activation, promotion and release remain separate requirements.\nNeither this generator nor the static union review accepts its own product release.\n"


def render_dossier(manifest: dict[str, Any], digest: str) -> str:
    open_items = "\n".join(
        f"{index}. {entry}"
        for index, entry in enumerate(manifest["knownOpenItems"], start=1)
    )
    return f"""<!-- GENERATED FILE: edit MODULE_MANIFEST.json and run {manifest["generatedBy"]} --write. -->
# Execution dossier: `context.compiler`

## 1. Evidence identity

- Reviewed base: `{manifest["reviewedBaseSha"]}`
- Working branch: `{manifest["branch"]}`
- Manifest SHA-256: `{digest}`
- Generator: `{manifest["generatedBy"]}`
- Qualification workflow: `{manifest["qualification"]["workflow"]}`
- Receipt artifact: `{manifest["qualification"]["receiptArtifact"]}`

## 2. Current truth matrix

{render_status_table(manifest)}

This dossier does not infer release qualification from source presence or a historical workflow.
Only a successful receipt whose `headSha` equals the reviewed commit may change the fourth state.

## 3. Implemented controls

- Verified admission records and complete revocation snapshots.
- Deterministic context selection with mandatory trusted/schema floors.
- Compiler-owned canonical serialization and complete byte coverage.
- Typed snapshot succession for the immediate pre-dispatch recheck.
- Exact provider-request coverage with one canonical context segment and approved typed framing.
- Tokenizer attestation bound to provider, model, binary, version, vocabulary and normalization.
- Existing provider-receipt validation and terminal disposition mapping.
- Deny-all authority on every newly minted proof.

## 4. Product composition finding

The source product path is real rather than hypothetical: prompt registry compilation feeds
`hepta-intelligence`, Agentd owns durable staging, and Core now observes the exact encoded body before
transport. Composition remains **partial** because the authoritative admission owner, qualified
concrete tokenizer and sole-path V2 terminal persistence are not yet all active in one effect-bound
ceremony. The strict API fails closed rather than falling back to registry token costs.

## 5. Byte-identity audit

{render_byte_table(manifest)}

The acceptance criterion is byte identity, not merely semantic similarity. The provider send must
consume the request represented by `VerifiedProviderRequestV2`; rebuilding from fragments after
tokenization invalidates the attestation.

## 6. Required execution order

```mermaid
{render_sequence(manifest)}
```

## 7. Test evidence expected from the exact head

The qualification receipt must show successful formatting, focused compilation, strict clippy,
unit/adversarial/generated-corpus tests, cargo-deny, Bazel and repository source/readiness checks.
The workflow records failures instead of deleting or rewriting them and uploads the receipt with
`if: always()` semantics.

## 8. Remaining closure items

{open_items}

## 9. Reviewer decision

The core design is complete and materially stronger than the prior trusted-serializer/registered-
count path. Product release remains blocked on host exact-tokenizer composition, sole-path durable
V2 terminal accounting and an all-green receipt for the exact reviewed SHA.
{SOURCE_16D_DOSSIER_ADDENDUM.rstrip()}
"""


def render_current_product_path(manifest: dict[str, Any], digest: str) -> str:
    anchor = source_anchor(manifest)
    adapters = "\n".join(
        f"- **{name}:** {value}" for name, value in manifest["adapterTruth"].items()
    )
    open_items = "\n".join(
        f"{index}. {entry}"
        for index, entry in enumerate(manifest["knownOpenItems"], start=1)
    )
    return f"""<!-- GENERATED FILE: edit MODULE_MANIFEST.json and run {manifest["generatedBy"]} --write. -->
# `context.compiler` current product path

## Current status

{render_status_table(manifest)}

- Manifest SHA-256: `{digest}`
- Source fingerprint SHA-256: `{anchor["sha256"]}`
- Source objects in fingerprint: `{len(anchor["objects"])}`
- Work package: `{manifest["workPackage"]["id"]}` / `{manifest["workPackage"]["state"]}`

## Actual product callers

{render_product_callers(manifest)}

## Actual call graph

```mermaid
{render_sequence(manifest)}
```

The physical exact-body observer is now present. The remaining architectural distinction is that
strict compilation/staging is not yet the default sole path and the current admission snapshot plus
V2 terminal receipt are not yet both resolved inside the same provider-attempt lifecycle.

## Proof namespaces

The canonical IMPLEMENTATION_MAP.json retains the repository-wide inventory schema.
CONTRACT_MAP.json records the component-specific proof contracts and source identities.

{render_proof_namespaces(manifest)}

`productionImplementation: false` remains explicit: prepare_delivery_v2 and the canonical
ProviderInvocationReceipt/observe_delivery chain are implemented APIs, but their sole-path
composition in the physical pre-send callback and durable terminal owner is not claimed here.

## Concrete adapter truth

{adapters}

## Supported roles

{render_role_support(manifest)}

Unsupported roles remain fail closed. They must not be silently projected into the developer slot.

## Legacy path

- Current state: {manifest["legacyPath"]["state"]}
- Cutover condition: {manifest["legacyPath"]["cutoverCondition"]}

Legacy V1 receipts are compatibility evidence only and are never promoted into the V2 proof chain.

## Proof steps not yet closed

{open_items}

This document records source composition only. It grants no independent acceptance, activation,
promotion or release authority.
"""


def render_all(manifest: dict[str, Any]) -> dict[Path, str]:
    digest = manifest_digest(manifest)
    return {
        ROOT / manifest["artifacts"]["technical"]: render_technical(manifest, digest),
        ROOT / manifest["artifacts"]["contractMap"]: (
            json.dumps(
                contract_map(manifest, digest),
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        ),
        ROOT / manifest["artifacts"]["executionDossier"]: render_dossier(
            manifest, digest
        ),
        ROOT / manifest["artifacts"]["currentProductPath"]: render_current_product_path(
            manifest, digest
        ),
    }


def check_or_write(outputs: dict[Path, str], write: bool) -> int:
    failed = False
    for path, expected in outputs.items():
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected, encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)}")
            continue
        actual = path.read_text(encoding="utf-8") if path.exists() else ""
        if actual == expected:
            print(f"ok {path.relative_to(ROOT)}")
            continue
        failed = True
        print(f"out of date: {path.relative_to(ROOT)}")
        diff = difflib.unified_diff(
            actual.splitlines(),
            expected.splitlines(),
            fromfile=f"{path.relative_to(ROOT)} (actual)",
            tofile=f"{path.relative_to(ROOT)} (generated)",
            lineterm="",
        )
        for line in diff:
            print(line)
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    manifest = load_manifest()
    return check_or_write(render_all(manifest), args.write)


if __name__ == "__main__":
    raise SystemExit(main())
