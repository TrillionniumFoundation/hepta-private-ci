//! DRAFT public-only extras for the one two-case full-tree harness.
//! No Bellman compile/evaluate, native float, private model or provider call.
//! Mathematical modules are imported unchanged. A returned prefix is written
//! before any outcome/word/census assertion. Outer owner supplies CPU/cleanup.
use crate::fee_cache_guard as fee;
use crate::function_tree as tree;
use crate::law_adapter::Chart33;
use crate::law_adapter::Controller;
use crate::law_adapter::LawCapsule33;
use crate::law_adapter::Outcome;
use crate::literal64 as rn;
use crate::public_capsule_io as wire;
use crate::represent85 as repr;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::Path;

pub const PROFILE: &str = "hepta33-rn85-fee-public-extras-draft-v1";
pub const FILE_CAP: usize = 1 << 20;
pub const FILES_PER_CASE_CAP: u64 = 32;
pub const BYTES_PER_CASE_CAP: u64 = 8 << 20;
pub const CASE_A: &str = "grid_complete_33";
pub const CASE_B: &str = "nongrid_weighted_alias_complete";
type Result<T> = core::result::Result<T, String>;

#[derive(Clone, Debug, Default)]
pub struct ExtrasSummary {
    pub success85_attempted: u64,
    pub success85_returned: u64,
    pub success85_qualified: u64,
    pub budget_refusal_attempted: u64,
    pub budget_refusal_observed: u64,
    pub homogeneous_refusal_attempted: u64,
    pub homogeneous_refusal_observed: u64,
    pub fee_attempted: u64,
    pub fee_returned: u64,
    pub fee_qualified: u64,
    pub capsule_encodes: u64,
    pub capsule_decodes_attempted: u64,
    pub capsule_decodes_returned: u64,
    pub path_edges_inspected: u64,
    pub literal_attempted: u64,
    pub literal_returned: u64,
    pub files_returned: u64,
    pub bytes_returned: u64,
    pub complete: bool,
}
#[derive(Clone, Copy)]
struct Step {
    action: u8,
    outcome: Outcome,
}
const N: Outcome = Outcome::NoDue;
const S0: Outcome = Outcome::Success(0);
const S1: Outcome = Outcome::Success(1);
const A_PENDING: [Step; 2] = [
    Step {
        action: 2,
        outcome: S1,
    },
    Step {
        action: 2,
        outcome: N,
    },
];
const A_LAST: [Step; 6] = [
    Step {
        action: 2,
        outcome: S1,
    },
    Step {
        action: 2,
        outcome: N,
    },
    Step {
        action: 1,
        outcome: S0,
    },
    Step {
        action: 2,
        outcome: N,
    },
    Step {
        action: 1,
        outcome: S1,
    },
    Step {
        action: 1,
        outcome: N,
    },
];
const B_EARLY: [Step; 1] = [Step {
    action: 1,
    outcome: N,
}];
const B_PENDING: [Step; 4] = [
    Step {
        action: 2,
        outcome: S0,
    },
    Step {
        action: 2,
        outcome: N,
    },
    Step {
        action: 1,
        outcome: S0,
    },
    Step {
        action: 2,
        outcome: N,
    },
];
const B_LAST: [Step; 5] = [
    Step {
        action: 2,
        outcome: S0,
    },
    Step {
        action: 2,
        outcome: N,
    },
    Step {
        action: 1,
        outcome: S0,
    },
    Step {
        action: 2,
        outcome: N,
    },
    Step {
        action: 1,
        outcome: S0,
    },
];
struct StateSpec {
    name: &'static str,
    path: &'static [Step],
    tick: u8,
    observations: usize,
    pending: bool,
    scalar_calls: u64,
}
fn states(case: &str) -> Result<Vec<StateSpec>> {
    Ok(match case {
        CASE_A => vec![
            StateSpec {
                name: "A_root",
                path: &[],
                tick: 0,
                observations: 0,
                pending: false,
                scalar_calls: 13_877,
            },
            StateSpec {
                name: "A_success_pending",
                path: &A_PENDING,
                tick: 2,
                observations: 1,
                pending: true,
                scalar_calls: 13_991,
            },
            StateSpec {
                name: "A_deadline_three",
                path: &A_LAST,
                tick: 6,
                observations: 3,
                pending: false,
                scalar_calls: 13_622,
            },
        ],
        CASE_B => vec![
            StateSpec {
                name: "B_early_wait",
                path: &B_EARLY,
                tick: 1,
                observations: 0,
                pending: false,
                scalar_calls: 13_877,
            },
            StateSpec {
                name: "B_late_pending",
                path: &B_PENDING,
                tick: 4,
                observations: 2,
                pending: true,
                scalar_calls: 13_906,
            },
            StateSpec {
                name: "B_late_three",
                path: &B_LAST,
                tick: 5,
                observations: 3,
                pending: false,
                scalar_calls: 13_820,
            },
        ],
        _ => return Err("UNDECLARED_CASE".into()),
    })
}
fn quoted(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c < '\u{20}' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
fn words(values: &[u64]) -> String {
    format!(
        "[{}]",
        values
            .iter()
            .map(|v| format!("\"{v:016x}\""))
            .collect::<Vec<_>>()
            .join(",")
    )
}
fn option_words<const N: usize>(values: &Option<[u64; N]>) -> String {
    values.as_ref().map_or_else(|| "null".into(), |v| words(v))
}
fn require(ok: bool, label: &str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(label.into())
    }
}
fn summary_json(s: &ExtrasSummary) -> String {
    let pairs = [
        ("success85_attempted", s.success85_attempted),
        ("success85_returned", s.success85_returned),
        ("success85_qualified", s.success85_qualified),
        ("budget_refusal_attempted", s.budget_refusal_attempted),
        ("budget_refusal_observed", s.budget_refusal_observed),
        (
            "homogeneous_refusal_attempted",
            s.homogeneous_refusal_attempted,
        ),
        (
            "homogeneous_refusal_observed",
            s.homogeneous_refusal_observed,
        ),
        ("fee_attempted", s.fee_attempted),
        ("fee_returned", s.fee_returned),
        ("fee_qualified", s.fee_qualified),
        ("capsule_encodes", s.capsule_encodes),
        ("capsule_decodes_attempted", s.capsule_decodes_attempted),
        ("capsule_decodes_returned", s.capsule_decodes_returned),
        ("path_edges_inspected", s.path_edges_inspected),
        ("represent85_literal_attempted", s.literal_attempted),
        ("represent85_literal_returned", s.literal_returned),
        ("files_completed_before_final", s.files_returned),
        ("bytes_completed_before_final", s.bytes_returned),
    ];
    format!(
        "{{{}}}",
        pairs
            .iter()
            .map(|(key, value)| format!("{}:{}", quoted(key), value))
            .collect::<Vec<_>>()
            .join(",")
    )
}
fn fsync_dir(path: &Path) -> Result<()> {
    File::open(path)
        .and_then(|f| f.sync_all())
        .map_err(|e| format!("DIR_SYNC:{e}"))
}
fn directory(path: &Path) -> Result<()> {
    fs::create_dir(path).map_err(|e| format!("CREATE_ONLY_DIR:{e}"))?;
    fsync_dir(path.parent().ok_or("NO_PARENT")?)?;
    fsync_dir(path)
}
fn save(path: &Path, raw: &[u8], s: &mut ExtrasSummary) -> Result<()> {
    require(raw.len() <= FILE_CAP, "EXTRAS_FILE_CAP")?;
    require(s.files_returned < FILES_PER_CASE_CAP, "EXTRAS_FILE_COUNT")?;
    let next = s
        .bytes_returned
        .checked_add(raw.len() as u64)
        .ok_or("BYTE_OVERFLOW")?;
    require(next <= BYTES_PER_CASE_CAP, "EXTRAS_TOTAL_CAP")?;
    let mut f = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(|e| format!("CREATE_ONLY_FILE:{e}"))?;
    f.write_all(raw)
        .and_then(|_| f.sync_all())
        .map_err(|e| format!("WRITE_SYNC:{e}"))?;
    fsync_dir(path.parent().ok_or("NO_PARENT")?)?;
    s.files_returned += 1;
    s.bytes_returned = next;
    Ok(())
}
fn walk<'a>(
    program: &'a tree::Program,
    path: &[Step],
    s: &mut ExtrasSummary,
) -> Result<&'a Controller> {
    let mut index = 0_usize;
    for step in path {
        let n = program.nodes().get(index).ok_or("PATH_NODE")?;
        require(
            n.complete && n.legal[step.action as usize],
            "PATH_COMPLETE_LEGAL",
        )?;
        let mut found = None;
        for a in &n.continuations {
            if a.action != step.action {
                continue;
            }
            require(a.complete, "PATH_CONTINUATION_COMPLETE")?;
            for edge in &a.branches {
                s.path_edges_inspected =
                    s.path_edges_inspected.checked_add(1).ok_or("PATH_COUNT")?;
                if edge.outcome == step.outcome {
                    require(found.is_none(), "PATH_DUPLICATE")?;
                    found = edge.child;
                }
            }
        }
        index = found.ok_or("PREDECLARED_PATH_ABSENT")?;
    }
    let node = program.nodes().get(index).ok_or("PATH_FINAL_NODE")?;
    require(node.complete, "PATH_FINAL_COMPLETE")?;
    Ok(&node.controller)
}
fn encode_law(
    root: &[u8],
    original: &LawCapsule33,
    controller: &Controller,
    dir: &Path,
    s: &mut ExtrasSummary,
) -> Result<LawCapsule33> {
    let bytes = wire::with_retained_controller(root, controller).map_err(str::to_string)?;
    s.capsule_encodes += 1;
    save(&dir.join("CAPSULE.bin"), &bytes, s)?;
    s.capsule_decodes_attempted += 1;
    let law =
        crate::law_adapter::decode_capsule(&bytes, original.sources()).map_err(str::to_string)?;
    s.capsule_decodes_returned += 1;
    Ok(law)
}
fn returned85(prefix: &repr::Prefix85, work: &rn::Work, error: Option<String>) -> String {
    let t = prefix.trace();
    let stages = t
        .returned
        .iter()
        .map(|x| {
            format!(
                "{{\"kind\":{},\"label\":{},\"tick\":{},\"words\":{}}}",
                x.kind as usize,
                quoted(x.label),
                x.tick,
                words(&x.words)
            )
        })
        .collect::<Vec<_>>()
        .join(",");
    let calls = t
        .calls
        .iter()
        .map(|x| format!("[{},{},{}]", x.attempted, x.computed, x.returned))
        .collect::<Vec<_>>()
        .join(",");
    let current = t.current.as_ref().map_or_else(|| "null".into(), |c| format!(
        "{{\"kind\":{},\"label\":{},\"tick\":{},\"output_index\":{},\"inner_index\":{},\"values\":{},\"scratch\":{},\"accumulator\":{},\"last_product\":{},\"complete_words_available\":{}}}",
        c.kind as usize, quoted(c.label), c.tick, c.output_index, c.inner_index,
        words(&c.values), words(&c.scratch),
        c.accumulator.map_or_else(|| "null".into(), |w| format!("\"{w:016x}\"")),
        c.last_product.map_or_else(|| "null".into(), |w| format!("\"{w:016x}\"")),
        c.complete_words_available));
    format!(
        "{{\"schema\":\"hepta-rn85-native-return-v1\",\"complete\":{},\"phase\":{},\"failed_phase\":{},\"error\":{},\"attempted\":{},\"returned\":{},\"mask_predicates\":{},\"emission_predicates\":{},\"history_index_complete\":{},\"calls\":[{}],\"stages\":[{}],\"mass\":{},\"public\":{},\"bank\":{},\"words\":{},\"current\":{},\"scope\":\"ordered33 separate-RN reference; not installed NumPy or BLAS\"}}\n",
        t.completed, quoted(t.phase), t.failed_phase.map_or_else(|| "null".into(), quoted),
        error.map_or_else(|| "null".into(), |e| quoted(&e)),
        work.attempted, work.returned, t.mask_predicates_returned, t.emission_row_predicates_returned,
        t.history_index_complete, calls, stages, option_words(&t.filtered_mass_words),
        option_words(&t.public_words), option_words(&t.bank_words), option_words(&t.candidate85_words), current)
}
fn retain85(
    dir: &Path,
    prefix: &repr::Prefix85,
    work: &rn::Work,
    error: Option<String>,
    s: &mut ExtrasSummary,
) -> Result<()> {
    save(
        &dir.join("TRACE.debug.txt"),
        format!("{:#?}\n", prefix.trace()).as_bytes(),
        s,
    )?;
    save(
        &dir.join("WORK.debug.txt"),
        format!("{work:#?}\n").as_bytes(),
        s,
    )?;
    save(
        &dir.join("RETURN.json"),
        returned85(prefix, work, error).as_bytes(),
        s,
    )
}
fn success(
    spec: &StateSpec,
    root: &[u8],
    original: &LawCapsule33,
    program: &tree::Program,
    output: &Path,
    s: &mut ExtrasSummary,
) -> Result<()> {
    let dir = output.join(spec.name);
    directory(&dir)?;
    save(&dir.join("INTENT.json"), format!(
        "{{\"case_state\":{},\"path_length\":{},\"expected_rn_calls\":{},\"operation_limit\":14217,\"bit_limit\":64000000}}\n",
        quoted(spec.name), spec.path.len(), spec.scalar_calls).as_bytes(), s)?;
    let controller = walk(program, spec.path, s)?;
    let law = encode_law(root, original, controller, &dir, s)?;
    require(
        law.controller().tick == spec.tick
            && law.controller().history.len() == spec.observations
            && law.controller().pending.is_some() == spec.pending,
        "PREDECLARED_CONTROLLER_SHAPE",
    )?;
    let mut prefix = repr::Prefix85::default();
    let mut work = rn::Work::new(14_217, 64_000_000).map_err(|e| format!("{e:?}"))?;
    s.success85_attempted += 1;
    let result = repr::represent85(repr::Input85::SourceLaw(&law), &mut work, &mut prefix);
    if result.is_ok() {
        s.success85_returned += 1;
    }
    s.literal_attempted += work.attempted;
    s.literal_returned += work.returned;
    let error = result.as_ref().err().map(|e| format!("{e:?}"));
    // Complete returned vectors, errors and native Work precede all assertions.
    retain85(&dir, &prefix, &work, error, s)?;
    let value = result.map_err(|e| format!("UNEXPECTED_REPRESENT85:{e:?}"))?;
    require(
        prefix.trace().completed
            && work.attempted == spec.scalar_calls
            && work.returned == spec.scalar_calls
            && value.words()
                == prefix
                    .trace()
                    .candidate85_words
                    .as_ref()
                    .ok_or("NO_85_RETURN")?
            && core::ptr::eq(value.originating_law(), &law),
        "SUCCESS85_RETURN_CENSUS",
    )?;
    s.success85_qualified += 1;
    Ok(())
}
fn budget_refusal(
    root: &[u8],
    original: &LawCapsule33,
    program: &tree::Program,
    output: &Path,
    s: &mut ExtrasSummary,
) -> Result<()> {
    let dir = output.join("A_budget_refusal");
    directory(&dir)?;
    save(&dir.join("INTENT.json"), b"{\"operation_limit\":953,\"expected_attempted\":954,\"expected_returned\":953,\"state\":\"A_success_pending\"}\n", s)?;
    let c = walk(program, &A_PENDING, s)?;
    let law = encode_law(root, original, c, &dir, s)?;
    let mut prefix = repr::Prefix85::default();
    let mut work = rn::Work::new(953, 64_000_000).map_err(|e| format!("{e:?}"))?;
    s.budget_refusal_attempted += 1;
    let result = repr::represent85(repr::Input85::SourceLaw(&law), &mut work, &mut prefix);
    s.literal_attempted += work.attempted;
    s.literal_returned += work.returned;
    retain85(
        &dir,
        &prefix,
        &work,
        result.as_ref().err().map(|e| format!("{e:?}")),
        s,
    )?;
    require(
        matches!(result, Err(repr::Error::RN(rn::Error::OperationBudget))),
        "EXPECTED_OPERATION_BUDGET",
    )?;
    let t = prefix.trace();
    let c = t.current.as_ref().ok_or("MISSING_CURRENT_PREFIX")?;
    require(
        !t.completed
            && t.history_index_complete
            && work.attempted == 954
            && work.returned == 953
            && t.returned.len() == 1
            && t.returned[0].label == "SOURCE_PRIOR_FIRST"
            && c.label == "SOURCE_PAST_MATMUL"
            && c.tick == 0
            && c.output_index == 14
            && c.inner_index == 13
            && c.values.len() == 14
            && c.values.iter().all(|w| *w == 0)
            && c.accumulator == Some(0)
            && c.last_product == Some(0x3fd0_0000_0000_0000)
            && t.filtered_mass_words.is_none()
            && t.candidate85_words.is_none(),
        "BUDGET_RETURNED_PREFIX",
    )?;
    let scalar = c.scalar.as_ref().ok_or("MISSING_SCALAR_CALL")?;
    require(
        matches!(scalar.operator, repr::ScalarOperator::Add)
            && scalar.left == 0
            && scalar.right == 0x3fd0_0000_0000_0000
            && scalar.returned_word.is_none()
            && scalar.error == Some(rn::Error::OperationBudget),
        "BUDGET_FAILED_ADD_PREFIX",
    )?;
    s.budget_refusal_observed += 1;
    Ok(())
}
fn homogeneous_refusal(chart: &Chart33, output: &Path, s: &mut ExtrasSummary) -> Result<()> {
    let dir = output.join("B_homogeneous_refusal");
    directory(&dir)?;
    save(
        &dir.join("INTENT.json"),
        b"{\"expected\":\"HomogeneousTargetIsNotDeploymentBelief\",\"expected_rn_calls\":0}\n",
        s,
    )?;
    let (mass, b) = chart.words();
    let raw = mass
        .iter()
        .copied()
        .chain(core::iter::once(b))
        .flat_map(u64::to_le_bytes)
        .collect::<Vec<_>>();
    save(&dir.join("HOMOGENEOUS_ROOT.bin"), &raw, s)?;
    let mut prefix = repr::Prefix85::default();
    let mut work = rn::Work::new(14_217, 64_000_000).map_err(|e| format!("{e:?}"))?;
    s.homogeneous_refusal_attempted += 1;
    let result = repr::represent85(
        repr::Input85::HomogeneousChart(chart),
        &mut work,
        &mut prefix,
    );
    s.literal_attempted += work.attempted;
    s.literal_returned += work.returned;
    retain85(
        &dir,
        &prefix,
        &work,
        result.as_ref().err().map(|e| format!("{e:?}")),
        s,
    )?;
    require(
        matches!(
            result,
            Err(repr::Error::HomogeneousTargetIsNotDeploymentBelief)
        ) && work.attempted == 0
            && work.returned == 0
            && !prefix.trace().completed
            && prefix.trace().returned.is_empty()
            && prefix.trace().input.is_none()
            && prefix.trace().candidate85_words.is_none(),
        "EXPECTED_HOMOGENEOUS_REFUSAL",
    )?;
    let refused = prefix
        .trace()
        .refused_homogeneous
        .as_ref()
        .ok_or("MISSING_HOMOGENEOUS_WORDS")?;
    require(
        &refused.mass_words == mass && refused.independent_b_word == b,
        "HOMOGENEOUS_RAW_PREFIX",
    )?;
    s.homogeneous_refusal_observed += 1;
    Ok(())
}
fn fee_once(case: &str, law: &LawCapsule33, output: &Path, s: &mut ExtrasSummary) -> Result<()> {
    let dir = output.join("fee");
    directory(&dir)?;
    save(
        &dir.join("INTENT.json"),
        format!(
            "{{\"case\":{},\"calls\":1,\"scope\":\"edge_fee_only\"}}\n",
            quoted(case)
        )
        .as_bytes(),
        s,
    )?;
    let mut budget = fee::Budget::new().map_err(|e| format!("{e:?}"))?;
    let mut prefix = fee::Prefix::default();
    s.fee_attempted += 1;
    let result = fee::certify(law, &mut budget, &mut prefix);
    if result.is_ok() {
        s.fee_returned += 1;
    }
    save(
        &dir.join("PREFIX.debug.txt"),
        format!("{prefix:#?}\n").as_bytes(),
        s,
    )?;
    save(
        &dir.join("BUDGET.debug.txt"),
        format!("{budget:#?}\n").as_bytes(),
        s,
    )?;
    let decision = prefix
        .decision
        .map_or_else(|| "null".into(), |d| quoted(&format!("{d:?}")));
    let components = |d: &Option<crate::wide_dyadic::Dyadic>| {
        d.as_ref().map_or_else(
            || "null".into(),
            |v| {
                let (negative, exponent, limbs) = v.components();
                format!(
                    "{{\"negative\":{},\"exponent\":{},\"limbs_le\":{:?}}}",
                    negative, exponent, limbs
                )
            },
        )
    };
    save(&dir.join("RETURN.json"), format!(
        "{{\"complete\":{},\"error\":{},\"decision\":{},\"quantum_exponent\":{},\"sum\":{},\"lattice\":{},\"outer_attempted\":{},\"outer_returned\":{},\"rn_attempted\":{},\"rn_returned\":{},\"nested_exact_attempted\":{},\"nested_exact_returned\":{},\"scope\":\"edge_fee_only\",\"trace_or_NDU_identity\":false}}\n",
        prefix.completed, result.as_ref().err().map_or_else(|| "null".into(), |e| quoted(&format!("{e:?}"))),
        decision, prefix.common_exponent.map_or_else(|| "null".into(), |e| e.to_string()),
        components(&prefix.sum), components(&prefix.lattice_limit),
        budget.exact.operations_attempted, budget.exact.operations_returned,
        budget.literal.attempted, budget.literal.returned,
        budget.literal.exact.operations_attempted, budget.literal.exact.operations_returned
    ).as_bytes(), s)?;
    let certificate = result.map_err(|e| format!("UNEXPECTED_FEE_ERROR:{e:?}"))?;
    let expected = if case == CASE_A {
        fee::Decision::SufficientForIdenticalEdgeFeeWords
    } else {
        fee::Decision::NotEstablished
    };
    require(
        certificate.decision() == expected
            && prefix.completed
            && core::ptr::eq(certificate.originating_law(), law)
            && budget.exact.operations_attempted == 36
            && budget.exact.operations_returned == 36
            && budget.literal.attempted == 6
            && budget.literal.returned == 6
            && budget.literal.exact.operations_attempted == 18
            && budget.literal.exact.operations_returned == 18,
        "FEE_FIXED_EXPECTATION_CENSUS",
    )?;
    s.fee_qualified += 1;
    Ok(())
}

