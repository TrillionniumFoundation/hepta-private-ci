#![forbid(unsafe_code)]
#![allow(dead_code)]
//! Offline call through the original PFT V1 functions, without publication APIs.
extern crate self as codex_hepta_types;
mod bounded;
mod digest;
mod identity;
mod pft_boundary_candidate;
mod pft_parameter_shards;
mod sandbox;
pub use bounded::{BoundedText, BoundedValueError};
pub use digest::Digest32;
pub use identity::{Generation, StableId};
pub use pft_boundary_candidate::*;
pub use pft_parameter_shards::*;
pub use sandbox::*;

use serde_json::{Value, json};
use std::io::{Cursor, ErrorKind};
use std::path::Path;
use PftBoundaryCandidateErrorV1 as Boundary;
use PftParameterShardErrorV1 as Shard;

fn read(root: &Path, file: &str) -> Vec<u8> {
    assert!(!file.contains('/') && !file.contains('\\') && !file.contains(".."));
    std::fs::read(root.join(file)).expect("isolated input")
}

fn pin(field: &Value) -> Digest32 {
    field.as_str().expect("hex string").parse().expect("digest")
}

fn binding(case: &Value) -> PftBoundaryBindingV1 {
    let b = &case["binding"];
    PftBoundaryBindingV1 {
        operation_id: StableId::new(case["operation"].as_str().unwrap()).unwrap(),
        request_digest: pin(&b["request"]),
        training_code_digest: pin(&b["code"]),
        runtime_tuple_digest: pin(&b["runtime"]),
        graph_digest: pin(&b["graph"]),
        variable_metric_digest: pin(&b["metric"]),
        residual_metric_digest: pin(&b["residual"]),
        variable_layout_digest: pin(&b["layout"]),
        batch_measure_digest: pin(&b["measure"]),
        base_checkpoint_digest: pin(&b["base"]),
        dataset_digest: pin(&b["dataset"]),
        boundary_digest: pin(&b["boundary"]),
        target_generation: Generation::new(1).unwrap(),
        outer_step_budget: 1,
        logical_owners: case["parts"].as_array().unwrap().len().try_into().unwrap(),
        trainable_parameters: case["params"].as_u64().unwrap(),
    }
}

fn stream(
    b: &PftBoundaryBindingV1,
    specs: &[PftParameterShardSpecV1],
    manifest: &[u8],
    data: &[Vec<u8>],
    wrong_order: bool,
) -> Result<VerifiedPftParameterShardsV1, Shard> {
    let mut cursors: Vec<_> = data.iter().map(Cursor::new).collect();
    let mut readers: Vec<_> = cursors.iter_mut().enumerate().map(|(i, r)| {
        PftParameterShardReaderV1 { owner: i as u32, reader: r }
    }).collect();
    if wrong_order {
        readers.swap(0, 1);
    }
    verify_pft_parameter_shards_v1(b, specs, manifest, &mut readers)
}

