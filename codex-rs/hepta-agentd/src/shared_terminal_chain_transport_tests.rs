//! Optional Linux transport leg for the existing real training/publication test.
//! The separately built Chain helper receives the owner's open payload File.
//! Only transport changes: publication, CURRENT, source checks and inference
//! remain in the ordinary Agentd owner. No helper result grants authority.
#![cfg(test)]

use std::fs::File;
use std::io;
use std::io::IoSliceMut;
use std::io::Write;
use std::mem::MaybeUninit;
use std::net::Shutdown;
use std::os::unix::net::UnixListener;
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_types::Digest32;
use rustix::fs::SealFlags;
use rustix::fs::fcntl_get_seals;
use rustix::net::RecvAncillaryBuffer;
use rustix::net::RecvAncillaryMessage;
use rustix::net::RecvFlags;
use rustix::net::ReturnFlags;
use serde_json::json;

#[path = "shared_terminal_chain_transport_io.rs"]
mod helper_io;

use helper_io::HelperProcess;

const HELPER_ENV: &str = "HEPTA_TEST_CHAIN_CELL_HELPER";
const TRANSPORT_ENV: &str = "HEPTA_TEST_CHAIN_CELL_TRANSPORT";
const MAX_HELPER_BYTES: u64 = 512 * 1024 * 1024;
const ACK: &[u8] = b"HEPTA-CELL-LOAD-PREDICT-ACK-v1\n";
const BUDGET: Duration = Duration::from_secs(/*secs*/ 30);
const DATA_PROFILE_BYTES: &[u8] = b"hepta.chain-cell.published-tabular-data-profile.v1\0HEPTTB01\0parent=manifest-empty-predecessors\0tokenizer=schema-no-tokenizer\0layout=schema-compatibility-normalization\0runtime=published-declaration\0no-runtime-package\0";
const PARENT_DOMAIN: &[u8] = b"hepta.chain-cell.empty-predecessor-declaration.v1\0";
const CODEC_DOMAIN: &[u8] = b"hepta.chain-cell.no-tokenizer-codec-declaration.v1\0";
const LAYOUT_DOMAIN: &[u8] = b"hepta.chain-cell.tabular-layout-declaration.v1\0";

pub(super) struct ChainTransport {
    child: Option<HelperProcess>,
    control: Option<UnixStream>,
    deadline: Instant,
    payload_digest: Digest32,
    payload_bytes: u64,
    generation: u64,
    helper_digest: Digest32,
    p2p_transfer: bool,
    expected_profile: serde_json::Value,
    _directory: tempfile::TempDir,
}

struct PreparedPayload {
    deadline: Instant,
    deadline_ms: u128,
    payload_digest: Digest32,
    payload_bytes: u64,
    generation: u64,
    profile_wire: String,
    p2p_transfer: bool,
    expected_profile: serde_json::Value,
}

fn remaining(deadline: Instant) -> io::Result<Duration> {
    deadline
        .checked_duration_since(Instant::now())
        .filter(|duration| !duration.is_zero())
        .ok_or_else(|| io::Error::new(io::ErrorKind::TimedOut, "original Chain bridge deadline"))
}

