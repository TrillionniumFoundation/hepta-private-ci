use super::*;
use crate::encode_pft_parameter_shards_v1;
use crate::test_support::FixtureValue;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::os::unix::fs::symlink;
use std::process::Command;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static COUNTER: AtomicU64 = AtomicU64::new(0);

struct Root(PathBuf);

impl Root {
    fn new() -> Self {
        let sequence = COUNTER.fetch_add(1, Ordering::Relaxed);
        let process = std::process::id();
        let time = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .fixture("fixture clock")
            .as_nanos();
        let root = std::env::temp_dir().join(format!("pft-shards-{process}-{time}-{sequence}"));
        fs::create_dir(&root).fixture("create-only isolated fixture root");
        Self(root)
    }
}

impl Drop for Root {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

struct Fixture {
    binding: PftBoundaryBindingV1,
    shards: Vec<PftParameterShardV1>,
    data: Vec<Vec<u8>>,
    manifest: Vec<u8>,
}

impl Fixture {
    fn new() -> Self {
        let digest = Digest32::of_bytes(b"isolated fixture identity, not production authority");
        let binding = PftBoundaryBindingV1 {
            operation_id: StableId::new("storage-fixture").fixture("fixture id"),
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
            target_generation: Generation::new(1).fixture("fixture generation"),
            outer_step_budget: 2,
            logical_owners: 2,
            trainable_parameters: 5,
        };
        let data = vec![vec![3; 12], vec![7; 16]];
        let shards = [
            (3, PftParameterEncodingV1::Float32LittleEndian),
            (2, PftParameterEncodingV1::Float64LittleEndian),
        ]
        .into_iter()
        .enumerate()
        .map(|(owner, (parameters, encoding))| PftParameterShardV1 {
            spec: PftParameterShardSpecV1 {
                owner: owner as u32,
                parameters,
                encoding,
                layout_digest: Digest32::of_bytes(&[owner as u8, 91]),
            },
            bytes_digest: Digest32::of_bytes(&data[owner]),
        })
        .collect::<Vec<_>>();
        let manifest =
            encode_pft_parameter_shards_v1(&binding, &shards).fixture("fixture manifest");
        Self {
            binding,
            shards,
            data,
            manifest,
        }
    }

    fn pin(&self) -> Digest32 {
        Digest32::of_bytes(&self.manifest)
    }

    fn layouts(&self) -> Vec<PftParameterShardSpecV1> {
        self.shards.iter().map(|shard| shard.spec.clone()).collect()
    }

    fn payloads(&self) -> Vec<PftParameterShardPayloadV1<'_>> {
        self.data
            .iter()
            .enumerate()
            .map(|(owner, bytes)| PftParameterShardPayloadV1 {
                owner: owner as u32,
                bytes,
            })
            .collect()
    }

    fn proof(&self) -> VerifiedPftParameterShardsV1 {
        let mut cursors: Vec<_> = self.data.iter().map(Cursor::new).collect();
        let mut readers: Vec<_> = cursors
            .iter_mut()
            .enumerate()
            .map(|(owner, reader)| PftParameterShardReaderV1 {
                owner: owner as u32,
                reader,
            })
            .collect();
        verify_pft_parameter_shards_v1(&self.binding, &self.layouts(), &self.manifest, &mut readers)
            .fixture("verified fixture streams")
    }

    fn persist(
        &self,
        root: &Path,
    ) -> Result<PersistedPftParameterShardsV1, PftParameterShardStorageErrorV1> {
        persist_pft_parameter_shards_v1(root, &self.proof(), &self.manifest, &self.payloads())
    }

    fn load(
        &self,
        root: &Path,
    ) -> Result<LoadedPftParameterShardsV1, PftParameterShardStorageErrorV1> {
        load_pft_parameter_shards_v1(
            root,
            self.pin(),
            &self.binding,
            &self.layouts(),
            &self.manifest,
        )
    }
}

