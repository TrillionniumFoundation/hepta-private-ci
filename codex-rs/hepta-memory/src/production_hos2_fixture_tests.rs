//! Real SQLite owner/reopen tests. The destination is an explicit durable test
//! device; actual HOS2 guest qualification is a separate, required native gate.

use super::super::*;
use super::checkpoint;
use crate::HOS2_CPU_PERIOD_NS;
use crate::HOS2_DESTINATION_V1;
use crate::HOS2_INSTALL_TOPIC_V1;
use crate::Hos2DeliveryId;
use crate::Hos2DeliveryObservation;
use crate::Hos2Device;
use crate::Hos2InstallBudgetV1;
use crate::Hos2InstallContradiction;
use crate::Hos2InstallOutcome;
use crate::ProductionHos2Target;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

pub(super) type TestResult<T = ()> = Result<T, Box<dyn Error>>;
pub(super) const OPERATION: &str = "hos2:recovery:operation";
pub(super) const LEASE: &str = "production:hos2:recovery-test";

pub(super) struct Verifier;
impl ProductionAuthorityVerifier for Verifier {
    fn verify(
        &self,
        _authority: &ProductionAuthorityLease,
        _owner: &AgentId,
    ) -> Result<(), String> {
        Ok(())
    }
}

pub(super) struct EntryClock {
    pub(super) base: u64,
    pub(super) calls: AtomicUsize,
    pub(super) expire_at_entry: AtomicBool,
}

impl AuthorityClock for EntryClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        let calls = self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(
            if self.expire_at_entry.load(Ordering::SeqCst) && calls >= 2 {
                self.base + 120_000
            } else {
                self.base
            },
        )
    }
}

#[derive(Deserialize, Serialize)]
pub(super) struct DeviceRecord {
    pub(super) request: Hos2InstallBudgetV1,
    pub(super) observation: Hos2DeliveryObservation,
}

pub(super) struct DiskDevice {
    pub(super) path: PathBuf,
    pub(super) calls: AtomicUsize,
    pub(super) queries: AtomicUsize,
    pub(super) lose_ack: AtomicBool,
    pub(super) terminal_status: AtomicUsize,
    pub(super) retire_calls: AtomicUsize,
    pub(super) lose_retire_ack: AtomicBool,
}

impl DiskDevice {
    pub(super) fn effect_path(&self, sequence: u64) -> PathBuf {
        if sequence == 1 {
            self.path.clone()
        } else {
            self.path.with_extension(format!("{sequence:016x}.json"))
        }
    }

    pub(super) fn retired_through(&self) -> Result<u64, String> {
        match fs::read_to_string(self.path.with_extension("retired")) {
            Ok(value) => value
                .parse()
                .map_err(|error| format!("invalid fixture retirement: {error}")),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(0),
            Err(error) => Err(error.to_string()),
        }
    }
}

