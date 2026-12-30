//! Offline local numerical probes. No scheduler, grant, host dispatch or action.
#![forbid(unsafe_code)]
#![allow(dead_code)]
use codex_hepta_infer_core::sequence_feature_v3::*;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_core::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::json;
use std::fs::File;
use std::sync::Arc;
#[path = "model_worker_sequence_v3.rs"]
mod model_worker;
use model_worker::*;
mod sequence_reader_artifact_v1;
mod sequence_reader_runtime_v1;
use sequence_reader_artifact_v1::*;
use sequence_reader_runtime_v1::*;
include!("bind.rs");

const Q: i64 = 1 << 24;
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn hash(s: &[u8]) -> Digest32 {
    Digest32::of_bytes(s)
}
fn parse(s: &str) -> Digest32 {
    s.parse().unwrap()
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    width: usize,
    values: Vec<i64>,
    mask: Vec<u8>,
    coordinates: Vec<[u64; 3]>,
    modality: u8,
    digests: [String; 9],
    artifacts: [String; 7],
}

impl Case {
    fn identity(&self) -> FeatureSequenceIdentityV3 {
        let d = self.digests.each_ref().map(|s| parse(s));
        FeatureSequenceIdentityV3 {
            base: SharedFeatureIdentityV2 {
                principal_id: id("lab.principal"),
                purpose_id: id("lab.replay"),
                scope_id: id(if self.width == 48 {
                    "lab.hia"
                } else {
                    "lab.image"
                }),
                generation: Generation::new(1).unwrap(),
                authority_epoch: 1,
                encoder_digest: d[0],
                tokenizer_digest: d[1],
                preprocessor_digest: d[2],
                normalizer_digest: d[3],
                quantization_digest: d[4],
                source_frontier_digest: d[5],
                input_digest: d[6],
            },
            modality: match self.modality {
                2 => FeatureModalityV3::Image,
                3 => FeatureModalityV3::Audio,
                4 => FeatureModalityV3::Video,
                5 => FeatureModalityV3::Multimodal,
                _ => panic!("unsupported modality"),
            },
            preprocessing_digest: d[7],
            adapter_digest: d[8],
        }
    }
    fn head(&self, i: usize) -> LoadedSequenceHeadV1 {
        let open = || File::open(format!("w{}.json", parse(&self.artifacts[i]))).unwrap();
        assert_eq!(
            LoadedSequenceHeadV1::load(open(), Digest32::ZERO).unwrap_err(),
            SequenceArtifactErrorV1::ContentMismatch
        );
        LoadedSequenceHeadV1::load(open(), parse(&self.artifacts[i])).unwrap()
    }
}

struct Pass(usize);
impl SharedEncoderDriver for Pass {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0 += 1;
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}

fn main() {
    let exe = parse(&std::env::args().nth(1).unwrap());
    assert_eq!(
        SequenceReaderRuntimeV1::bootstrap(Digest32::ZERO).unwrap_err(),
        SequenceRuntimeErrorV1::ExecutableMismatch
    );
    let runtime = SequenceReaderRuntimeV1::bootstrap(exe).unwrap();
    let cases: Vec<Case> = serde_json::from_reader(std::io::stdin()).unwrap();
    let mut result = Vec::new();
    let mut previous: Option<SparseCheckpoint> = None;
    let mut prior_encoder = Digest32::ZERO;
    for (i, c) in cases.iter().enumerate() {
        if prior_encoder != c.identity().base.encoder_digest {
            previous = None;
            prior_encoder = c.identity().base.encoder_digest;
        }
        let (row, next) = probe(i, c, &runtime, previous.as_ref(), &cases);
        previous = Some(next);
        result.push(row);
    }
    println!("{}", json!(result));
}

