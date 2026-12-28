//! Synthetic finite controls; real files/processes, no native model provider.
pub(super) use super::process_fixture::finish;
pub(super) use super::process_fixture::spawn;
use super::*;
use pretty_assertions::assert_eq;

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;

pub(super) type Store =
    crate::BudgetedFinalHoldoutCasStoreV1<crate::LockedFileFinalHoldoutCasStoreV1>;
pub(super) type Runner = ProductEvaluationRunnerV1<Store>;
pub(super) type Original = crate::LockedFileProductOriginalResultV1;

pub(super) struct Case {
    pub path: PathBuf,
}
impl Case {
    pub fn new(name: &str) -> Self {
        let root = std::env::var_os("HEPTA_RECOVERY_EVIDENCE_DIR")
            .map(PathBuf::from)
            .unwrap_or_else(|| {
                std::env::temp_dir().join(format!("hepta-recovery-{}", std::process::id()))
            });
        fs::create_dir_all(&root).expect("create control root");
        let path = root.join(name);
        fs::create_dir(&path).expect("fresh control directory; never overwrite old evidence");
        Self { path }
    }
    pub fn file(&self, name: &str) -> PathBuf {
        self.path.join(name)
    }
    pub fn risk(&self) -> crate::FinalHoldoutRiskPolicyV1 {
        crate::FinalHoldoutRiskPolicyV1::new(
            id(self
                .path
                .file_name()
                .expect("case name")
                .to_str()
                .expect("UTF8 case")),
            /*global_alpha_ppm*/ 100_000,
            digest("fixed-synthetic-recovery-protocol"),
        )
        .expect("risk policy")
    }
    pub fn policy(&self) -> crate::ProductOriginalResultPolicyV1 {
        crate::ProductOriginalResultPolicyV1::new(
            id("synthetic-provider"),
            digest("fixed-synthetic-execution-policy"),
            digest("fixed-synthetic-adapter"),
        )
        .expect("policy")
    }
    pub fn fence(&self, generation: u64) -> HoldoutWriterFenceV1 {
        HoldoutWriterFenceV1 {
            owner_id: id("control-owner"),
            generation,
            lease_digest: digest(&format!("control-lease-{generation}")),
        }
    }
    pub fn entries(&self, kind: &str) -> usize {
        match fs::read_to_string(self.file("provider-events.txt")) {
            Ok(text) => text.lines().filter(|line| line.starts_with(kind)).count(),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => 0,
            Err(error) => panic!("read provider journal: {error}"),
        }
    }
}

pub(super) fn write_retained(path: &Path, bytes: &[u8]) {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .expect("new evidence file");
    file.write_all(bytes).expect("write retained evidence");
    file.sync_all().expect("sync retained evidence");
}
pub(super) fn new_file(path: &Path) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)
        .expect("new owner file")
}
pub(super) fn existing_file(path: &Path) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .expect("existing owner file")
}
pub(super) fn freeze(f: &Fixture) -> ProductFrozenEvaluationPlanV1 {
    freeze_product_evaluation_plan_v1(
        f.cross_fold.clone(),
        f.roles.clone(),
        f.sources.clone(),
        &f.candidate_plan,
        &f.baseline_plan,
    )
    .expect("synthetic frozen plan")
}

