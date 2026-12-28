"""Compile exact original KG predicates with scalar-only standalone scaffolding."""
import hashlib
import json
from pathlib import Path

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/knowledge_query_rules/manifest.json"
BLOCKS = ("support_type", "support_impl", "budget_constants", "budget_type",
          "budget_impl", "query_shape", "query_error", "generation_error",
          "ensure_digest", "saturating_u64", "node_edge_limits", "digest_type",
          "digest_zero", "digest_from_array", "digest_is_zero")

SCAFFOLD = r"""
type StableId = String;
type Revision = u64;
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeEdgeIdentityV2;
struct LogicalLength(usize);
impl LogicalLength {
    fn len(&self) -> usize { self.0 }
}
struct KnowledgeRelationQueryV2 {
    seed_node_ids: LogicalLength,
    relation_kinds: LogicalLength,
}
"""

EVALUATE = r"""
pub fn evaluate(words: [u64; 16]) -> [u64; 3] {
    assert_eq!(words[0], 1);
    let option = |flag: u64, value: u64| {
        assert!(flag <= 1);
        assert!(flag != 0 || value == 0);
        (flag != 0).then_some(value)
    };
    let digest = |offset: usize| {
        let mut bytes = [0; 32];
        for (index, word) in words[offset..offset + 4].iter().enumerate() {
            bytes[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
        }
        Digest32::from_array(bytes)
    };
    match words[1] {
        1 | 2 => {
            let support = KnowledgeSupportV2 {
                source_id: String::new(), source_revision: 1,
                source_fact_digest: digest(8), validity_digest: digest(12),
                valid_from_unix_seconds: option(words[2], words[3]).map(|value| value as i64),
                valid_to_unix_seconds: option(words[4], words[5]).map(|value| value as i64),
                tombstoned: false,
            };
            if words[1] == 2 {
                return [0, u64::from(support.visible_at(words[6] as i64)), 0];
            }
            let status = match support.validate() {
                Ok(()) => 0,
                Err(KnowledgeGenerationErrorV2::EmptyDigest("support_fact")) => 1,
                Err(KnowledgeGenerationErrorV2::EmptyDigest("support_validity")) => 2,
                Err(KnowledgeGenerationErrorV2::InvalidValidityWindow) => 3,
                other => panic!("unexpected original support result: {other:?}"),
            };
            [status, 0, 0]
        }
        3 => match SupportWorkBudget::external(option(words[2], words[3])) {
            Ok(budget) => [0, budget.maximum.unwrap(), MAX_QUERY_SUPPORT_WORK_V2],
            Err(KnowledgeQueryAdmissionErrorV2::InvalidBudget {
                requested_support_work, maximum_support_work,
            }) => [4, requested_support_work, maximum_support_work],
            Err(other) => panic!("unexpected original budget result: {other:?}"),
        },
        4 => {
            let mut budget = SupportWorkBudget { maximum: option(words[2], words[3]), used: words[4] };
            match budget.charge(usize::try_from(words[5]).expect("original usize amount")) {
                Ok(()) => [0, budget.used, 0],
                Err(KnowledgeQueryAdmissionErrorV2::BudgetExceeded {
                    maximum_support_work, attempted_support_work,
                }) => {
                    assert_eq!(Some(maximum_support_work), budget.maximum);
                    [5, budget.used, attempted_support_work]
                }
                Err(other) => panic!("unexpected original charge result: {other:?}"),
            }
        }
        5 => {
            let query = KnowledgeRelationQueryV2 {
                seed_node_ids: LogicalLength(usize::try_from(words[2]).expect("original seed length")),
                relation_kinds: LogicalLength(usize::try_from(words[3]).expect("original relation length")),
            };
            match admit_external_query_shape(&query) {
                Ok(()) => [0, 0, 0],
                Err(KnowledgeGenerationErrorV2::InvalidQueryLimit) => [6, 0, 0],
                Err(other) => panic!("unexpected original query result: {other:?}"),
            }
        }
        operation => panic!("unknown original operation: {operation}"),
    }
}
"""


def derive(blocks):
    assert set(blocks) == set(BLOCKS)
    # Only standalone data scaffolding is added. Every executed predicate,
    # constant and digest zero-comparison body remains an exact source slice.
    digest = ("#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]\n"
              + blocks["digest_type"] + "\nimpl Digest32 {\n"
              + blocks["digest_zero"] + blocks["digest_from_array"]
              + blocks["digest_is_zero"] + "}\n")
    order = ("node_edge_limits", "budget_constants", "generation_error", "query_error",
             "support_type", "support_impl", "budget_type", "budget_impl",
             "query_shape", "ensure_digest", "saturating_u64")
    return SCAFFOLD + digest + "\n".join(blocks[name] for name in order) + EVALUATE


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.knowledge-query-rules-original.v1"
    assert manifest["revision"] == "b58586d0a0902236ce92f7ef057b3f4f15a2dd63"
    assert manifest["tree"] == "76c3b956dfa9bd8e39963c2acf8c01ea7b18b49e"
    originals = {}
    for name, row in manifest["files"].items():
        path = ROOT / row["path"]
        assert all(identity(path)[key] == row[key] for key in ("bytes", "sha256", "git_blob"))
        originals[name] = path.read_bytes()
    blocks = {}
    for name, row in manifest["blocks"].items():
        raw = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
        blocks[name] = raw.decode("utf-8")
    original = derive(blocks)
    for key in ("derived_original", "oracle_main"):
        row = manifest[key]
        assert all(identity(ROOT / row["path"])[name] == row[name] for name in ("bytes", "sha256", "git_blob"))
    assert (ROOT / manifest["derived_original"]["path"]).read_text() == original
    main = (ROOT / manifest["oracle_main"]["path"]).read_text()
    return "#[allow(dead_code)]\nmod original {\n" + original + "\n}\n" + main, manifest


def compile_originals(work, rustc, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    generated, manifest = source()
    source_path = work / "original_oracle.rs"
    source_path.write_text(generated, encoding="utf-8")
    report["original_source"] = identity(source_path)
    report["original_source_authority"] = manifest
    report["original_scaffolding"] = manifest["scaffolding"]
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    sysroot_path = command([rustc, "--print", "sysroot"], work, "rustc-sysroot", report)
    sysroot = Path(sysroot_path.read_text().strip()).resolve(strict=True)
    paths = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(path) for path in paths)
    report["original_tool_inputs"] = {str(path): identity(path) for path in sorted(paths)}
    report["inputs"].update({str(path): identity(path)["sha256"] for path in paths})
    binaries = {}
    for name, opt, checks in (("checked", "0", "yes"), ("optimized", "2", "no")):
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "knowledge_query_rules_original",
                 "-C", f"opt-level={opt}", "-C", f"overflow-checks={checks}",
                 source_path, "-o", binary], work, f"compile-{name}", report)
        binaries[name] = binary
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    report["original_binaries"] = {name: identity(path) for name, path in binaries.items()}
    return binaries