impl Hos2Device for DiskDevice {
    fn install(&self, request: &Hos2InstallBudgetV1) -> Result<Hos2InstallOutcome, String> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if request.cap_ns > 50_000_000 {
            return Ok(Hos2InstallOutcome::Contradiction(
                Hos2InstallContradiction::BudgetExceedsGrant {
                    maximum_cap_ns: 50_000_000,
                },
            ));
        }
        match fs::read(self.effect_path(request.delivery.sequence()?)) {
            Ok(bytes) => {
                let existing: DeviceRecord =
                    serde_json::from_slice(&bytes).map_err(|error| error.to_string())?;
                if existing.request != *request {
                    return Ok(Hos2InstallOutcome::Contradiction(
                        Hos2InstallContradiction::ConflictStatus,
                    ));
                }
                return Err("fixture received a second install for an existing D".to_string());
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.to_string()),
        }
        let status = self.terminal_status.load(Ordering::SeqCst);
        let observation = if status == 0 {
            Hos2DeliveryObservation::Applied {
                stable_object_id: [9; 16],
                previous_revision: request.expected_revision,
                revision: request.expected_revision + 1,
                effective_ns: HOS2_CPU_PERIOD_NS + 1_001,
                consumed_ns: 999,
            }
        } else {
            Hos2DeliveryObservation::NotApplied {
                status: u16::try_from(status).map_err(|error| error.to_string())?,
            }
        };
        let record = DeviceRecord {
            request: request.clone(),
            observation,
        };
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(self.effect_path(request.delivery.sequence()?))
            .map_err(|error| error.to_string())?;
        file.write_all(&serde_json::to_vec(&record).map_err(|error| error.to_string())?)
            .map_err(|error| error.to_string())?;
        file.sync_all().map_err(|error| error.to_string())?;
        checkpoint("after-effect").map_err(|error| error.to_string())?;
        if self.lose_ack.load(Ordering::SeqCst) {
            return Err(
                "fixture loses acknowledgement after the persisted device effect".to_string(),
            );
        }
        self.query(&request.delivery)
            .map(Hos2InstallOutcome::Observed)
    }

    fn observe(&self, request: &Hos2InstallBudgetV1) -> Result<Hos2InstallOutcome, String> {
        request.to_json()?;
        if request.cap_ns > 50_000_000 {
            return Ok(Hos2InstallOutcome::Contradiction(
                Hos2InstallContradiction::BudgetExceedsGrant {
                    maximum_cap_ns: 50_000_000,
                },
            ));
        }
        self.query(&request.delivery)
            .map(Hos2InstallOutcome::Observed)
    }

    fn query(&self, delivery: &Hos2DeliveryId) -> Result<Hos2DeliveryObservation, String> {
        self.queries.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if delivery.boot_id != [1; 16] || delivery.space_id != [2; 16] {
            return Err("fixture history capability has another namespace".to_string());
        }
        let sequence = delivery.sequence()?;
        if sequence <= self.retired_through()? {
            return Ok(Hos2DeliveryObservation::Retired);
        }
        let payload = match fs::read(self.effect_path(sequence)) {
            Ok(payload) => payload,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                return Ok(Hos2DeliveryObservation::NotSeen);
            }
            Err(error) => return Err(error.to_string()),
        };
        let record: DeviceRecord =
            serde_json::from_slice(&payload).map_err(|error| error.to_string())?;
        if &record.request.delivery != delivery {
            return Err("fixture was queried for another D".to_string());
        }
        Ok(record.observation)
    }

    fn retire(&self, permit: &Hos2RetirementPermit) -> Result<Hos2RetirementObservation, String> {
        self.retire_calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        let through = permit.through();
        if through.boot_id != [1; 16] || through.space_id != [2; 16] {
            return Err("fixture acknowledgement capability has another namespace".to_string());
        }
        let requested = through.sequence()?;
        let old = self.retired_through()?;
        let mut next_sequence = 1;
        while self.effect_path(next_sequence).exists() && next_sequence <= 100_000 {
            let record: DeviceRecord = serde_json::from_slice(
                &fs::read(self.effect_path(next_sequence)).map_err(|error| error.to_string())?,
            )
            .map_err(|error| error.to_string())?;
            if record.request.delivery.boot_id != through.boot_id
                || record.request.delivery.space_id != through.space_id
                || record.request.delivery.sequence()? != next_sequence
                || !matches!(
                    record.observation,
                    Hos2DeliveryObservation::Applied { .. }
                        | Hos2DeliveryObservation::NotApplied { status: 1..=7 }
                )
            {
                return Err("fixture refuses a nonterminal or foreign prefix".to_string());
            }
            next_sequence += 1;
        }
        if requested >= next_sequence {
            return Err("fixture terminal prefix has a gap".to_string());
        }
        let retired_through = requested.max(old);
        let mut file = OpenOptions::new()
            .write(true)
            .create(true)
            .truncate(true)
            .open(self.path.with_extension("retired"))
            .map_err(|error| error.to_string())?;
        file.write_all(retired_through.to_string().as_bytes())
            .map_err(|error| error.to_string())?;
        file.sync_all().map_err(|error| error.to_string())?;
        if self.lose_retire_ack.load(Ordering::SeqCst) {
            return Err("fixture loses acknowledgement after native retirement".to_string());
        }
        Ok(Hos2RetirementObservation {
            retired_through,
            next_sequence,
        })
    }
}

pub(super) struct Fixture {
    pub(super) writer: Arc<ProductionDurableWriter>,
    pub(super) issuer: SigningKey,
    pub(super) authority: FinalUseAuthority,
    pub(super) clock: Arc<EntryClock>,
    pub(super) device: Arc<DiskDevice>,
    pub(super) dispatcher: ProductionFinalUseOutboxDispatcher,
    pub(super) target: Arc<ProductionHos2Target>,
}

