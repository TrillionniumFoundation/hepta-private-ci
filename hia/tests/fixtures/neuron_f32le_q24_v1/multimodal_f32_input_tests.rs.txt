use std::fmt::Debug;

use pretty_assertions::assert_eq;

use super::*;
use crate::ModalityProjectorV1;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_modality_projector_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;

const Q: i64 = 1_i64 << 24;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected fixture error: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn gen1() -> Generation {
    must(Generation::new(/*value*/ 1))
}

fn words(words: &[u32]) -> Vec<u8> {
    words.iter().flat_map(|word| word.to_le_bytes()).collect()
}

fn test_projector(
    name: &str,
    width: usize,
    output_width: usize,
    weights: Vec<i64>,
) -> ModalityProjectorV1 {
    let name = id(name);
    let bias = vec![0; output_width];
    let digest =
        canonical_modality_projector_digest_v1(&name, gen1(), width, output_width, &weights, &bias);
    must(ModalityProjectorV1::new(
        name,
        gen1(),
        digest,
        width,
        output_width,
        weights,
        bias,
    ))
}

// Explicit test weights. Both coordinates contribute; these are not learned.
struct Fixture {
    stem: MultimodalStemProjectionV1,
    binding: MultimodalF32BindingV1,
    ids: Vec<StableId>,
    tensor: StableId,
    data: Vec<Vec<u8>>,
}

impl Fixture {
    fn new() -> Self {
        let names = ["text", "audio", "image", "video"];
        let stem = must(MultimodalStemProjectionV1::new(
            gen1(),
            names
                .iter()
                .map(|name| {
                    test_projector(
                        name,
                        /*width*/ 2,
                        /*output_width*/ 1,
                        vec![Q / 2; 2],
                    )
                })
                .collect(),
        ));
        let tensor = id("test.unit");
        let ids: Vec<_> = names.iter().map(|name| id(name)).collect();
        let specs = ids
            .iter()
            .map(|modality_id| ModalityF32SpecV1 {
                modality_id: modality_id.clone(),
                tensor_id: tensor.clone(),
            })
            .collect();
        let binding = must(MultimodalF32BindingV1::new(
            &stem,
            Self::model(),
            Self::contract(),
            Self::encoder(),
            specs,
        ));
        Self {
            stem,
            binding,
            ids,
            tensor,
            data: vec![
                words(&[0x3f80_0000, 0xbf00_0000]),
                words(&[0xbf80_0000, 0x3e80_0000]),
                words(&[0x4000_0000, 0x3f80_0000]),
                words(&[0x3f00_0000, 0x3f00_0000]),
            ],
        }
    }

    fn model() -> Digest32 {
        Digest32::of_bytes(b"explicit-fixture-source-model")
    }

    fn contract() -> Digest32 {
        Digest32::of_bytes(b"explicit-fixture-source-tensor-contract")
    }

    fn encoder() -> Digest32 {
        Digest32::of_bytes(b"explicit-test-driver-no-learned-claim")
    }

    fn inputs<'a>(&'a self, order: &[usize]) -> Vec<ModalityF32InputV1<'a>> {
        order
            .iter()
            .map(|&i| ModalityF32InputV1 {
                modality_id: &self.ids[i],
                tensor_id: &self.tensor,
                shape: &[2],
                values_f32le: &self.data[i],
            })
            .collect()
    }

    fn request<'a>(&self, inputs: &'a [ModalityF32InputV1<'a>]) -> MultimodalF32RequestV1<'a> {
        MultimodalF32RequestV1 {
            generation: gen1(),
            source_model_digest: Self::model(),
            source_contract_digest: Self::contract(),
            inputs,
        }
    }
}

// Captures a call and returns its words for seam testing only.
#[derive(Default)]
struct CaptureDriver {
    calls: usize,
    last: Option<SharedEncoderRequestV1>,
    wrong_digest: bool,
}

impl SharedEncoderDriver for CaptureDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls += 1;
        self.last = Some(request.clone());
        let values = request.input_features_q24.clone();
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: if self.wrong_digest {
                Digest32::of_bytes(b"wrong")
            } else {
                canonical_shared_encoder_feature_digest_v1(&values)
            },
            feature_vector_q24: values,
        })
    }
}

