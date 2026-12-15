//! Small real-file compatibility fixtures, not native model loading evidence.

use super::*;
use crate::PftParameterShardV1;
use crate::encode_pft_parameter_shards_v1;
use crate::test_support::FixtureValue;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct Fixture {
    binding: PftBoundaryBindingV1,
    layouts: Vec<PftParameterShardSpecV1>,
    manifest: Vec<u8>,
    payloads: Vec<Vec<u8>>,
    paths: Vec<PathBuf>,
}

impl Fixture {
    fn new() -> Self {
        let digest = Digest32::of_bytes(b"storage fixture, not service admission");
        let binding = PftBoundaryBindingV1 {
            operation_id: StableId::new("parameter-storage-fixture").fixture("id"),
            request_digest: digest,
            training_code_digest: digest,
            runtime_tuple_digest: digest,
            graph_digest: digest,
            variable_metric_digest: digest,
            residual_metric_digest: digest,
            variable_layout_digest: digest,
            batch_measure_digest: digest,
            base_checkpoint_digest: digest,
            dataset_digest: digest,
            boundary_digest: digest,
            target_generation: Generation::new(/*value*/ 7).fixture("generation"),
            outer_step_budget: 1,
            logical_owners: 3,
            trainable_parameters: 5,
        };
        let payloads = vec![
            [1.25_f32, -2.0]
                .into_iter()
                .flat_map(f32::to_le_bytes)
                .collect(),
            [3.5_f64, 0.0]
                .into_iter()
                .flat_map(f64::to_le_bytes)
                .collect(),
            7.0_f64.to_le_bytes().to_vec(),
        ];
        let layouts: Vec<_> = (0..3)
            .map(|owner| PftParameterShardSpecV1 {
                owner,
                parameters: if owner == 2 { 1 } else { 2 },
                encoding: if owner == 0 {
                    PftParameterEncodingV1::Float32LittleEndian
                } else {
                    PftParameterEncodingV1::Float64LittleEndian
                },
                layout_digest: Digest32::of_bytes(&[owner as u8, 9]),
            })
            .collect();
        let shards: Vec<_> = layouts
            .iter()
            .zip(&payloads)
            .map(|(spec, bytes)| PftParameterShardV1 {
                spec: spec.clone(),
                bytes_digest: Digest32::of_bytes(bytes),
            })
            .collect();
        let manifest = encode_pft_parameter_shards_v1(&binding, &shards).fixture("manifest");
        let process = std::process::id();
        let sequence = NEXT.fetch_add(1, Ordering::Relaxed);
        let time = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .fixture("clock")
            .as_nanos();
        let paths = (0..3)
            .map(|owner| {
                std::env::temp_dir().join(format!(
                    "hepta-pft-storage-{process}-{time}-{sequence}-{owner}"
                ))
            })
            .collect();
        Self {
            binding,
            layouts,
            manifest,
            payloads,
            paths,
        }
    }

    fn destinations(&self) -> Vec<CreateOnlyArtifactFile> {
        self.paths
            .iter()
            .map(|p| CreateOnlyArtifactFile::create(p).fixture("create-only file"))
            .collect()
    }

    fn sources(&self) -> Vec<File> {
        self.paths
            .iter()
            .map(|p| File::open(p).fixture("read-only reopen"))
            .collect()
    }

    fn retain(&self) -> PftParameterShardRetentionReceiptV1 {
        let payloads: Vec<_> = self.payloads.iter().map(Vec::as_slice).collect();
        retain_pft_parameter_shards_v1(
            &self.binding,
            &self.layouts,
            &self.manifest,
            &payloads,
            self.destinations(),
        )
        .fixture("retain complete bytes")
    }

    fn load(
        &self,
        receipt: &PftParameterShardRetentionReceiptV1,
    ) -> Result<LoadedPftParameterShardsV1, PftParameterShardStorageErrorV1> {
        load_pft_parameter_shards_v1(
            &self.binding,
            &self.layouts,
            &self.manifest,
            receipt,
            self.sources(),
            /*max_total_payload_bytes*/ 32,
        )
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        for path in &self.paths {
            let _ = fs::remove_file(path);
        }
    }
}

#[test]
fn complete_real_files_reopen_with_exact_external_receipt() {
    let fixture = Fixture::new();
    let receipt = fixture.retain();
    assert_eq!(
        receipt,
        PftParameterShardRetentionReceiptV1 {
            binding: fixture.binding.clone(),
            manifest_digest: Digest32::of_bytes(&fixture.manifest),
        }
    );
    let loaded = fixture
        .load(&receipt)
        .fixture("cold read through actual storage");
    assert_eq!(loaded.payloads(), fixture.payloads);
    assert_eq!(loaded.verified().manifest_digest(), receipt.manifest_digest);
    assert_eq!(
        loaded
            .verified()
            .shards()
            .iter()
            .map(|s| s.spec.clone())
            .collect::<Vec<_>>(),
        fixture.layouts
    );
}

#[test]
fn last_payload_corruption_prevents_every_file_write() {
    let fixture = Fixture::new();
    let mut bad = fixture.payloads.clone();
    bad[2][0] ^= 1;
    let references: Vec<_> = bad.iter().map(Vec::as_slice).collect();
    let result = retain_pft_parameter_shards_v1(
        &fixture.binding,
        &fixture.layouts,
        &fixture.manifest,
        &references,
        fixture.destinations(),
    );
    assert_eq!(
        result,
        Err(PftParameterShardStorageErrorV1::Parameters(
            PftParameterShardErrorV1::PayloadMismatch
        ))
    );
    assert_eq!(
        fixture
            .paths
            .iter()
            .map(|p| fs::metadata(p).fixture("metadata").len())
            .collect::<Vec<_>>(),
        vec![0, 0, 0]
    );
}

