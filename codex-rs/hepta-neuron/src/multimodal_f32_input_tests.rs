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