pub(super) async fn payload(
    original: File,
    candidate: &crate::SharedTerminalCandidateV1,
    request: &artifacts::LearningArtifactPublishRequestV1,
    receipt: &artifacts::ArtifactPublicationReceiptV1,
) -> io::Result<(File, Option<ChainTransport>)> {
    let p2p_transfer = match std::env::var_os(TRANSPORT_ENV) {
        None => false,
        Some(value) if value == "loopback-metered-v1" => true,
        Some(_) => {
            return Err(io::Error::other(
                "unsupported explicit Chain test transport",
            ));
        }
    };
    let Some(helper) = std::env::var_os(HELPER_ENV) else {
        if p2p_transfer {
            return Err(io::Error::other(
                "explicit P2P transport requires a Chain helper",
            ));
        }
        return Ok((original, None));
    };
    let helper = PathBuf::from(helper);
    if !helper.is_absolute() {
        return Err(io::Error::other(
            "Chain helper must be an explicit absolute executable path",
        ));
    }
    let deadline = Instant::now() + BUDGET;
    let deadline_ms = (SystemTime::now() + BUDGET)
        .duration_since(UNIX_EPOCH)
        .map_err(io::Error::other)?
        .as_millis();
    let bytes = encode_tabular_payload_v1(candidate.artifact()).map_err(io::Error::other)?;
    let payload_digest = Digest32::of_bytes(&bytes);
    let payload_bytes = bytes.len() as u64;
    let generation = candidate.artifact().generation.get();
    let validated = &request.admission.validated_manifest;
    let manifest = &validated.manifest;
    if receipt.operation_id != request.operation_id
        || receipt.admission_digest != request.admission.admission_digest
        || artifacts::validate_artifact_manifest_v2(manifest.clone(), request.now)
            .map_err(io::Error::other)?
            != *validated
        || manifest.artifact_id != candidate.artifact().artifact_id
        || manifest.bytes_digest != payload_digest
        || manifest.encoded_size_bytes != payload_bytes
        || manifest.generation.get() != generation
        || !manifest.predecessor_ids.is_empty()
        || manifest.rollback_predecessor.is_some()
        || !bytes.starts_with(b"HEPTTB01")
    {
        return Err(io::Error::other(
            "actual published tabular data profile binding",
        ));
    }
    // Versioned canonical bytes are shared by the independently built helper.
    // Parent binds this real publication's empty predecessor/rollback statement;
    // codec binds its schema to HEPTTB01 with no tokenizer dependency. Neither
    // declaration claims a parent/tokenizer artifact. Runtime is the original
    // fixture publication's declaration, not a packaged execution environment.
    let parent = Digest32::of_parts(&[
        PARENT_DOMAIN,
        validated.manifest_digest.as_array(),
        &(manifest.predecessor_ids.len() as u32).to_be_bytes(),
        &[u8::from(manifest.rollback_predecessor.is_some())],
    ]);
    let tokenizer = Digest32::of_parts(&[
        CODEC_DOMAIN,
        manifest.schema_profile_digest.as_array(),
        b"HEPTTB01",
        &[0],
    ]);
    let layout = Digest32::of_parts(&[
        LAYOUT_DOMAIN,
        manifest.schema_profile_digest.as_array(),
        manifest.compatibility_digest.as_array(),
        manifest.normalization_digest.as_array(),
    ]);
    let profile = Digest32::of_bytes(DATA_PROFILE_BYTES);
    let published = json!({
        "schema": "hepta.chain-cell.published-tabular-data.v1",
        "publication_source": "original-hepta-owner-test-fixture",
        "operation_id": request.operation_id.to_string(),
        "admission_sha256": receipt.admission_digest.to_string(),
        "manifest_sha256": validated.manifest_digest.to_string(),
        "payload_sha256": manifest.bytes_digest.to_string(),
        "payload_bytes": manifest.encoded_size_bytes,
        "generation": manifest.generation.get(),
        "schema_profile_sha256": manifest.schema_profile_digest.to_string(),
        "compatibility_profile_sha256": manifest.compatibility_digest.to_string(),
        "normalization_profile_sha256": manifest.normalization_digest.to_string(),
        "runtime_tuple_sha256": manifest.runtime_tuple_digest.to_string(),
        "predecessor_count": manifest.predecessor_ids.len(),
        "rollback_predecessor_present": manifest.rollback_predecessor.is_some(),
        "codec_magic": "HEPTTB01",
        "tokenizer_dependency_present": false,
    });
    let profile_wire = published.to_string();
    if profile_wire.len() > 4096 {
        return Err(io::Error::other("published data profile bound"));
    }
    let expected_profile = json!({
        "profile_sha256": profile.to_string(),
        "parent_declaration_sha256": parent.to_string(),
        "parent_identity_kind": "published-empty-predecessor-declaration-not-parent-file",
        "tokenizer_declaration_sha256": tokenizer.to_string(),
        "tokenizer_identity_kind": "HEPTTB01-no-tokenizer-declaration-not-tokenizer-file",
        "layout_declaration_sha256": layout.to_string(),
        "layout_identity_kind": "published-schema-compatibility-normalization-declaration",
        "runtime_identity_kind": "fixture-published-runtime-tuple-not-runtime-package",
        "published": published,
    });
    drop(bytes);
    remaining(deadline)?;
    let prepared = PreparedPayload {
        deadline,
        deadline_ms,
        payload_digest,
        payload_bytes,
        generation,
        profile_wire,
        p2p_transfer,
        expected_profile,
    };
    tokio::task::spawn_blocking(move || start(original, helper, prepared))
        .await
        .map_err(io::Error::other)?
}