impl Fixture {
    pub(super) async fn open(root: &Path) -> TestResult<Self> {
        let fleet_path = root.join("fleet");
        fs::create_dir_all(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d19")?;
        let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
        let source = ProductionAuthorityLease::from_verified_parts(
            owner,
            Sha256Digest::for_bytes(b"hos2-fixture-external-source-grant"),
            /*authority_epoch*/ 31,
            /*owner_epoch*/ 41,
            /*lease_expires_at_unix_seconds*/ 4_000_000_000,
            ProductionAuthorityToken::from_verified_bytes(b"hos2-fixture-source-token".to_vec())?,
        )?;
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                store,
                source,
                Arc::new(Verifier),
                LEASE,
                /*generation*/ 1,
            )
            .await?,
        );
        let authority_path = root.join("final-use");
        fs::create_dir_all(&authority_path)?;
        fs::set_permissions(&authority_path, fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let issuer = SigningKey::from_bytes(&[51; 32]);
        let clock = Arc::new(EntryClock {
            base: now_unix_ms()?,
            calls: AtomicUsize::new(/*v*/ 0),
            expire_at_entry: AtomicBool::new(/*v*/ false),
        });
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            &authority_path,
            "hos2-fixture-external-issuer".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 71,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            clock.clone(),
        )?;
        let device = Arc::new(DiskDevice {
            path: root.join("device-effect.json"),
            calls: AtomicUsize::new(/*v*/ 0),
            queries: AtomicUsize::new(/*v*/ 0),
            lose_ack: AtomicBool::new(/*v*/ false),
            terminal_status: AtomicUsize::new(/*v*/ 0),
            retire_calls: AtomicUsize::new(/*v*/ 0),
            lose_retire_ack: AtomicBool::new(/*v*/ false),
        });
        let target = Arc::new(ProductionHos2Target::new(device.clone()));
        let dispatcher =
            ProductionFinalUseOutboxDispatcher::attach(authority.clone(), target.clone());
        Ok(Self {
            writer,
            issuer,
            authority,
            clock,
            device,
            dispatcher,
            target,
        })
    }

    pub(super) fn request(&self, sequence: u64) -> TestResult<Hos2InstallBudgetV1> {
        Ok(Hos2InstallBudgetV1 {
            schema_version: 1,
            delivery: Hos2DeliveryId::new([1; 16], [2; 16], sequence)?,
            manage_slot: 2,
            manage_generation: 1,
            expected_revision: 1,
            period_ns: HOS2_CPU_PERIOD_NS,
            cap_ns: 1_001,
        })
    }

    pub(super) fn operation(
        &self,
        id: &str,
        request: &Hos2InstallBudgetV1,
    ) -> TestResult<OperationIntentV1> {
        Ok(OperationIntentV1::new(
            StableId::new(id)?,
            StableId::new(self.writer.owner_agent_id().as_str())?,
            StableId::new(HOS2_DESTINATION_V1)?,
            Digest32::of_bytes(request.to_json()?.as_bytes()),
            request.scope_digest(),
            Generation::new(/*value*/ 1)?,
            /*expected_predecessor*/ None,
        )?)
    }

    pub(super) async fn prepare(
        &self,
        id: &str,
        sequence: u64,
    ) -> TestResult<ProductionQueuedReceipt> {
        let request = self.request(sequence)?;
        Ok(self
            .writer
            .prepare_operation(
                self.operation(id, &request)?,
                HOS2_INSTALL_TOPIC_V1,
                request.to_json()?,
            )
            .await?)
    }

    pub(super) async fn signed(
        &self,
        queued: &ProductionQueuedReceipt,
        nonce: u8,
    ) -> TestResult<(FinalUseBinding, SignedFinalUseGrant)> {
        let binding = self
            .writer
            .final_use_binding(queued, HOS2_DESTINATION_V1)
            .await?;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "hos2-fixture-external-issuer".to_string(),
            authority_epoch: 71,
            grant_id: format!("hos2-fixture-grant-{nonce}"),
            nonce: [nonce; 32],
            binding: binding.clone(),
            not_before_unix_ms: self.clock.base.saturating_sub(/*rhs*/ 1_000),
            expires_at_unix_ms: self.clock.base + 60_000,
        };
        let signature = self
            .issuer
            .sign(&grant.signing_bytes()?)
            .to_bytes()
            .to_vec();
        Ok((binding, SignedFinalUseGrant { grant, signature }))
    }

    pub(super) async fn reject_claim(
        &self,
        queued: &ProductionQueuedReceipt,
    ) -> TestResult<DurableDispatchClaim> {
        // Use the original public claim-lease API; production's default 30s
        // lease/backoff is not changed. This fixture retains a bounded 5s lease.
        let claim = self
            .writer
            .claim_dispatch_lease(queued, /*lease_duration_ms*/ 5_000)
            .await?;
        let (binding, mut signed) = self.signed(queued, /*nonce*/ 1).await?;
        signed.signature[0] ^= 1;
        assert!(matches!(
            self.dispatcher
                .dispatch(&self.writer, &signed, &binding, queued.clone())
                .await,
            Err(ProductionWriterError::FinalUse(
                FinalUseError::InvalidSignature
            ))
        ));
        assert_eq!(
            self.writer.status(&queued.occurrence_key).await?,
            LocalOutcomeState::Indeterminate
        );
        assert_eq!(self.device.calls.load(Ordering::SeqCst), 0);
        Ok(claim)
    }

    pub(super) async fn wait_eligible(&self, claim: &DurableDispatchClaim) -> TestResult {
        let delay = claim
            .next_eligible_at_unix_ms
            .saturating_sub(now_unix_ms()?);
        assert!(delay <= 6_000, "fixture wait must stay bounded");
        tokio::time::sleep(Duration::from_millis(delay + 1)).await;
        Ok(())
    }
}