fn owner(driver: CaptureDriver) -> SharedEncoderOwnerV1<CaptureDriver> {
    must(SharedEncoderOwnerV1::new(
        Fixture::encoder(),
        gen1(),
        driver,
    ))
}

fn invoke(
    f: &Fixture,
    owner: &mut SharedEncoderOwnerV1<CaptureDriver>,
    request: &MultimodalF32RequestV1<'_>,
) -> Result<MultimodalF32SharedBatchV1, MultimodalF32Error> {
    f.binding.encode_for_cells(
        owner,
        id("request:f32"),
        &f.stem,
        request,
        &[id("cell:a"), id("cell:b")],
    )
}

#[test]
fn named_f32le_reorders_e64_to_manifest_and_calls_one_driver() {
    let f = Fixture::new();
    // E64 wire order differs from the configured MP1-style stem order.
    let inputs = f.inputs(&[0, 2, 1, 3]);
    let mut owner = owner(CaptureDriver::default());
    let result = must(invoke(&f, &mut owner, &f.request(&inputs)));
    let expected = [Q / 4, -3 * Q / 8, 3 * Q / 2, Q / 2, 0, 0, 0, 0];
    assert_eq!(
        result.input().stem().feature_vector_q24(),
        expected.as_slice()
    );
    assert_eq!(
        result.batch().features().feature_vector_q24(),
        expected.as_slice()
    );
    let a = result.batch().features().features_for_cell(&id("cell:a"));
    let b = result.batch().features().features_for_cell(&id("cell:b"));
    assert!(matches!((a, b), (Some(a), Some(b)) if std::ptr::eq(a, b)));
    let driver = owner.into_driver();
    assert_eq!(driver.calls, 1);
    assert_eq!(
        driver.last.map(|request| request.input_features_q24),
        Some(expected.to_vec())
    );
}

#[test]
fn permutation_preserves_raw_and_q24_provenance() {
    let f = Fixture::new();
    let first = f.inputs(&[0, 2, 1, 3]);
    let second = f.inputs(&[3, 1, 2, 0]);
    let a = must(f.binding.project(&f.stem, &f.request(&first)));
    let b = must(f.binding.project(&f.stem, &f.request(&second)));
    assert_eq!(a, b);
}

#[test]
fn missing_slots_use_original_zero_projection_and_appended_mask() {
    let f = Fixture::new();
    let inputs = f.inputs(&[2]);
    let projected = must(f.binding.project(&f.stem, &f.request(&inputs)));
    assert_eq!(projected.stem().missing_mask(), 0b1011);
    assert_eq!(
        projected.stem().feature_vector_q24(),
        &[0, 0, 3 * Q / 2, 0, Q, Q, 0, Q]
    );
}

#[test]
fn wrong_shape_never_flattens_hidden_or_raw_plus_unit_tensors() {
    let f = Fixture::new();
    for shape in [vec![1, 2], vec![4], vec![], vec![0]] {
        let mut inputs = f.inputs(&[0]);
        inputs[0].shape = &shape;
        let mut owner = owner(CaptureDriver::default());
        assert_eq!(
            invoke(&f, &mut owner, &f.request(&inputs)),
            Err(MultimodalF32Error::ShapeMismatch {
                modality: "text".into(),
                expected_width: 2
            }),
        );
        assert_eq!(owner.into_driver().calls, 0);
    }
}

#[test]
fn byte_count_is_exact_before_decoding() {
    let f = Fixture::new();
    for data in [vec![], vec![0; 7], vec![0; 9], vec![0; 16]] {
        let mut inputs = f.inputs(&[0]);
        inputs[0].values_f32le = &data;
        let mut owner = owner(CaptureDriver::default());
        assert_eq!(
            invoke(&f, &mut owner, &f.request(&inputs)),
            Err(MultimodalF32Error::ByteLengthMismatch {
                modality: "text".into(),
                expected: 8,
                actual: data.len(),
            }),
        );
        assert_eq!(owner.into_driver().calls, 0);
    }
}