#[test]
fn complete_bytes_replay_and_cold_snapshot_are_exact_and_non_authorizing() {
    let fixture = Fixture::new();
    let root = Root::new();
    let first = fixture.persist(&root.0).fixture("first durable write");
    assert_eq!(fixture.persist(&root.0).fixture("idempotent replay"), first);
    assert_eq!(
        first,
        PersistedPftParameterShardsV1 {
            manifest_digest: fixture.pin(),
            shards: 2,
            encoded_bytes: 28,
            authority: AuthorityPosture::DENY_ALL,
        }
    );
    let loaded = fixture.load(&root.0).fixture("cold read");
    assert_eq!(loaded.payloads(), fixture.data);
    assert_eq!(loaded.verified().shards(), fixture.shards);
    fs::write(
        root.0.join(shard_path(fixture.pin(), &fixture.shards[0])),
        b"changed",
    )
    .fixture("simulate post-read disk corruption");
    assert_eq!(loaded.payloads(), fixture.data);
    assert!(fixture.load(&root.0).is_err());
}

#[test]
fn rejected_manifest_coverage_and_payload_leave_no_storage_side_effect() {
    let fixture = Fixture::new();
    let proof = fixture.proof();
    let root = Root::new();
    let mut changed = fixture.manifest.clone();
    changed[0] ^= 1;
    assert_eq!(
        persist_pft_parameter_shards_v1(&root.0, &proof, &changed, &fixture.payloads()).err(),
        Some(PftParameterShardStorageErrorV1::Shards(
            PftParameterShardErrorV1::PayloadMismatch
        ))
    );
    for owners in [vec![0], vec![0, 0], vec![1, 0], vec![0, 1, 2]] {
        let payloads: Vec<_> = owners
            .into_iter()
            .map(|owner| PftParameterShardPayloadV1 {
                owner,
                bytes: &fixture.data[0],
            })
            .collect();
        assert_eq!(
            persist_pft_parameter_shards_v1(&root.0, &proof, &fixture.manifest, &payloads).err(),
            Some(PftParameterShardStorageErrorV1::Shards(
                PftParameterShardErrorV1::ReaderCoverage
            ))
        );
    }
    let changed = vec![0; 12];
    let mut payloads = fixture.payloads();
    payloads[0].bytes = &changed;
    assert_eq!(
        persist_pft_parameter_shards_v1(&root.0, &proof, &fixture.manifest, &payloads).err(),
        Some(PftParameterShardStorageErrorV1::Shards(
            PftParameterShardErrorV1::PayloadMismatch
        ))
    );
    assert_eq!(
        fs::read_dir(&root.0).fixture("fixture directory").count(),
        0
    );
}

#[test]
fn existing_changed_short_and_extra_payloads_fail_without_overwrite() {
    let fixture = Fixture::new();
    for bad in [vec![9; 12], vec![3; 11], vec![3; 13]] {
        let root = Root::new();
        fixture.persist(&root.0).fixture("initial write");
        let path = root.0.join(shard_path(fixture.pin(), &fixture.shards[0]));
        fs::write(&path, &bad).fixture("alter fixture bytes");
        assert!(fixture.persist(&root.0).is_err());
        assert!(fixture.load(&root.0).is_err());
        assert_eq!(fs::read(path).fixture("unchanged bad file"), bad);
    }
}

#[test]
fn missing_shards_and_untrusted_external_descriptor_fail_closed() {
    let fixture = Fixture::new();
    let root = Root::new();
    fixture.persist(&root.0).fixture("initial write");
    let mut layouts = fixture.layouts();
    layouts[0].layout_digest = Digest32::of_bytes(b"different admitted layout");
    assert_eq!(
        load_pft_parameter_shards_v1(
            &root.0,
            fixture.pin(),
            &fixture.binding,
            &layouts,
            &fixture.manifest
        )
        .err(),
        Some(PftParameterShardStorageErrorV1::Shards(
            PftParameterShardErrorV1::LayoutMismatch
        ))
    );
    assert_eq!(
        load_pft_parameter_shards_v1(
            &root.0,
            Digest32::of_bytes(b"foreign pin"),
            &fixture.binding,
            &fixture.layouts(),
            &fixture.manifest
        )
        .err(),
        Some(PftParameterShardStorageErrorV1::Shards(
            PftParameterShardErrorV1::PayloadMismatch
        ))
    );
    let mut binding = fixture.binding.clone();
    binding.base_checkpoint_digest = Digest32::of_bytes(b"foreign parent");
    assert_eq!(
        load_pft_parameter_shards_v1(
            &root.0,
            fixture.pin(),
            &binding,
            &fixture.layouts(),
            &fixture.manifest
        )
        .err(),
        Some(PftParameterShardStorageErrorV1::Shards(
            PftParameterShardErrorV1::BindingMismatch
        ))
    );
    fs::remove_file(root.0.join(shard_path(fixture.pin(), &fixture.shards[1])))
        .fixture("remove a shard");
    assert_eq!(
        fixture.load(&root.0).err(),
        Some(PftParameterShardStorageErrorV1::Storage(
            ArtifactStorageError::Io(io::ErrorKind::NotFound)
        ))
    );
}