#[derive(Clone, Copy)]
pub(super) enum Mode {
    Return,
    Forbidden,
    Error(ProductProviderErrorV1),
    Crash,
    Hold,
}
pub(super) struct ObservedProvider {
    pub inputs: Option<TemporalComparisonInputsV1>,
    pub manifest: Digest32,
    pub mode: Mode,
    pub path: PathBuf,
    pub binding: crate::ProductOriginalResultBindingV1,
}
impl ObservedProvider {
    fn event(&self, kind: &str) {
        let mut file = OpenOptions::new()
            .append(true)
            .create(true)
            .open(self.path.join("provider-events.txt"))
            .expect("provider journal");
        writeln!(file, "{kind} pid={}", std::process::id()).expect("provider event");
        file.sync_all().expect("sync provider event");
    }
}
impl FinalHoldoutProviderV1 for ObservedProvider {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        assert!(
            !matches!(self.mode, Mode::Forbidden),
            "historical branch called manifest"
        );
        self.event("manifest");
        Ok(self.manifest)
    }
    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        assert!(
            !matches!(self.mode, Mode::Forbidden),
            "historical branch called release"
        );
        let bytes = fs::read(self.path.join("original.bin")).expect("read actual claimed file");
        let state = crate::original_result_frames::replay(&self.binding, &bytes)
            .expect("valid durable claim bytes");
        let claim = state.claim.expect("claim exists before provider");
        assert_eq!(
            (claim.sequence, claim.record_digest, claim.use_digest),
            (
                receipt.sequence,
                receipt.record_digest,
                receipt.use_receipt.use_digest
            )
        );
        assert!(state.inputs.is_none());
        self.event("release");
        match self.mode {
            Mode::Error(error) => Err(error),
            Mode::Crash => std::process::exit(75),
            Mode::Hold => {
                write_retained(
                    &self.path.join("provider-entered"),
                    b"actual provider entry\n",
                );
                wait_for(&self.path.join("release-provider"));
                self.inputs.take().ok_or(ProductProviderErrorV1::Rejected)
            }
            Mode::Return => self.inputs.take().ok_or(ProductProviderErrorV1::Rejected),
            Mode::Forbidden => unreachable!("refused above"),
        }
    }
}

pub(super) struct Session {
    pub fixture: Fixture,
    pub plan: ProductFrozenEvaluationPlanV1,
    pub runner: Runner,
    pub original: Original,
    pub provider: ObservedProvider,
    pub policy: crate::ProductOriginalResultPolicyV1,
}
impl Session {
    pub fn fresh(case: &Case, mode: Mode) -> Self {
        let risk = case.risk();
        let store = crate::LockedFileFinalHoldoutCasStoreV1::create(
            new_file(&case.file("holdout.bin")),
            risk.binding(),
        )
        .expect("new locked holdout");
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            crate::BudgetedFinalHoldoutCasStoreV1::new(store, risk.clone()),
            risk.binding(),
            case.fence(/*generation*/ 1),
        )
        .expect("new budgeted owner");
        let runner = ProductEvaluationRunnerV1::new(owner);
        let mut fixture = fixture();
        let plan = freeze(&fixture);
        let policy = case.policy();
        let binding = runner
            .original_result_binding_v1(
                &plan,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                &policy,
            )
            .expect("actual runner binding");
        let original = Original::create(new_file(&case.file("original.bin")), binding.clone())
            .expect("new result");
        let mut saved = binding.namespace().as_array().to_vec();
        saved.extend_from_slice(binding.request_digest().as_array());
        write_retained(&case.file("binding.bin"), &saved);
        let provider = ObservedProvider {
            inputs: fixture.provider.inputs.take(),
            manifest: fixture.provider.manifest,
            mode,
            path: case.path.clone(),
            binding,
        };
        Self {
            fixture,
            plan,
            runner,
            original,
            provider,
            policy,
        }
    }
    pub fn recover(
        case: &Case,
        minimum: Option<crate::ProductOriginalResultAnchorV1>,
        generation: u64,
    ) -> Self {
        let risk = case.risk();
        let store = crate::LockedFileFinalHoldoutCasStoreV1::recover(
            existing_file(&case.file("holdout.bin")),
            risk.binding(),
            /*minimum*/ None,
        )
        .expect("cold holdout");
        let owner = FencedFinalHoldoutOwnerV1::recover(
            crate::BudgetedFinalHoldoutCasStoreV1::new(store, risk.clone()),
            risk.binding(),
            case.fence(generation),
        )
        .expect("recovered budgeted owner");
        let runner = ProductEvaluationRunnerV1::new(owner);
        let fixture = fixture();
        let plan = freeze(&fixture);
        let policy = case.policy();
        let binding = runner
            .original_result_binding_v1(
                &plan,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                &policy,
            )
            .expect("same actual binding");
        let original = Original::recover(
            existing_file(&case.file("original.bin")),
            binding.clone(),
            minimum,
        )
        .expect("cold original file");
        let provider = ObservedProvider {
            inputs: None,
            manifest: fixture.provider.manifest,
            mode: Mode::Forbidden,
            path: case.path.clone(),
            binding,
        };
        Self {
            fixture,
            plan,
            runner,
            original,
            provider,
            policy,
        }
    }
    pub fn evaluate(
        &mut self,
    ) -> Result<
        crate::ProductRecoverableTemporalReceiptV1,
        crate::ProductRecoverableEvaluationErrorV1,
    > {
        self.runner.evaluate_temporal_comparison_recoverable_v1(
            &self.plan,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            &self.policy,
            &mut self.original,
            &mut self.provider,
        )
    }
}