fn start(
    original: File,
    helper: PathBuf,
    prepared: PreparedPayload,
) -> io::Result<(File, Option<ChainTransport>)> {
    let PreparedPayload {
        deadline,
        deadline_ms,
        payload_digest,
        payload_bytes,
        generation,
        profile_wire,
        p2p_transfer,
        expected_profile,
    } = prepared;
    let executable = File::open(&helper)?;
    if !executable.metadata()?.is_file() || executable.metadata()?.len() > MAX_HELPER_BYTES {
        return Err(io::Error::other("Chain helper file admission"));
    }
    let helper_digest = Digest32::of_reader(executable, MAX_HELPER_BYTES)?;
    remaining(deadline)?;
    let directory = tempfile::tempdir()?;
    let socket_path = directory.path().join("owner.sock");
    let listener = UnixListener::bind(&socket_path)?;
    listener.set_nonblocking(/*nonblocking*/ true)?;
    println!(
        "HEPTA_CHAIN_CELL_BRIDGE_SELECTED helper_sha256={helper_digest} payload_sha256={payload_digest} payload_bytes={payload_bytes} p2p_transfer={p2p_transfer}"
    );
    let mut command = Command::new(&helper);
    command
        .arg(&socket_path)
        .arg(payload_bytes.to_string())
        .arg(payload_digest.to_string())
        .arg(generation.to_string())
        .arg(deadline_ms.to_string())
        .arg(profile_wire);
    if p2p_transfer {
        command.arg("loopback-metered-v1");
    }
    command.stdin(Stdio::from(original));
    let child = HelperProcess::spawn(command, deadline)?;
    let mut transport = ChainTransport {
        child: Some(child),
        control: None,
        deadline,
        payload_digest,
        payload_bytes,
        generation,
        helper_digest,
        p2p_transfer,
        expected_profile,
        _directory: directory,
    };
    let control = loop {
        remaining(deadline)?;
        match listener.accept() {
            Ok((control, _address)) => break control,
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                if transport
                    .child
                    .as_mut()
                    .ok_or_else(|| io::Error::other("missing Chain child"))?
                    .poll()?
                    .is_some()
                {
                    return Err(io::Error::other(
                        "Chain helper exited before descriptor handoff",
                    ));
                }
                std::thread::sleep(remaining(deadline)?.min(Duration::from_millis(/*millis*/ 10)));
            }
            Err(error) => return Err(error),
        }
    };
    control.set_read_timeout(Some(remaining(deadline)?))?;
    transport.control = Some(control);
    let control = transport
        .control
        .as_ref()
        .ok_or_else(|| io::Error::other("missing Chain control stream"))?;
    let mut marker = [0_u8];
    let mut buffers = [IoSliceMut::new(&mut marker)];
    let mut space = [MaybeUninit::uninit(); rustix::cmsg_space!(ScmRights(1))];
    let mut ancillary = RecvAncillaryBuffer::new(&mut space);
    let message = loop {
        remaining(deadline)?;
        let status = transport
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("missing Chain child"))?
            .poll()?;
        match rustix::net::recvmsg(
            control,
            &mut buffers,
            &mut ancillary,
            RecvFlags::CMSG_CLOEXEC | RecvFlags::DONTWAIT,
        ) {
            Ok(message) => break message,
            Err(rustix::io::Errno::AGAIN) => {
                if status.is_some() {
                    return Err(io::Error::other(
                        "Chain helper exited before descriptor handoff",
                    ));
                }
                std::thread::sleep(remaining(deadline)?.min(Duration::from_millis(/*millis*/ 10)));
            }
            Err(rustix::io::Errno::INTR) => {}
            Err(error) => return Err(error.into()),
        }
    };
    if message.bytes != 1 || message.flags.contains(ReturnFlags::CTRUNC) || marker != *b"H" {
        return Err(io::Error::other("incomplete Chain descriptor message"));
    }
    let mut descriptors = Vec::new();
    for message in ancillary.drain() {
        match message {
            RecvAncillaryMessage::ScmRights(rights) => descriptors.extend(rights),
            _ => return Err(io::Error::other("unexpected Chain ancillary message")),
        }
    }
    if descriptors.len() != 1 {
        return Err(io::Error::other(
            "expected exactly one Chain payload descriptor",
        ));
    }
    let descriptor = descriptors
        .pop()
        .ok_or_else(|| io::Error::other("missing Chain payload descriptor"))?;
    let payload = File::from(descriptor);
    let required =
        SealFlags::WRITE | SealFlags::SHRINK | SealFlags::GROW | SealFlags::SEAL | SealFlags::EXEC;
    if !payload.metadata()?.is_file()
        || payload.metadata()?.len() != payload_bytes
        || !fcntl_get_seals(&payload)?.contains(required)
    {
        return Err(io::Error::other("Chain sealed payload metadata"));
    }
    // No additional reader runs on this description. The existing loader
    // acquires its own shared lock, rewinds and verifies the original manifest.
    Ok((payload, Some(transport)))
}