#[test]
fn nonfinite_and_raw_out_of_range_report_exact_word_and_coordinate() {
    let f = Fixture::new();
    for (word, cause) in [
        (0x7fc0_0001, F32Q24InputError::NonFinite),
        (0x7f80_0000, F32Q24InputError::NonFinite),
        (0xff80_0000, F32Q24InputError::NonFinite),
        (0x4100_0001, F32Q24InputError::OutOfRange),
        (0xc100_0001, F32Q24InputError::OutOfRange),
    ] {
        let data = words(&[0x3f80_0000, word]);
        let mut inputs = f.inputs(&[0, 1, 2, 3]);
        inputs[2].values_f32le = &data;
        let mut owner = owner(CaptureDriver::default());
        assert_eq!(
            invoke(&f, &mut owner, &f.request(&inputs)),
            Err(MultimodalF32Error::Word {
                modality: "image".into(),
                coordinate: 1,
                word,
                cause,
            }),
        );
        assert_eq!(owner.into_driver().calls, 0);
    }
}

#[test]
fn signed_zero_aliases_q24_but_keeps_original_f32_provenance() {
    let f = Fixture::new();
    let plus = words(&[0, 0]);
    let minus = words(&[0x8000_0000, 0]);
    let mut inputs = f.inputs(&[0]);
    inputs[0].values_f32le = &plus;
    let a = must(f.binding.project(&f.stem, &f.request(&inputs)));
    inputs[0].values_f32le = &minus;
    let b = must(f.binding.project(&f.stem, &f.request(&inputs)));
    assert_eq!(a.stem(), b.stem());
    assert_ne!(a.f32_source_digest(), b.f32_source_digest());
}

#[test]
fn source_model_contract_and_generation_are_bound_before_driver() {
    let f = Fixture::new();
    let inputs = f.inputs(&[0]);
    for name in ["source model", "source contract", "generation"] {
        let mut request = f.request(&inputs);
        match name {
            "source model" => request.source_model_digest = Digest32::of_bytes(b"other-model"),
            "source contract" => request.source_contract_digest = Digest32::of_bytes(b"raw-pooled"),
            _ => request.generation = must(Generation::new(/*value*/ 2)),
        }
        let mut owner = owner(CaptureDriver::default());
        assert_eq!(
            invoke(&f, &mut owner, &request),
            Err(MultimodalF32Error::BindingMismatch(name))
        );
        assert_eq!(owner.into_driver().calls, 0);
    }
}

#[test]
fn target_owner_generation_and_digest_are_bound() {
    let f = Fixture::new();
    let inputs = f.inputs(&[0]);
    for name in ["encoder", "encoder generation"] {
        let digest = if name == "encoder" {
            Digest32::of_bytes(b"other")
        } else {
            Fixture::encoder()
        };
        let generation = if name == "encoder generation" {
            must(Generation::new(/*value*/ 2))
        } else {
            gen1()
        };
        let mut target = must(SharedEncoderOwnerV1::new(
            digest,
            generation,
            CaptureDriver::default(),
        ));
        assert_eq!(
            invoke(&f, &mut target, &f.request(&inputs)),
            Err(MultimodalF32Error::BindingMismatch(name)),
        );
        assert_eq!(target.into_driver().calls, 0);
    }
}

#[test]
fn projector_parameters_and_slot_order_are_bound() {
    let f = Fixture::new();
    let changed = must(MultimodalStemProjectionV1::new(
        gen1(),
        ["text", "audio", "image", "video"]
            .iter()
            .map(|name| {
                test_projector(
                    name,
                    /*width*/ 2,
                    /*output_width*/ 1,
                    vec![Q / 4; 2],
                )
            })
            .collect(),
    ));
    let inputs = f.inputs(&[0]);
    assert_eq!(
        f.binding.project(&changed, &f.request(&inputs)),
        Err(MultimodalF32Error::BindingMismatch("stem manifest")),
    );
    let wrong_order = f
        .ids
        .iter()
        .rev()
        .map(|name| ModalityF32SpecV1 {
            modality_id: name.clone(),
            tensor_id: f.tensor.clone(),
        })
        .collect();
    assert_eq!(
        MultimodalF32BindingV1::new(
            &f.stem,
            Fixture::model(),
            Fixture::contract(),
            Fixture::encoder(),
            wrong_order
        ),
        Err(MultimodalF32Error::SpecOrderMismatch),
    );
}

