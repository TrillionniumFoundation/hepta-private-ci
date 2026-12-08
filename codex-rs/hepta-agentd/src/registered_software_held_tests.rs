//! Explicit opt-in transport mechanics. The three private dummy modules below
//! write a marker only; no registered task, model, permission or label is used.
use super::*;
use codex_hepta_contracts::FinalUseBinding;
use pretty_assertions::assert_eq;

fn mechanism_worker(python:&std::path::Path,root:&std::path::Path) -> SemanticPredictionResultV1<HeldRegisteredSoftwareV1> {
    std::fs::create_dir(root)?;
    let project=root.join("project");let module=project.join("experiments/verification_cell_verify1");
    std::fs::create_dir_all(&module)?;
    let source=b"from pathlib import Path\nPath('effect-marker').write_text('dummy transport only')\n";
    std::fs::write(project.join("experiments/__init__.py"),b"")?;
    std::fs::write(module.join("__init__.py"),b"")?;
    std::fs::write(module.join("software_action.py"),source)?;
    let names=["experiments/__init__.py","experiments/verification_cell_verify1/__init__.py","experiments/verification_cell_verify1/software_action.py"];
    let sources=names.into_iter().map(|name|Ok((PathBuf::from(name),Digest32::of_bytes(&std::fs::read(project.join(name))?))))
        .collect::<SemanticPredictionResultV1<BTreeMap<_,_>>>()?;
    let workload=root.join("workload.json");std::fs::write(&workload,b"{}")?;
    let attempts=root.join("attempts");std::fs::create_dir(&attempts)?;
    let request=RegisteredSoftwareActionRequestV1 {schema:"hepta.registered-software-action.v1".into(),run_id:"transport-only".into(),
        action_id:"dummy".into(),episode_id:"dummy".into(),candidate_id:"program.left".into(),
        public_evidence_sha256:Digest32::of_bytes(b"dummy").to_string(),policy_receipt_sha256:Digest32::of_bytes(b"no actual Decision").to_string()};
    let provenance=b"mechanism-only, no actual source or learned action";
    let basis=RegisteredExecutionBasisV1::ResearchLearnedDecision {plan:Digest32::of_bytes(provenance),workload:Digest32::of_bytes(b"{}")};
    let binding=FinalUseBinding {subject_id:"dummy".into(),destination_id:"no-real-program".into(),
        request_sha256:Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(&request)?)?).into_array(),
        scope_sha256:basis.effect_scope().into_array(),payload_sha256:Digest32::of_bytes(b"dummy").into_array()};
    let staged=stage_registered_process(&RegisteredSoftwareProcessConfigV1 {python:python.to_path_buf(),project_root:project,
        workload,attempts_root:attempts,maximum_elapsed:Duration::from_secs(5)},RegisteredProcessSourceV1 {
        request:&request,binding:&binding,semantic:provenance,basis,provenance,sources:&sources})?;
    staged.prepare_held(&sources)
}

#[test]
#[ignore = "explicit HEPTA_RESEARCH_HELD_PROGRAM_PYTHON; three transport-only Python children"]
fn fixed_bootstrap_blocks_task_import_until_complete_header_and_eof() -> SemanticPredictionResultV1<()> {
    let python=PathBuf::from(std::env::var_os("HEPTA_RESEARCH_HELD_PROGRAM_PYTHON").ok_or("explicit Python path required")?);
    if !python.is_absolute() {return Err("absolute opt-in Python required".into());}
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    for length in [0_usize,31,65] {
        let mut worker=mechanism_worker(&python,&base.join(format!("word-{length}")))?;
        worker.require_prepared()?;
        while !worker.path.join("HOLD-READY.json").exists() {
            if worker.probe_unreaped()? || worker.started.elapsed()>=Duration::from_secs(4) {return Err("dummy bootstrap did not reach held input".into());}
            std::thread::sleep(Duration::from_millis(5));
        }
        assert!(!worker.path.join("effect-marker").exists());
        let path=worker.path.clone();
        if length==0 {drop(worker);assert!(!path.join("effect-marker").exists());continue;}
        // This direct private pipe write is a test of the bootstrap protocol,
        // explicitly not the product's opaque live FinalUse dispatch path.
        let header=format!("{}\n",Digest32::from_array(worker.binding.request_sha256));
        worker.stdin.take().ok_or("dummy input missing")?.write_all(&header.as_bytes()[..length])?;
        while !worker.probe_unreaped()? {
            if worker.started.elapsed()>=Duration::from_secs(4) {return Err("dummy child did not terminate".into());}
            std::thread::sleep(Duration::from_millis(5));
        }
        // No product dispatch witness exists in this protocol fixture. The
        // original child status still survives that terminal/archive refusal.
        let completed=worker.finish();let report=completed.report();
        assert_eq!((report["original_exit_code"].as_i64().map(|code|code==0),path.join("effect-marker").exists(),report["cleanup"]["group_absence_observed"].as_bool()),
            (Some(length==65),length==65,Some(true)));
        assert!(completed.checked_original().is_err());
        let raw:serde_json::Value=serde_json::from_slice(&completed.original_bytes()?)?;
        assert_eq!(raw["report"]["original_exit_code"],report["original_exit_code"]);
    }Ok(())
}