impl ChainTransport {
    pub(super) fn acknowledge_load_and_prediction(mut self) -> io::Result<()> {
        let control = self
            .control
            .as_mut()
            .ok_or_else(|| io::Error::other("missing Chain acknowledgement stream"))?;
        control.set_write_timeout(Some(remaining(self.deadline)?))?;
        control.write_all(ACK)?;
        control.flush()?;
        let output = self
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("missing Chain child"))?
            .finish()?;
        drop(self.child.take());
        if !output.status.success() || output.stdout.len() > 65_536 {
            return Err(io::Error::other(format!(
                "Chain helper completion: status={} stdout={} stderr={}",
                output.status,
                String::from_utf8_lossy(&output.stdout),
                String::from_utf8_lossy(&output.stderr),
            )));
        }
        println!(
            "HEPTA_CHAIN_CELL_BRIDGE_CHILD_OUTPUT stdout={} stderr={}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr),
        );
        let report: serde_json::Value =
            serde_json::from_slice(&output.stdout).map_err(io::Error::other)?;
        if report["schema"] != "trnm.hepta-owner-sealed-byte-bridge.v1"
            || report["payload_sha256"] != self.payload_digest.to_string()
            || report["payload_bytes"] != self.payload_bytes
            || report["generation"] != self.generation
            || report["published_data_profile"] != self.expected_profile
            || report["sealed_snapshot_bytes_until_ack"] != self.payload_bytes
            || report["captured_input_bytes_until_ack"] != self.payload_bytes
            || report["resident_payload_bytes_until_ack"]
                .as_u64()
                .is_none_or(|bytes| bytes == 0 || bytes > self.payload_bytes)
            || report["consumer_acknowledged_load_and_predict"] != true
            || report["p2p_transfer"] != self.p2p_transfer
            || report["runtime_environment_packaged"] != false
            || report["production_activation"] != false
        {
            return Err(io::Error::other("Chain helper completion report mismatch"));
        }
        let delivery = &report["p2p"];
        if self.p2p_transfer {
            if delivery["schema"] != "trnm.hepta-owner-loopback-metered-delivery.v1"
                || delivery["network_scope"] != "single-process-loopback-tcp"
                || delivery["endpoint_count"] != 1
                || delivery["source_count"] != 1
                || delivery["supplying_peers"] != json!([delivery["endpoint"]])
                || delivery["manifest_id"] != report["manifest_id"]
                || delivery["payload_sha256"] != self.payload_digest.to_string()
                || delivery["payload_bytes"] != self.payload_bytes
                || delivery["receiver_initial_chunk_rows"] != 0
                || delivery["receiver_initial_manifest_rows"] != 0
                || delivery["cold_cached_chunks"] != 0
                || delivery["cold_downloaded_bytes"]
                    .as_u64()
                    .is_none_or(|bytes| bytes == 0 || bytes > self.payload_bytes)
                || delivery["warm_downloaded_bytes"] != 0
                || delivery["warm_network_bytes"] != 0
                || delivery["source_joined_before_warm"] != true
                || delivery["original_deadline_retained"] != true
                || delivery["source_wire"]["connection_attempts"] != 1
                || delivery["consumer_wire"]["connection_attempts"] != 1
                || delivery["consumer_wire"]["completed_fetches"] != 2
                || delivery["source_wire"]["refused_connections"] != 0
                || delivery["consumer_wire"]["refused_connections"] != 0
                || delivery["source_wire"]["sent_bytes"]
                    != delivery["consumer_wire"]["received_bytes"]
                || delivery["source_wire"]["received_bytes"]
                    != delivery["consumer_wire"]["sent_bytes"]
                || delivery["source_work"]["cpu_clock_fault"] != false
                || delivery["source_work"]["refusal_latched"] != false
            {
                return Err(io::Error::other(
                    "explicit ordinary P2P completion mismatch",
                ));
            }
        } else if !delivery.is_null() {
            return Err(io::Error::other("unrequested P2P completion"));
        }
        println!(
            "HEPTA_CHAIN_CELL_BRIDGE_COMPLETE {}",
            json!({
                "helper_executable_sha256": self.helper_digest.to_string(),
                "child_exit_code": output.status.code(),
                "real_owner_load_and_predict": true,
                "payload_transport": if self.p2p_transfer { "loopback-metered-v1" } else { "sealed-local-v1" },
                "chain": report,
            })
        );
        Ok(())
    }
}

impl Drop for ChainTransport {
    fn drop(&mut self) {
        if let Some(mut child) = self.child.take() {
            if let Some(control) = &self.control {
                let _ = control.shutdown(Shutdown::Both);
            }
            let status = child.abort();
            eprintln!(
                "HEPTA_CHAIN_CELL_BRIDGE_INCOMPLETE status={status:?} stdout={} stderr={}",
                String::from_utf8_lossy(child.stdout()),
                String::from_utf8_lossy(child.stderr()),
            );
        }
    }
}