fn import(root: &Path, case: &Value) -> (VerifiedPftParameterShardsV1, Vec<u8>, u32) {
    let b = binding(case);
    let mut data = Vec::new();
    let mut specs = Vec::new();
    let mut shards = Vec::new();
    for part in case["parts"].as_array().unwrap() {
        let spec = PftParameterShardSpecV1 {
            owner: part["index"].as_u64().unwrap().try_into().unwrap(),
            parameters: part["elements"].as_u64().unwrap(),
            encoding: match part["encoding"].as_str().unwrap() {
                "F32LE" => PftParameterEncodingV1::Float32LittleEndian,
                "F64LE" => PftParameterEncodingV1::Float64LittleEndian,
                _ => panic!("invalid type"),
            },
            layout_digest: pin(&part["layout_sha256"]),
        };
        let blob = read(root, part["file"].as_str().unwrap());
        assert_eq!(blob.len() as u64, part["bytes"].as_u64().unwrap());
        data.push(blob);
        specs.push(spec.clone());
        shards.push(PftParameterShardV1 { spec, bytes_digest: pin(&part["payload_sha256"]) });
    }
    let kind = case["kind"].as_str().unwrap();
    let wire = encode_pft_parameter_shards_v1(&b, &shards).expect("encode");
    assert_eq!(wire, read(root, &format!("{kind}.bin")));
    assert_eq!(decode_pft_parameter_shards_v1(&b, &specs, &wire).unwrap(), shards);
    let proof = stream(&b, &specs, &wire, &data, false).expect("stream");
    assert_eq!(proof.manifest_digest(), pin(&case["manifest"]));
    assert_eq!(proof.shards(), shards.as_slice());
    let mut rejects = 0;
    let mut invalid = |observed: Option<Shard>, expected: Shard| {
        assert_eq!(observed, Some(expected));
        rejects += 1;
    };
    let mut wrong = specs.clone();
    wrong[0].layout_digest = specs[1].layout_digest;
    invalid(decode_pft_parameter_shards_v1(&b, &wrong, &wire).err(), Shard::LayoutMismatch);
    let mut oversized = shards.clone();
    oversized[0].spec.parameters = 16_777_217;
    invalid(encode_pft_parameter_shards_v1(&b, &oversized).err(), Shard::InvalidManifest);
    let mut mismatch = b.clone();
    mismatch.trainable_parameters += 1;
    invalid(encode_pft_parameter_shards_v1(&mismatch, &shards).err(), Shard::BindingMismatch);
    if kind == "stem" {
        mismatch.trainable_parameters = shards[2].spec.parameters;
        invalid(encode_pft_parameter_shards_v1(&mismatch, &shards).err(), Shard::BindingMismatch);
    }
    mismatch = b.clone();
    mismatch.graph_digest = Digest32::of_bytes(b"other graph");
    invalid(decode_pft_parameter_shards_v1(&mismatch, &specs, &wire).err(), Shard::BindingMismatch);
    invalid(decode_pft_parameter_shards_v1(&b, &specs, &wire[1..]).err(), Shard::InvalidManifest);
    invalid(stream(&b, &specs, &wire, &data, true).err(), Shard::ReaderCoverage);
    data[0][0] ^= 1;
    invalid(stream(&b, &specs, &wire, &data, false).err(), Shard::PayloadMismatch);
    data[0][0] ^= 1;
    data[0].push(0);
    invalid(stream(&b, &specs, &wire, &data, false).err(), Shard::ReadFailed(ErrorKind::InvalidData));
    data[0].truncate(1);
    invalid(stream(&b, &specs, &wire, &data, false).err(), Shard::PayloadMismatch);
    (proof, wire, rejects)
}

fn prepare(
    proof: &VerifiedPftParameterShardsV1,
    handoff: &[u8],
    evidence: &[Vec<u8>],
    request: LearningArtifactPublishRequestV1,
) -> Option<Shard> {
    let records = PftBoundaryEvidenceV1 {
        solver_record: &evidence[0],
        linear_check: &evidence[1],
        forward_check: &evidence[2],
        worker_receipt: &evidence[3],
    };
    // Discard the prepared object immediately. No publication operation exists.
    prepare_pft_sharded_boundary_publication_v1(proof, handoff, records, request).err()
}