/// Called only after the one same-case compile/evaluate/wire is durable.
/// The harness authenticates root_capsule and the typed law/chart once. This
/// function reads that already returned Program; it never invokes the tree.
pub fn run_extras(
    case_name: &str,
    root_capsule: &[u8],
    law: &LawCapsule33,
    chart: &Chart33,
    program: &tree::Program,
    compile: &tree::CompilePrefix,
    output: &Path,
) -> Result<ExtrasSummary> {
    let mut s = ExtrasSummary::default();
    let dir = output.join("extras");
    directory(&dir)?;
    save(&dir.join("EXTRAS_START.json"), format!(
        "{{\"profile\":{},\"case\":{},\"new_tree_compile_calls\":0,\"new_tree_evaluate_calls\":0}}\n",
        quoted(PROFILE), quoted(case_name)).as_bytes(), &mut s)?;
    let result = (|| {
        let list = states(case_name)?;
        require(
            compile.complete
                && compile.error.is_none()
                && law.sources() == program.sources()
                && !program.nodes().is_empty()
                && root_capsule.len() == wire::ROOT_CAPSULE_BYTES,
            "COMPLETE_SAME_SOURCE_ROOT",
        )?;
        for spec in &list {
            success(spec, root_capsule, law, program, &dir, &mut s)?;
        }
        if case_name == CASE_A {
            budget_refusal(root_capsule, law, program, &dir, &mut s)?;
        } else {
            homogeneous_refusal(chart, &dir, &mut s)?;
        }
        fee_once(case_name, law, &dir, &mut s)?;
        require(
            s.success85_attempted == 3
                && s.success85_returned == 3
                && s.success85_qualified == 3
                && s.fee_attempted == 1
                && s.fee_returned == 1
                && s.fee_qualified == 1,
            "COMPLETE_FIXED_CALL_LIST",
        )?;
        s.complete = true;
        Ok(())
    })();
    // This final receipt includes incomplete counters on any ordinary Result.
    // A process abort or I/O failure is owned and reported by the outer owner.
    let receipt = format!(
        "{{\"schema\":\"hepta-public-extras-terminal-v1\",\"case\":{},\"complete\":{},\"error\":{},\"summary\":{},\"selected_slot_capsule_semantics\":true,\"original_table_key_constructor_equivalence\":false,\"private_input_or_quality_authority\":false}}\n",
        quoted(case_name), s.complete, result.as_ref().err().map_or_else(|| "null".into(), |e: &String| quoted(e)),
        summary_json(&s));
    save(&dir.join("EXTRAS_FINAL.json"), receipt.as_bytes(), &mut s)?;
    result?;
    Ok(s)
}