pub(super) fn wait_for(path: &Path) {
    let start = Instant::now();
    while !path.exists() {
        assert!(
            start.elapsed() < Duration::from_secs(15),
            "barrier timeout: {}",
            path.display()
        );
        std::thread::sleep(Duration::from_millis(10));
    }
}

// This entry point replays fixtures only inside product_runner_tests.
#[cfg(test)]
pub(super) fn child_main() {
    let path =
        PathBuf::from(std::env::var_os("HEPTA_RECOVERY_CHILD_CASE").expect("declared child case"));
    let mode = std::env::var("HEPTA_RECOVERY_CHILD_MODE").expect("declared child mode");
    let case = Case { path };
    match mode.as_str() {
        "raw-read" => {
            let saved = fs::read(case.file("binding.bin")).expect("retained original binding");
            assert_eq!(saved.len(), 64);
            let binding = crate::ProductOriginalResultBindingV1::new(
                Digest32::from_array(saved[..32].try_into().expect("namespace")),
                Digest32::from_array(saved[32..].try_into().expect("request")),
            )
            .expect("retained binding");
            let mut original =
                Original::recover(existing_file(&case.file("original.bin")), binding, None)
                    .expect("raw cold owner");
            let readback = original
                .read_original()
                .expect("no provider or evaluator constructed");
            write_retained(
                &case.file("raw-read-identity.txt"),
                format!("{:?}\n", readback.identity).as_bytes(),
            );
        }
        "recompute" => {
            let mut session = Session::recover(&case, None, /*generation*/ 1);
            let result = session.evaluate().expect("same original comparison");
            write_retained(
                &case.file("recompute-identity.txt"),
                format!("{:?}\n", result.original).as_bytes(),
            );
        }
        "provider-crash" | "held-provider" => {
            let provider_mode = if mode == "provider-crash" {
                Mode::Crash
            } else {
                Mode::Hold
            };
            let mut session = Session::fresh(&case, provider_mode);
            session.evaluate().expect("actual runner");
        }
        "consume-exit" | "claim-exit" | "result-exit" => {
            let mut session = Session::fresh(&case, Mode::Forbidden);
            let receipt = session
                .runner
                .holdout
                .consume(&session.plan.frozen_plan)
                .expect("real consumption");
            if mode == "consume-exit" {
                std::process::exit(73);
            }
            session
                .original
                .claim(&receipt, session.runner.holdout.anchor())
                .expect("real claim sync");
            if mode == "claim-exit" {
                std::process::exit(74);
            }
            session
                .original
                .store_original(
                    session
                        .provider
                        .inputs
                        .as_ref()
                        .expect("original fixture inputs"),
                )
                .expect("real result sync");
            std::process::exit(76);
        }
        _ => panic!("unknown finite child action"),
    }
}