fn admission(root: &Path, case: &Value, proof: &VerifiedPftParameterShardsV1, wire: Vec<u8>) -> u32 {
    let b = proof.binding();
    for (k, expected) in case["binding"].as_object().unwrap() {
        if k != "base" {
            assert_eq!(Digest32::of_bytes(&read(root, &format!("control-{k}.json"))), pin(expected));
        }
    }
    let h = read(root, "handoff.bin");
    assert_eq!(Digest32::of_bytes(&h), pin(&case["handoff"]));
    let result = decode_pft_boundary_handoff_v1(&b.operation_id, &h).expect("handoff");
    assert_eq!(result.binding, *b);
    assert_eq!(result.candidate_digest, proof.manifest_digest());
    assert_eq!(result.terminal, PftBoundaryTerminalV1::Converged);
    assert_eq!((result.attempted_linear_solves, result.accepted_outer_steps), (1, 1));
    let records: Vec<Vec<u8>> = ["solve", "linear", "forward", "workers"].iter().enumerate()
        .map(|(i, k)| {
            let data = read(root, &format!("{k}.json"));
            assert_eq!(Digest32::of_bytes(&data), pin(&case["records"][i]));
            data
        }).collect();
    let mut lineage = vec![
        b.request_digest, b.graph_digest, b.variable_metric_digest, b.residual_metric_digest,
        b.variable_layout_digest, b.batch_measure_digest, b.base_checkpoint_digest, b.boundary_digest,
        result.solver_trace_digest, result.linear_check_digest, result.forward_check_digest,
        result.receipt_digest, Digest32::of_bytes(&h),
    ];
    for shard in proof.shards() {
        lineage.push(shard.bytes_digest);
        lineage.push(shard.spec.layout_digest);
    }
    let manifest = Manifest {
        generation: b.target_generation,
        kind: ArtifactKind::Parameters,
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        training_code_digest: b.training_code_digest,
        runtime_tuple_digest: b.runtime_tuple_digest,
        bytes_digest: proof.manifest_digest(),
        encoded_size_bytes: wire.len() as u64,
        source_dataset_digests: vec![b.dataset_digest],
        lineage_digests: lineage,
    };
    let req = LearningArtifactPublishRequestV1 {
        operation_id: b.operation_id.clone(),
        payload: wire,
        admission: ShapeOnly { validated_manifest: Envelope { manifest } },
    };
    assert_eq!(prepare(proof, &h, &records, req.clone()), None);
    let mut rejects = 0;
    let mut invalid = |seen: Option<Shard>, expected: Shard| {
        assert_eq!(seen, Some(expected));
        rejects += 1;
    };
    let reject = Shard::Boundary;
    invalid(prepare(proof, &[], &records, req.clone()), reject(Boundary::InvalidHandoff));
    let tag = b"hepta.pft.boundary-handoff.v1\0".len();
    for (pos, error) in [
        (tag, Boundary::IncompleteSolve),
        (tag + 1, Boundary::RequestMismatch),
        (tag + 1 + 5 * 32, Boundary::RequestMismatch),
        (tag + 1 + 12 * 32, Boundary::PayloadMismatch),
        (h.len() - 17, Boundary::IncompleteSolve),
        (h.len() - 9, Boundary::IncompleteSolve),
        (h.len() - 1, Boundary::IncompleteSolve),
    ] {
        let mut bad = h.clone();
        bad[pos] ^= 1;
        invalid(prepare(proof, &bad, &records, req.clone()), reject(error));
    }
    for i in 0..4 {
        let mut bad = records.clone();
        bad[i][0] ^= 1;
        invalid(prepare(proof, &h, &bad, req.clone()), reject(Boundary::EvidenceMismatch));
    }
    let mut bad = req.clone();
    bad.payload[0] ^= 1;
    invalid(prepare(proof, &h, &records, bad), Shard::PayloadMismatch);
    let mut bad = req.clone();
    bad.admission.validated_manifest.manifest.lineage_digests.pop();
    invalid(prepare(proof, &h, &records, bad), Shard::MissingShardLineage);
    let mut bad = req.clone();
    bad.admission.validated_manifest.manifest.lineage_digests.remove(0);
    invalid(prepare(proof, &h, &records, bad), reject(Boundary::MissingLineage));
    let mut bad = req.clone();
    bad.admission.validated_manifest.manifest.source_dataset_digests.clear();
    invalid(prepare(proof, &h, &records, bad), reject(Boundary::ManifestMismatch));
    let mut bad = req;
    bad.admission.validated_manifest.manifest.provenance_mode = ProvenanceModeV1::TestOnlyOther;
    invalid(prepare(proof, &h, &records, bad), reject(Boundary::ManifestMismatch));
    rejects
}

fn main() {
    let root = std::env::args_os().nth(1).expect("trial path");
    let root = Path::new(&root);
    for size in ["0.1B", "0.5B", "1B"] {
        let folder = root.join(size);
        for mode in ["stem", "event", "edit"] {
            let case: Value = serde_json::from_slice(&read(&folder, &format!("{mode}.json"))).unwrap();
            let (proof, wire, negative) = import(&folder, &case);
            let bound_rejects = if mode == "edit" {
                admission(&folder, &case, &proof, wire)
            } else {
                0
            };
            println!("{}", json!({
                "scope": "offline-original-pft-with-owner-surface-replaced",
                "size": size, "kind": mode, "shards": proof.shards().len(),
                "elements": proof.binding().trainable_parameters,
                "manifest": proof.manifest_digest().to_string(),
                "stream_rejections": negative, "candidate_rejections": bound_rejects,
                "local_prepare_only": mode == "edit", "published": false
            }));
        }
    }
}