#[test]
fn static_symlinks_and_nonregular_partial_progress_never_get_a_receipt() {
    let fixture = Fixture::new();
    let root = Root::new();
    let foreign = Root::new();
    symlink(&foreign.0, root.0.join(bundle_path(fixture.pin()))).fixture("bundle symlink");
    assert_eq!(
        fixture.persist(&root.0).err(),
        Some(PftParameterShardStorageErrorV1::Storage(
            ArtifactStorageError::PathEscape
        ))
    );
    assert_eq!(
        fs::read_dir(&foreign.0)
            .fixture("foreign directory")
            .count(),
        0
    );
    fs::remove_file(root.0.join(bundle_path(fixture.pin()))).fixture("remove test symlink");
    fixture.persist(&root.0).fixture("valid write");
    let path = root.0.join(shard_path(fixture.pin(), &fixture.shards[0]));
    fs::remove_file(&path).fixture("remove fixture leaf");
    let foreign_file = foreign.0.join("bytes");
    fs::write(&foreign_file, &fixture.data[0]).fixture("foreign bytes");
    symlink(&foreign_file, &path).fixture("leaf symlink");
    assert_eq!(
        fixture.load(&root.0).err(),
        Some(PftParameterShardStorageErrorV1::Storage(
            ArtifactStorageError::PathEscape
        ))
    );
    assert_eq!(
        fixture.persist(&root.0).err(),
        Some(PftParameterShardStorageErrorV1::Storage(
            ArtifactStorageError::PathEscape
        ))
    );
    assert_eq!(
        fs::read(foreign_file).fixture("foreign unchanged"),
        fixture.data[0]
    );
    let partial = Root::new();
    fs::create_dir(partial.0.join(bundle_path(fixture.pin()))).fixture("partial bundle");
    fs::create_dir(
        partial
            .0
            .join(shard_path(fixture.pin(), &fixture.shards[1])),
    )
    .fixture("blocked second shard");
    assert_eq!(
        fixture.persist(&partial.0).err(),
        Some(PftParameterShardStorageErrorV1::Storage(
            ArtifactStorageError::NotRegular
        ))
    );
    assert_eq!(
        fs::read(
            partial
                .0
                .join(shard_path(fixture.pin(), &fixture.shards[0]))
        )
        .fixture("first immutable orphan"),
        fixture.data[0]
    );
}

#[test]
fn a_fresh_process_cold_reads_using_an_external_pin_only() {
    let fixture = Fixture::new();
    let root = Root::new();
    fixture.persist(&root.0).fixture("parent process persist");
    let output = Command::new(std::env::current_exe().fixture("current test executable"))
        .args([
            "--exact",
            "pft_parameter_shard_storage::tests::cold_process_helper",
            "--ignored",
            "--nocapture",
        ])
        .env("HEPTA_PFT_SHARD_FIXTURE_ROOT", &root.0)
        .env("HEPTA_PFT_SHARD_FIXTURE_PIN", fixture.pin().to_string())
        .output()
        .fixture("fresh cold-read process");
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(String::from_utf8_lossy(&output.stdout).contains("COLD_SHARDS_VERIFIED:2:28"));
}

#[test]
#[ignore = "invoked only by the parent fresh-process fixture"]
fn cold_process_helper() {
    let root = PathBuf::from(
        std::env::var_os("HEPTA_PFT_SHARD_FIXTURE_ROOT").fixture("external fixture root"),
    );
    let expected = std::env::var("HEPTA_PFT_SHARD_FIXTURE_PIN")
        .fixture("external fixture pin")
        .parse::<Digest32>()
        .fixture("parse external fixture pin");
    let fixture = Fixture::new();
    let loaded = load_pft_parameter_shards_v1(
        &root,
        expected,
        &fixture.binding,
        &fixture.layouts(),
        &fixture.manifest,
    )
    .fixture("new-process full read");
    assert_eq!(loaded.payloads(), fixture.data);
    assert_eq!(loaded.verified().manifest_digest(), expected);
    println!("COLD_SHARDS_VERIFIED:2:28");
}