fn probe(
    i: usize,
    c: &Case,
    runtime: &SequenceReaderRuntimeV1,
    previous: Option<&SparseCheckpoint>,
    cases: &[Case],
) -> (serde_json::Value, SparseCheckpoint) {
    let identity = c.identity();
    let a = &identity.base;
    let rows = c.mask.len();
    let coords: Vec<_> = c
        .coordinates
        .iter()
        .map(|&[x, y, time_micros]| FeatureCoordinatesV3 {
            x: u16::try_from(x).unwrap(),
            y: u16::try_from(y).unwrap(),
            time_micros,
        })
        .collect();
    let cap = (rows * rows) as u64;
    let build = |expiry, values: &[i64]| {
        ImmutableFeatureSequenceV3::build(
            identity.clone(),
            expiry,
            rows,
            c.width,
            Arc::from(values),
            Arc::from(&c.mask[..]),
            Arc::from(&coords[..]),
        )
    };
    let lab_expiry = 2;
    let history = build(lab_expiry, &c.values).unwrap();
    assert_eq!(build(0, &c.values), Err(SequenceFeatureErrorV3::Expired));
    assert_eq!(
        ImmutableFeatureSequenceV3::build(
            identity.clone(),
            2,
            1,
            c.width,
            Arc::from(&c.values[..c.width]),
            Arc::from([0]),
            Arc::from([coords[0]])
        ),
        Err(SequenceFeatureErrorV3::InvalidMask)
    );
    let wrong = FeatureCoordinatesV3 {
        x: 8193,
        ..coords[0]
    };
    assert_eq!(
        ImmutableFeatureSequenceV3::build(
            identity.clone(),
            2,
            1,
            c.width,
            Arc::from(&c.values[..c.width]),
            Arc::from([1]),
            Arc::from([wrong])
        ),
        Err(SequenceFeatureErrorV3::InvalidCoordinate)
    );
    if c.width == 48 {
        let mut illegal = coords.clone();
        match c.modality {
            2 => illegal[0].time_micros = 1,
            3 => illegal[0].x = 1,
            4 | 5 => {
                illegal[0].time_micros = 2;
                illegal[1].time_micros = 1;
            }
            _ => unreachable!(),
        }
        assert_eq!(
            ImmutableFeatureSequenceV3::build(
                identity.clone(),
                2,
                rows,
                c.width,
                Arc::from(&c.values[..]),
                Arc::from(&c.mask[..]),
                Arc::from(illegal)
            ),
            Err(SequenceFeatureErrorV3::InvalidCoordinate)
        );
    }
    let mut invalid = c.values.clone();
    invalid[0] = 8 * Q + 1;
    assert_eq!(
        build(lab_expiry, &invalid),
        Err(SequenceFeatureErrorV3::InvalidValue)
    );
    invalid[0] = -8 * Q;
    assert!(build(lab_expiry, &invalid).is_ok());
    let mut cache = SequenceFeatureCacheV3::new(1, history.payload_bytes()).unwrap();
    let snapshot = cache.insert(1, history).unwrap();
    let content = snapshot.content_digest();
    assert!(Arc::ptr_eq(
        &snapshot,
        &cache.get(1, &identity, content).unwrap().unwrap()
    ));
    assert!(cache.get(lab_expiry, &identity, content).unwrap().is_none());
    assert_eq!(
        cache.get(1, &identity, hash(b"other")),
        Err(SequenceFeatureErrorV3::ContentMismatch)
    );
    assert_eq!(
        cache.insert(1, build(3, &c.values).unwrap()),
        Err(SequenceFeatureErrorV3::ConflictingSnapshot)
    );

    let provider = |snap: Arc<ImmutableFeatureSequenceV3>, limit| {
        SequenceReaderProviderV1::bind(
            c.head(0),
            snap,
            runtime.clone(),
            SequenceReaderHostConfigV1 {
                model_id: id("lab.model"),
                maximum_attention_pairs: limit,
            },
        )
    };
    assert!(matches!(
        provider(snapshot.clone(), 0),
        Err(SequenceProviderErrorV1::WorkLimit)
    ));
    let different = ImmutableFeatureSequenceV3::build(
        identity.clone(),
        2,
        1,
        7,
        Arc::from([0; 7]),
        Arc::from([1]),
        Arc::from([coords[0]]),
    )
    .unwrap();
    assert!(matches!(
        provider(Arc::new(different), 8),
        Err(SequenceProviderErrorV1::IncompatibleSource)
    ));
    let host = provider(snapshot.clone(), cap).unwrap();
    let req = host.request(id("lab.request"));
    assert_eq!(req.feature_vector_q24, c.values);
    assert_eq!(req.expected_output_width, 1);
    assert!(!neuron_feature_request_digest_v1(&req).unwrap().is_zero());
    assert!(
        !neuron_feature_runtime_tuple_digest_v1(&(&req).into(), host.runtime())
            .unwrap()
            .is_zero()
    );
    let readout = CellSequenceReadoutV1::new(7, 0).unwrap();
    assert!(matches!(
        CellSequenceReadoutV1::new(384, 0),
        Err(SequenceProviderErrorV1::InvalidPlan)
    ));
    assert!(matches!(
        CellSequenceReaderV1::bind(&host, readout.clone(), hash(b"other")),
        Err(SequenceProviderErrorV1::InvalidPlan)
    ));
    let reader = CellSequenceReaderV1::bind(&host, readout, a.source_frontier_digest).unwrap();
    let wire = reader.observation_bytes();
    assert_eq!(wire.len(), 52 + 8 * c.values.len() + 13 * rows);
    let path = format!("{}.hcsq", i);
    std::fs::write(&path, &wire).unwrap();
    let bytes = std::fs::read(path).unwrap();
    assert_eq!(wire, bytes);
    let scope = CellScopeV1 {
        agent_id: id("lab.agent"),
        cell_id: id("lab.c0"),
        run_id: id("lab.run"),
        principal_digest: hash(a.principal_id.as_str().as_bytes()),
    };
    let decode = |scope: &CellScopeV1, frontier, encoder, observation: &[u8]| {
        reader.encode(&CellEncodingRequestV1 {
            scope,
            source_frontier: frontier,
            encoder_digest: encoder,
            observation,
            checkpoint: previous,
        })
    };
    let normal = |x: &[u8]| decode(&scope, a.source_frontier_digest, a.encoder_digest, x);
    let decoded = normal(&bytes).unwrap();
    assert_eq!(decoded.consumed_bytes, wire.len());
    assert_eq!(decoded.truncated_bytes, 0);
    assert_eq!(decoded.feature_vector_q24, c.values);
    assert_eq!(decoded.encoder_digest, a.encoder_digest);
    for bad in [
        &wire[..wire.len() - 1],
        &[&wire[..], &[0]].concat()[..],
        &[0u8; 7477][..],
    ] {
        assert_eq!(normal(bad), Err(CellExecutionError::EncodingMismatch));
    }
    for (front, enc) in [
        (a.source_frontier_digest, hash(b"other")),
        (hash(b"other"), a.encoder_digest),
    ] {
        assert_eq!(
            decode(&scope, front, enc, &bytes),
            Err(CellExecutionError::EncodingMismatch)
        );
    }
    let mut flip = wire.clone();
    for j in 0..flip.len() {
        flip[j] ^= 1;
        assert_eq!(normal(&flip), Err(CellExecutionError::EncodingMismatch));
        flip[j] ^= 1;
    }
    // Scope admission is deliberately not provided by the input codec.
    let other = CellScopeV1 {
        principal_digest: hash(b"other"),
        ..scope.clone()
    };
    assert_eq!(
        decode(&other, a.source_frontier_digest, a.encoder_digest, &bytes).unwrap(),
        decoded
    );
    let mut cell_req = req.clone();
    cell_req.head_digest = reader.head_digest();
    cell_req.expected_output_width = reader.output_width();
    cell_req.input_digest = hash(&wire);
    reader.validate_request(&cell_req).unwrap();
    assert!(
        !neuron_feature_runtime_tuple_digest_v1(&(&cell_req).into(), reader.runtime())
            .unwrap()
            .is_zero()
    );
    let context = SequenceReaderPlanContextV1 {
        request_id: cell_req.request_id.clone(),
        worker_id: id("lab.worker"),
        reservation_id: id("lab.reservation"),
        deadline_unix_ms: 2,
        scope_digest: hash(b"lab.scope"),
        ndu_snapshot_digest: hash(b"lab.synthetic.ndu"),
    };
    let proposal = reader.freeze_cell_plan(&cell_req, &context).unwrap();
    let expected = proposal.digest();
    assert_eq!(
        expected,
        reader
            .freeze_cell_plan(&cell_req, &context)
            .unwrap()
            .digest()
    );
    for bad in [
        SequenceReaderPlanContextV1 {
            deadline_unix_ms: 3,
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            deadline_unix_ms: 0,
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            request_id: id("wrong"),
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            scope_digest: Digest32::ZERO,
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            ndu_snapshot_digest: Digest32::ZERO,
            ..context.clone()
        },
    ] {
        assert!(reader.freeze_cell_plan(&cell_req, &bad).is_err());
    }
    for changed in [
        SequenceReaderPlanContextV1 {
            deadline_unix_ms: 1,
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            worker_id: id("other"),
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            reservation_id: id("other"),
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            scope_digest: hash(b"other"),
            ..context.clone()
        },
        SequenceReaderPlanContextV1 {
            ndu_snapshot_digest: hash(b"other"),
            ..context.clone()
        },
    ] {
        assert_ne!(
            expected,
            reader
                .freeze_cell_plan(&cell_req, &changed)
                .unwrap()
                .digest()
        );
    }
    cell_req.input_digest = hash(b"unrelated nonzero operation");
    assert_ne!(
        expected,
        reader
            .freeze_cell_plan(&cell_req, &context)
            .unwrap()
            .digest()
    );
    reader.validate_request(&cell_req).unwrap(); // operation binding is checked outside validate_request
    cell_req.input_digest = Digest32::ZERO;
    assert!(reader.validate_request(&cell_req).is_err());
    cell_req.input_digest = hash(&wire);
    cell_req.feature_vector_q24[0] ^= 1;
    assert!(reader.validate_request(&cell_req).is_err());

    // One identity handoff. No claim that this pass-through computes the HCSN stem.
    let heads: Vec<_> = (0..7).map(|j| c.head(j).head().clone()).collect();
    let ids: Vec<_> = heads.iter().map(|h| h.cell_id().clone()).collect();
    let pass_id = hash(b"lab.identity.q24.v1");
    let mut owner = SharedEncoderOwnerV1::new(pass_id, a.generation, Pass(0)).unwrap();
    let share_req = SharedEncoderRequestV1 {
        request_id: id("lab.share"),
        generation: a.generation,
        encoder_digest: pass_id,
        input_digest: canonical_shared_encoder_input_digest_v1(&decoded.feature_vector_q24),
        input_features_q24: decoded.feature_vector_q24,
    };
    let batch = owner.encode_for_cells(&share_req, &ids).unwrap();
    assert_eq!(owner.into_driver().0, 1);
    let values = batch.feature_vector_q24();
    for key in &ids {
        assert!(std::ptr::eq(batch.features_for_cell(key).unwrap(), values));
    }
    assert!(batch.features_for_cell(&id("lab.unknown")).is_none());
    assert_eq!(values, c.values);
    let rebuilt = Arc::new(build(lab_expiry, values).unwrap());
    assert_eq!(snapshot, rebuilt);
    let fence = SequenceReadFenceV3 {
        now_ms: 1,
        expected_identity: identity.clone(),
        expected_content_digest: content,
        maximum_attention_pairs: (7 * cap).max(28),
    };
    let read = |f: &SequenceReadFenceV3| evaluate_sequence_heads_v3(f, &rebuilt, &heads);
    if c.width == 48 {
        for (j, other) in cases.iter().enumerate().filter(|(j, _)| *j != i) {
            let wire_other = std::fs::read(format!("peer{j}.hcsq")).unwrap();
            assert_eq!(wire.len(), wire_other.len());
            assert_eq!(
                normal(&wire_other),
                Err(CellExecutionError::EncodingMismatch)
            );
            let mut wrong_body = wire_other;
            wrong_body[..52].copy_from_slice(&wire[..52]);
            assert_eq!(
                normal(&wrong_body),
                Err(CellExecutionError::EncodingMismatch)
            );
            assert_eq!(
                evaluate_sequence_heads_v3(&fence, &rebuilt, &[other.head(0).head().clone()]),
                Err(SequenceReadErrorV3::IncompatibleHead)
            );
            assert!(matches!(
                SequenceReaderProviderV1::bind(
                    other.head(0),
                    snapshot.clone(),
                    runtime.clone(),
                    SequenceReaderHostConfigV1 {
                        model_id: id("lab.model"),
                        maximum_attention_pairs: cap
                    }
                ),
                Err(SequenceProviderErrorV1::IncompatibleSource)
            ));
        }
    }
    let observation = read(&fence).unwrap();
    assert_eq!(observation.authority, AuthorityPosture::DENY_ALL);
    let scores: Vec<_> = observation.cells.iter().map(|o| o.score_q24).collect();
    assert_eq!(scores.len(), 7);
    assert_eq!(
        read(&SequenceReadFenceV3 {
            now_ms: lab_expiry,
            ..fence.clone()
        }),
        Err(SequenceReadErrorV3::StaleFeature)
    );
    assert_eq!(
        read(&SequenceReadFenceV3 {
            now_ms: unix_ms().unwrap(),
            ..fence.clone()
        }),
        Err(SequenceReadErrorV3::StaleFeature)
    );
    assert_eq!(
        read(&SequenceReadFenceV3 {
            expected_content_digest: hash(b"other"),
            ..fence.clone()
        }),
        Err(SequenceReadErrorV3::ContentMismatch)
    );
    assert_eq!(
        read(&SequenceReadFenceV3 {
            maximum_attention_pairs: observation.attention_pairs - 1,
            ..fence.clone()
        }),
        Err(SequenceReadErrorV3::BudgetExceeded)
    );
    assert_eq!(
        evaluate_sequence_heads_v3(&fence, &rebuilt, &[heads[0].clone(), heads[0].clone()]),
        Err(SequenceReadErrorV3::DuplicateCell)
    );
    // New laboratory window solely for exercising the real system clock.
    let live = Arc::new(build(unix_ms().unwrap().checked_add(120_000).unwrap(), values).unwrap());
    assert_eq!(live.content_digest(), content);
    let fresh = provider(live.clone(), cap).unwrap();
    assert_ne!(fresh.source_binding(), host.source_binding());
    let active = CellSequenceReaderV1::bind(
        &fresh,
        CellSequenceReadoutV1::new(7, 0).unwrap(),
        a.source_frontier_digest,
    )
    .unwrap();
    assert_eq!(
        normal(&active.observation_bytes()),
        Err(CellExecutionError::EncodingMismatch)
    );
    let observed_live = evaluate_sequence_heads_v3(
        &SequenceReadFenceV3 {
            now_ms: unix_ms().unwrap(),
            ..fence
        },
        &live,
        &heads,
    )
    .unwrap();
    assert_eq!(observed_live.cells, observation.cells);
    if c.width == 384 && rows == 1 {
        let oversize = ImmutableFeatureSequenceV3::build(
            identity.clone(),
            2,
            2,
            384,
            Arc::from(c.values.repeat(2)),
            Arc::from([1, 1]),
            Arc::from([coords[0]; 2]),
        )
        .unwrap();
        assert!(matches!(
            provider(Arc::new(oversize), 8),
            Err(SequenceProviderErrorV1::IncompatibleSource)
        ));
    }

    // Independent local scalar-axis recurrence with synthetic logical time. No publication.
    let config = SparseConfig {
        model_digest: reader.head_digest(),
        normalization_digest: a.normalizer_digest,
        generation: a.generation,
        width: 7,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 64,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let seq = previous.map_or(1, |x| x.sequence() + 1);
    let mut drive = vec![0; 7];
    drive[0] = scores[0];
    let tick = SparseTick {
        scope_digest: hash(b"lab.scope"),
        objective_digest: hash(b"lab.probe"),
        ndu_digest: hash(b"lab.synthetic.ndu"),
        body_digest: hash(b"lab.body"),
        input_digest: hash(&bytes),
        sequence: seq,
        monotonic_micros: seq,
        drive_q24: drive,
        prediction_q24: vec![0; 7],
    };
    let (state, signal) = sparse_tick(&config, &tick, previous).unwrap();
    assert_eq!(signal.authority, AuthorityPosture::DENY_ALL);
    assert!(signal.requires_calibration);
    assert_eq!(state.digest(), signal.checkpoint_after);
    assert_eq!(sparse_tick(&config, &tick, previous).unwrap().0, state);
    assert_eq!(
        sparse_tick(&config, &tick, Some(&state)),
        Err(SparseError::Sequence)
    );
    let stalled = SparseTick {
        sequence: seq + 1,
        ..tick
    };
    assert_eq!(
        sparse_tick(&config, &stalled, Some(&state)),
        Err(SparseError::Clock)
    );
    (
        json!({"scores":scores,"pairs":observation.attention_pairs,
        "content":content.to_string(),"wire":hash(&wire).to_string(),
        "head_ids":heads.iter().map(|h|h.digest().to_string()).collect::<Vec<_>>(),
        "feature":canonical_feature_vector_digest_v1(values).to_string(),
        "shared":batch.feature_digest().to_string(),"state":state.digest().to_string(),
        "observation":observation.observation_digest.to_string()}),
        state,
    )
}
