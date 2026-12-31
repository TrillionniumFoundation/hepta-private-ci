use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::ContractRegistryV1;
use codex_hepta_types::NumericProfileDefinitionV1;
use codex_hepta_types::NumericProfileV1;
use codex_hepta_types::NumericSignalSchemaV1;
use codex_hepta_types::NumericSignalV1;
use codex_hepta_types::RegistryDefinitionV1;
use codex_hepta_types::RegistryKindV1;
use codex_hepta_types::SignalUnitV1;

use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::scope;
use crate::*;

pub(super) type Run = CellPopulationRunV1<FileAnchorWitnessStore, HcsnRegisteredNumeric32KernelV1>;
pub(super) type Definition = CellDefinitionV1<HcsnRegisteredNumeric32KernelV1>;
static NEXT: AtomicU64 = AtomicU64::new(0);

pub(super) struct Fixture(pub(super) PathBuf);

impl Fixture {
    pub(super) fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-hcsn-ingress-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&root));
        Self(root)
    }

    pub(super) fn file(&self, name: &str) -> File {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(self.0.join(name)),
        )
    }

    pub(super) fn bytes(&self) -> (Vec<u8>, Vec<u8>) {
        (
            checked(fs::read(self.0.join("journal"))),
            checked(fs::read(self.0.join("witness"))),
        )
    }

    pub(super) fn open(&self, definition: Definition) -> Run {
        let witness = checked(FileAnchorWitnessStore::open(
            self.file("witness"),
            JournalScope {
                scope_digest: d("registered-ingress-journal"),
                objective_digest: d("owner"),
            },
            checked(Generation::new(/*value*/ 1)),
            /*max_records*/ 64,
        ));
        checked(CellPopulationRunV1::open_with_kernel(
            self.file("journal"),
            witness,
            vec![CellJournalPartitionV1 {
                scope: scope("run1"),
                definition,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }],
            /*max_records*/ 64,
        ))
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub(super) fn normalization() -> RegistryDefinitionV1 {
    checked(RegistryDefinitionV1::new(
        RegistryKindV1::Normalization,
        id("normalization:hcsn-numeric32-fixture"),
        /*version*/ 1,
        "dimensionless numeric32; each coordinate in [-1,1]; no clipping",
    ))
}

pub(super) fn registry() -> Arc<ContractRegistryV1> {
    let normalization = normalization();
    let schema = checked(HcsnNumeric32ProfileV1::schema_definition(
        normalization.digest(),
    ));
    Arc::new(checked(ContractRegistryV1::new_with_numeric_profiles(
        vec![normalization, schema],
        [
            NumericProfileV1::SignedQ24NearestTiesEven,
            NumericProfileV1::SignedQ32NearestTiesEven,
            NumericProfileV1::HnmfPpmTowardZero,
        ]
        .into_iter()
        .map(NumericProfileDefinitionV1::canonical)
        .collect::<Result<_, _>>()
        .unwrap_or_else(|error| panic!("profiles: {error:?}")),
    )))
}

pub(super) fn profile() -> HcsnNumeric32ProfileV1 {
    checked(HcsnNumeric32ProfileV1::bind(
        registry(),
        normalization().digest(),
    ))
}

pub(super) fn original_definition() -> CellDefinitionV1<HcsnLeasedConfigV1> {
    let mut base = definition();
    let dense = || {
        checked(HcsnLeasedDenseV1::new(
            /*columns*/ 4,
            vec![0.0; 16],
            vec![0.0; 4],
        ))
    };
    let model = checked(HcsnLeasedModelV1::new(
        checked(HcsnLeasedDenseV1::new(
            /*columns*/ 32,
            vec![0.0; 128],
            vec![0.0; 4],
        )),
        vec![HcsnLeasedBlockV1 {
            drive: dense(),
            time: dense(),
            gate: dense(),
            out: dense(),
        }],
        HcsnLeasedDynamicsV1 {
            dt_min: 0.01,
            dt_max: 1.0,
            rms_epsilon: 1e-8,
            initial_boundary: 0.5,
            initial_ready: 0.5,
            residual_scale: 1.0,
        },
        vec![0.0; 28 * 11],
        std::array::from_fn(|index| (index + 1) as f64),
        [1.0 / 15.0; 15],
        HcsnLeasedReceiptModeV1::Disabled,
    ));
    let native = checked(HcsnLeasedConfigV1::new(
        model,
        normalization().digest(),
        base.runtime.generation,
    ));
    base.runtime.native_config_digest = native.digest();
    base.runtime.normalization_digest = normalization().digest();
    base.runtime.encoder_digest = hcsn_leased_numeric32_encoder_digest_v1();
    base.runtime.weights_digest = native.model().digest();
    base.runtime.head_digest = native.model().readout_digest();
    base.runtime.state_width = 32;
    base.runtime.input_feature_dimension = 32;
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: d("registered-input-candidate"),
        state_schema_digest: d("hcsn-leased-checkpoint-v1"),
        runtime: base.runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: HCSN_NUMERIC32_EVENT_BYTES_V1,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

pub(super) fn definition_for(profile: &HcsnNumeric32ProfileV1) -> Definition {
    checked(HcsnRegisteredNumeric32KernelV1::bind_definition(
        original_definition(),
        profile.clone(),
    ))
}

pub(super) fn signal(profile: NumericProfileV1) -> NumericSignalV1 {
    let limit = profile.scale() as i64;
    NumericSignalV1 {
        schema: NumericSignalSchemaV1 {
            profile,
            unit: SignalUnitV1::Dimensionless,
            shape: vec![32],
            minimum_raw: -limit,
            maximum_raw: limit,
            normalization_digest: normalization().digest(),
        },
        values: vec![0; 32],
    }
}

pub(super) fn event(
    profile: &HcsnNumeric32ProfileV1,
    source: &NumericSignalV1,
    fact: Digest32,
) -> HcsnNumeric32BoundInputV1 {
    let mut original = input("run1");
    original.observation.clear();
    checked(profile.bind_input(original, source, fact))
}

pub(super) fn staged(outcome: HcsnNumeric32StageV1) -> HcsnNumeric32StagedV1 {
    match outcome {
        HcsnNumeric32StageV1::Prepared(value) => *value,
        HcsnNumeric32StageV1::Replayed(_) => panic!("unexpected committed fixture"),
    }
}
