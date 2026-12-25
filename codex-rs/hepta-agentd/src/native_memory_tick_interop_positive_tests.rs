//! Positive wire compatibility only: the real Rust WorkerRequest serializer is
//! decoded by the original stdlib-only Python helper. No decoder is called.

use std::io::Write;
use std::process::Command;
use std::process::Stdio;

use codex_hepta_neuron::canonical_feature_vector_digest_v1;

use super::*;
use crate::native_memory_test_support::fixture;

#[tokio::test]
async fn native_tick_worker_serializer_matches_python_for_complete_current_inputs() {
    let f = fixture().await;
    let helper = codex_utils_cargo_bin::find_resource!(
        "../../scripts/memory_cell_native/native_tick_interop.py"
    )
    .expect("declared stdlib interop resource must exist");
    for body_generation in [None, Some(7)] {
        let dispatches = Arc::new(AtomicU64::new(/*v*/ 0));
        let mut port = NativeMemoryModelPort::new(
            Arc::clone(&f.writer),
            Arc::clone(&f.admission),
            f.config.clone(),
            tokio::runtime::Handle::current(),
            Arc::clone(&dispatches),
            tokio_util::sync::CancellationToken::new(),
        )
        .unwrap();
        let mut request = port.request();
        let input = NeuronTickInputV1 {
            tick_id: request.request_id.clone(),
            subject_id: StableId::new("subject:positive-interop").unwrap(),
            logical_sequence: 1,
            monotonic_time_micros: 1234,
            checkpoint_digest: Digest32::ZERO,
            input_feature_digest: canonical_feature_vector_digest_v1(&request.feature_vector_q24),
            feature_vector_q24: request.feature_vector_q24.clone(),
            objective_digest: Digest32::of_bytes(b"controlled objective fixture"),
            ndu_snapshot_digest: Digest32::of_bytes(b"controlled NDU fixture"),
            body_generation,
            modulator_digest: body_generation.map(|_| Digest32::of_bytes(b"controlled modulator")),
        };
        request.input_digest = input.semantic_digest().unwrap();
        port.bind_tick(&input, &request).unwrap();
        assert_eq!(port.request(), request);
        let question = f.admission.query().key.question().unwrap();
        let wire = port.worker_request(&request, &question);
        let bytes = serde_json::to_vec(&wire).unwrap();
        let observed: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(observed["schema"], "hepta.memory-cell.native-request.v2");
        assert_eq!(
            observed["source_binding_digest"],
            f.admission.binding().binding_digest.to_string()
        );
        assert_eq!(
            observed["neuron_request"]["input_digest"],
            request.input_digest.to_string()
        );
        let mut child = Command::new(if cfg!(windows) { "python" } else { "python3" })
            .args(["-I", "-S", "-B"])
            .arg(&helper)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .expect("Python is required for this positive wire control");
        child.stdin.take().unwrap().write_all(&bytes).unwrap();
        let output = child.wait_with_output().unwrap();
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert_eq!(
            serde_json::from_slice::<serde_json::Value>(&output.stdout).unwrap(),
            serde_json::json!({"tick_digest": input.semantic_digest().unwrap().to_string()})
        );
        assert_eq!(dispatches.load(Ordering::SeqCst), 0);
        assert_eq!(
            port.terminal_certainty(),
            NativeMemoryProcessTerminal::NotStarted
        );
    }
}