#[test]
fn partial_write_interference_returns_no_complete_receipt() {
    let fixture = Fixture::new();
    let destinations = fixture.destinations();
    fs::write(&fixture.paths[1], b"interference after create").fixture("interference");
    let references: Vec<_> = fixture.payloads.iter().map(Vec::as_slice).collect();
    assert_eq!(
        retain_pft_parameter_shards_v1(
            &fixture.binding,
            &fixture.layouts,
            &fixture.manifest,
            &references,
            destinations
        ),
        Err(PftParameterShardStorageErrorV1::Storage(
            ArtifactStorageError::Indeterminate
        ))
    );
    assert_eq!(
        fs::read(&fixture.paths[0]).fixture("first file"),
        fixture.payloads[0]
    );
    assert_eq!(
        fs::read(&fixture.paths[1]).fixture("interfered file"),
        b"interference after create"
    );
    assert_eq!(
        fs::read(&fixture.paths[2]).fixture("unwritten file"),
        Vec::<u8>::new()
    );
}

#[test]
fn rejects_external_receipt_job_generation_and_layout_rebinding() {
    let fixture = Fixture::new();
    let receipt = fixture.retain();
    let mut wrong_receipt = receipt.clone();
    wrong_receipt.manifest_digest = Digest32::of_bytes(b"different manifest");
    assert_eq!(
        fixture.load(&wrong_receipt).err(),
        Some(PftParameterShardStorageErrorV1::ReceiptMismatch)
    );
    for change in 0..3 {
        let mut binding = fixture.binding.clone();
        match change {
            0 => binding.operation_id = StableId::new("another-job").fixture("id"),
            1 => binding.request_digest = Digest32::of_bytes(b"another request"),
            _ => binding.target_generation = Generation::new(/*value*/ 8).fixture("generation"),
        }
        assert_eq!(
            load_pft_parameter_shards_v1(
                &binding,
                &fixture.layouts,
                &fixture.manifest,
                &receipt,
                fixture.sources(),
                /*max_total_payload_bytes*/ 32
            )
            .err(),
            Some(PftParameterShardStorageErrorV1::ReceiptMismatch)
        );
    }
    let mut layouts = fixture.layouts.clone();
    layouts[0].layout_digest = Digest32::of_bytes(b"different independent layout");
    assert_eq!(
        load_pft_parameter_shards_v1(
            &fixture.binding,
            &layouts,
            &fixture.manifest,
            &receipt,
            fixture.sources(),
            /*max_total_payload_bytes*/ 32
        )
        .err(),
        Some(PftParameterShardStorageErrorV1::Parameters(
            PftParameterShardErrorV1::LayoutMismatch
        ))
    );
}

#[test]
fn rejects_real_file_mutation_truncation_and_growth() {
    for variant in 0..3 {
        let fixture = Fixture::new();
        let receipt = fixture.retain();
        let mut changed = fixture.payloads[1].clone();
        let expected = match variant {
            0 => {
                changed[0] ^= 1;
                PftParameterShardStorageErrorV1::Parameters(
                    PftParameterShardErrorV1::PayloadMismatch,
                )
            }
            1 => {
                changed.pop();
                PftParameterShardStorageErrorV1::Storage(ArtifactStorageError::PayloadMismatch)
            }
            _ => {
                changed.push(0);
                PftParameterShardStorageErrorV1::Storage(ArtifactStorageError::PayloadMismatch)
            }
        };
        fs::write(&fixture.paths[1], changed).fixture("actual file mutation");
        assert_eq!(fixture.load(&receipt).err(), Some(expected));
    }
}

#[test]
fn total_owned_byte_budget_and_owner_coverage_are_enforced() {
    let fixture = Fixture::new();
    let receipt = fixture.retain();
    assert_eq!(
        load_pft_parameter_shards_v1(
            &fixture.binding,
            &fixture.layouts,
            &fixture.manifest,
            &receipt,
            fixture.sources(),
            /*max_total_payload_bytes*/ 31
        )
        .err(),
        Some(PftParameterShardStorageErrorV1::TotalPayloadCapacity)
    );
    let mut sources = fixture.sources();
    sources.pop();
    assert_eq!(
        load_pft_parameter_shards_v1(
            &fixture.binding,
            &fixture.layouts,
            &fixture.manifest,
            &receipt,
            sources,
            /*max_total_payload_bytes*/ 32
        )
        .err(),
        Some(PftParameterShardStorageErrorV1::Coverage)
    );
    let mut sources = fixture.sources();
    sources.swap(0, 2);
    assert_eq!(
        load_pft_parameter_shards_v1(
            &fixture.binding,
            &fixture.layouts,
            &fixture.manifest,
            &receipt,
            sources,
            /*max_total_payload_bytes*/ 32
        )
        .err(),
        Some(PftParameterShardStorageErrorV1::Parameters(
            PftParameterShardErrorV1::PayloadMismatch
        ))
    );
}

#[test]
fn invalid_owner_limit_cannot_write_admitted_files() {
    let fixture = Fixture::new();
    let mut invalid = fixture.binding.clone();
    invalid.logical_owners = 17;
    let references: Vec<_> = fixture.payloads.iter().map(Vec::as_slice).collect();
    assert!(
        retain_pft_parameter_shards_v1(
            &invalid,
            &fixture.layouts,
            &fixture.manifest,
            &references,
            fixture.destinations()
        )
        .is_err()
    );
    assert_eq!(
        fixture
            .paths
            .iter()
            .map(|p| fs::metadata(p).fixture("metadata").len())
            .collect::<Vec<_>>(),
        vec![0, 0, 0]
    );
}