#[test]
fn tensor_semantics_are_checked_even_when_width_matches() {
    let f = Fixture::new();
    let raw = id("test.raw-pooled");
    let mut inputs = f.inputs(&[0]);
    inputs[0].tensor_id = &raw;
    let mut owner = owner(CaptureDriver::default());
    assert_eq!(
        invoke(&f, &mut owner, &f.request(&inputs)),
        Err(MultimodalF32Error::TensorMismatch("text".into())),
    );
    assert_eq!(owner.into_driver().calls, 0);
}

#[test]
fn empty_unknown_and_duplicate_modalities_fail_before_driver() {
    let f = Fixture::new();
    let unknown = id("not-configured");
    for case in 0..3 {
        let mut inputs = if case == 0 {
            Vec::new()
        } else {
            f.inputs(&[0, 1])
        };
        let error = match case {
            0 => MultimodalF32Error::InputCount(0),
            1 => {
                inputs[0].modality_id = &unknown;
                MultimodalF32Error::UnknownModality("not-configured".into())
            }
            _ => {
                inputs[1].modality_id = &f.ids[0];
                MultimodalF32Error::DuplicateModality("text".into())
            }
        };
        let mut owner = owner(CaptureDriver::default());
        assert_eq!(invoke(&f, &mut owner, &f.request(&inputs)), Err(error));
        assert_eq!(owner.into_driver().calls, 0);
    }
}

#[test]
fn stem_keeps_truncation_toward_zero_after_rne_input_conversion() {
    let stem = must(MultimodalStemProjectionV1::new(
        gen1(),
        vec![test_projector(
            "text",
            /*width*/ 1,
            /*output_width*/ 1,
            vec![3 * Q / 4],
        )],
    ));
    let name = id("text");
    let tensor = id("test.unit");
    let binding = must(MultimodalF32BindingV1::new(
        &stem,
        Fixture::model(),
        Fixture::contract(),
        Fixture::encoder(),
        vec![ModalityF32SpecV1 {
            modality_id: name.clone(),
            tensor_id: tensor.clone(),
        }],
    ));
    // -2^-24 is exactly one negative Q24 tick. Its affine product is -3/4
    // tick, which the original stem truncates to zero, rather than to -1.
    let data = words(&[0xb380_0000]);
    let inputs = [ModalityF32InputV1 {
        modality_id: &name,
        tensor_id: &tensor,
        shape: &[1],
        values_f32le: &data,
    }];
    let request = MultimodalF32RequestV1 {
        generation: gen1(),
        source_model_digest: Fixture::model(),
        source_contract_digest: Fixture::contract(),
        inputs: &inputs,
    };
    assert_eq!(
        must(binding.project(&stem, &request))
            .stem()
            .feature_vector_q24(),
        &[0, 0],
    );
}

#[test]
fn dense_768_square_remains_over_existing_projector_cap() {
    let result = ModalityProjectorV1::new(
        id("text"),
        gen1(),
        Digest32::of_bytes(b"shape-only-negative"),
        /*input_width*/ 768,
        /*output_width*/ 768,
        Vec::new(),
        Vec::new(),
    );
    assert_eq!(
        result,
        Err(MultimodalStemError::ProjectorParameterLimitExceeded(
            589_824
        )),
    );
}

#[test]
fn invalid_cells_make_no_driver_call_and_bad_output_is_not_retried() {
    let f = Fixture::new();
    let inputs = f.inputs(&[0]);
    let mut untouched = owner(CaptureDriver::default());
    assert_eq!(
        f.binding.encode_for_cells(
            &mut untouched,
            id("request"),
            &f.stem,
            &f.request(&inputs),
            &[],
        ),
        Err(MultimodalF32Error::Encoder(SharedEncoderError::EmptyCells)),
    );
    assert_eq!(untouched.into_driver().calls, 0);
    let mut attempted = owner(CaptureDriver {
        wrong_digest: true,
        ..CaptureDriver::default()
    });
    assert_eq!(
        invoke(&f, &mut attempted, &f.request(&inputs)),
        Err(MultimodalF32Error::Encoder(
            SharedEncoderError::OutputDigestMismatch
        )),
    );
    assert_eq!(attempted.into_driver().calls, 1);
}

#[path = "multimodal_f32_e64_tests.rs"]
mod e64;
