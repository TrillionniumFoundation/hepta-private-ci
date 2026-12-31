use std::io::Read;
use std::io::Write;
use std::io::{self};
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

#[path = "fixtures/neuron_f32_q24_v1/f32_q24_input.rs.txt"]
mod original;

static VECTOR_CALLS: AtomicU64 = AtomicU64::new(0);
static WORD_CALLS: AtomicU64 = AtomicU64::new(0);

#[cfg(native_trace)]
unsafe extern "C" {
    fn __real_codex_hia_neuron_f32le_q24(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
    fn __real_codex_hia_neuron_f32_q24(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

#[cfg(native_trace)]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn __wrap_codex_hia_neuron_f32le_q24(
    source: *const u8,
    source_len: u64,
    output: *mut u8,
    output_len: u64,
    workspace: *mut u8,
    workspace_len: u64,
) -> u64 {
    VECTOR_CALLS.fetch_add(1, Ordering::Relaxed);
    unsafe {
        __real_codex_hia_neuron_f32le_q24(
            source,
            source_len,
            output,
            output_len,
            workspace,
            workspace_len,
        )
    }
}

#[cfg(native_trace)]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn __wrap_codex_hia_neuron_f32_q24(
    source: *const u8,
    source_len: u64,
    output: *mut u8,
    output_len: u64,
    workspace: *mut u8,
    workspace_len: u64,
) -> u64 {
    WORD_CALLS.fetch_add(1, Ordering::Relaxed);
    unsafe {
        __real_codex_hia_neuron_f32_q24(
            source,
            source_len,
            output,
            output_len,
            workspace,
            workspace_len,
        )
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn generation() -> Generation {
    Generation::new(/*value*/ 1).unwrap()
}

fn counts() -> (u64, u64) {
    (
        VECTOR_CALLS.load(Ordering::Relaxed),
        WORD_CALLS.load(Ordering::Relaxed),
    )
}

fn assert_calls(before: (u64, u64), expected_vectors: u64) {
    let after = counts();
    assert_eq!(
        after.0 - before.0,
        expected_vectors * u64::from(cfg!(native_trace))
    );
    assert_eq!(
        after.1 - before.1,
        0,
        "outer caller must not invoke one word at a time"
    );
}

struct Fixture {
    width: usize,
    name: StableId,
    tensor: StableId,
    model: Digest32,
    contract: Digest32,
    encoder: Digest32,
    stem: MultimodalStemProjectionV1,
    binding: MultimodalF32BindingV1,
}

impl Fixture {
    fn new(width: usize) -> Self {
        let name = id("vector");
        let tensor = id("fixture.f32le");
        let model = Digest32::of_bytes(b"explicit-source-fixture");
        let contract = Digest32::of_bytes(b"explicit-contract-fixture");
        let encoder = Digest32::of_bytes(b"capture-driver-fixture");
        let weights = if width == 1 {
            vec![1 << 24]
        } else {
            vec![1; width]
        };
        let bias = vec![0];
        let digest = canonical_modality_projector_digest_v1(
            &name,
            generation(),
            width,
            /*output_width*/ 1,
            &weights,
            &bias,
        );
        let projector = ModalityProjectorV1::new(
            name.clone(),
            generation(),
            digest,
            width,
            /*output_width*/ 1,
            weights,
            bias,
        )
        .unwrap();
        let stem = MultimodalStemProjectionV1::new(generation(), vec![projector]).unwrap();
        let binding = MultimodalF32BindingV1::new(
            &stem,
            model,
            contract,
            encoder,
            vec![ModalityF32SpecV1 {
                modality_id: name.clone(),
                tensor_id: tensor.clone(),
            }],
        )
        .unwrap();
        Self {
            width,
            name,
            tensor,
            model,
            contract,
            encoder,
            stem,
            binding,
        }
    }

    fn original_stem(&self, words: &[u32]) -> Result<MultimodalStemOutputV1, MultimodalF32Error> {
        let mut values = Vec::new();
        for (coordinate, &word) in words.iter().enumerate() {
            let value =
                original::f32_word_to_q24_v1(word).map_err(|cause| MultimodalF32Error::Word {
                    modality: self.name.to_string(),
                    coordinate,
                    word,
                    cause: match cause {
                        original::F32Q24InputError::NonFinite => F32Q24InputError::NonFinite,
                        original::F32Q24InputError::OutOfRange => F32Q24InputError::OutOfRange,
                    },
                })?;
            values.push(value);
        }
        let inputs = vec![ModalityInputV1 {
            modality_id: self.name.clone(),
            features_q24: values,
        }];
        Ok(self
            .stem
            .project(&MultimodalStemRequestV1 {
                generation: generation(),
                source_digest: canonical_multimodal_source_digest_v1(&inputs),
                modality_manifest_digest: self.stem.manifest_digest(),
                inputs,
            })
            .unwrap())
    }

    fn exercise(&self, words: &[u32], mode: Mode, output: &mut impl Write) {
        assert_eq!(words.len(), self.width);
        let data: Vec<u8> = words.iter().flat_map(|word| word.to_le_bytes()).collect();
        let shape = [self.width];
        let inputs = [ModalityF32InputV1 {
            modality_id: &self.name,
            tensor_id: &self.tensor,
            shape: &shape,
            values_f32le: &data,
        }];
        let request = MultimodalF32RequestV1 {
            generation: generation(),
            source_model_digest: self.model,
            source_contract_digest: self.contract,
            inputs: &inputs,
        };
        let expected = self.original_stem(words);
        let before = counts();
        match mode {
            Mode::Project => {
                let actual = self.binding.project(&self.stem, &request);
                assert_calls(before, /*expected_vectors*/ 1);
                match (&actual, &expected) {
                    (Ok(actual), Ok(expected)) => assert_eq!(actual.stem(), expected),
                    (Err(actual), Err(expected)) => assert_eq!(actual, expected),
                    _ => panic!("public project disagrees with complete original Rust converter"),
                }
                writeln!(output, "P {actual:?}").unwrap();
            }
            Mode::Encode => {
                let mut owner =
                    SharedEncoderOwnerV1::new(self.encoder, generation(), Capture::default())
                        .unwrap();
                let actual = self.binding.encode_for_cells(
                    &mut owner,
                    id("request:f32le"),
                    &self.stem,
                    &request,
                    &[id("cell:b"), id("cell:a")],
                );
                assert_calls(before, /*expected_vectors*/ 1);
                let driver = owner.into_driver();
                match (&actual, &expected) {
                    (Ok(actual), Ok(expected)) => {
                        assert_eq!(actual.input().stem(), expected);
                        assert_eq!(actual.batch().stem(), expected);
                        assert_eq!(
                            actual.batch().features().feature_vector_q24(),
                            expected.feature_vector_q24()
                        );
                        let a = actual
                            .batch()
                            .features()
                            .features_for_cell(&id("cell:a"))
                            .unwrap();
                        let b = actual
                            .batch()
                            .features()
                            .features_for_cell(&id("cell:b"))
                            .unwrap();
                        assert!(std::ptr::eq(a, b));
                        assert_eq!(driver.calls, 1);
                    }
                    (Err(actual), Err(expected)) => {
                        assert_eq!(actual, expected);
                        assert_eq!(driver.calls, 0);
                    }
                    _ => panic!("public shared caller disagrees with original converter"),
                }
                writeln!(output, "E {actual:?} {driver:?}").unwrap();
            }
        }
    }
}

enum Mode {
    Project,
    Encode,
}

#[derive(Default, Debug)]
struct Capture {
    calls: usize,
    last: Option<SharedEncoderRequestV1>,
    wrong_digest: bool,
}

impl SharedEncoderDriver for Capture {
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

fn metadata(output: &mut impl Write) {
    let f = Fixture::new(/*width*/ 2);
    let data = [0_u8; 8];
    let shape = [2];
    let input = ModalityF32InputV1 {
        modality_id: &f.name,
        tensor_id: &f.tensor,
        shape: &shape,
        values_f32le: &data,
    };
    let wrong = id("wrong");
    for kind in 0..6 {
        let bad_shape = [1, 2];
        let mut changed = input.clone();
        match kind {
            0 => changed.modality_id = &wrong,
            1 => changed.tensor_id = &wrong,
            2 => changed.shape = &bad_shape,
            3 => changed.values_f32le = &data[..7],
            4 | 5 => {}
            _ => unreachable!(),
        }
        let inputs = [changed];
        let request = MultimodalF32RequestV1 {
            generation: if kind == 4 {
                Generation::new(/*value*/ 2).unwrap()
            } else {
                generation()
            },
            source_model_digest: f.model,
            source_contract_digest: if kind == 5 {
                Digest32::of_bytes(b"wrong")
            } else {
                f.contract
            },
            inputs: &inputs,
        };
        let mut owner =
            SharedEncoderOwnerV1::new(f.encoder, generation(), Capture::default()).unwrap();
        let before = counts();
        let result = f.binding.encode_for_cells(
            &mut owner,
            id("request:metadata"),
            &f.stem,
            &request,
            &[id("cell:a")],
        );
        assert_calls(before, /*expected_vectors*/ 0);
        assert!(result.is_err());
        assert_eq!(owner.into_driver().calls, 0);
        writeln!(output, "M {kind} {result:?}").unwrap();
    }
    for kind in 0..2 {
        let inputs = [input.clone()];
        let request = MultimodalF32RequestV1 {
            generation: generation(),
            source_model_digest: f.model,
            source_contract_digest: f.contract,
            inputs: &inputs,
        };
        let mut owner = SharedEncoderOwnerV1::new(
            f.encoder,
            generation(),
            Capture {
                wrong_digest: kind == 1,
                ..Capture::default()
            },
        )
        .unwrap();
        let cells = if kind == 0 {
            Vec::new()
        } else {
            vec![id("cell:a")]
        };
        let before = counts();
        let result =
            f.binding
                .encode_for_cells(&mut owner, id("request:owner"), &f.stem, &request, &cells);
        assert_calls(before, /*expected_vectors*/ 1);
        let driver = owner.into_driver();
        assert_eq!(driver.calls, kind);
        assert_eq!(
            result,
            Err(MultimodalF32Error::Encoder(if kind == 0 {
                SharedEncoderError::EmptyCells
            } else {
                SharedEncoderError::OutputDigestMismatch
            }))
        );
        writeln!(output, "O {kind} {result:?} {driver:?}").unwrap();
    }
}

fn main() {
    let mode = std::env::args().nth(1).unwrap();
    let mut data = Vec::new();
    io::stdin().lock().read_to_end(&mut data).unwrap();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut cases = 0;
    if mode == "words" {
        assert_eq!(data.len() % 4, 0);
        let f = Fixture::new(/*width*/ 1);
        for (index, chunk) in data.chunks_exact(4).enumerate() {
            let word = u32::from_le_bytes(chunk.try_into().unwrap());
            f.exercise(&[word], Mode::Project, &mut output);
            if index < 78 {
                f.exercise(&[word], Mode::Encode, &mut output);
            }
            cases += 1;
        }
    } else {
        assert_eq!(mode, "vectors");
        let mut at = 0;
        while at < data.len() {
            let count = u32::from_le_bytes(data[at..at + 4].try_into().unwrap()) as usize;
            at += 4;
            assert!((1..=4096).contains(&count));
            let words: Vec<_> = data[at..at + count * 4]
                .chunks_exact(4)
                .map(|chunk| u32::from_le_bytes(chunk.try_into().unwrap()))
                .collect();
            at += count * 4;
            let f = Fixture::new(count);
            f.exercise(&words, Mode::Project, &mut output);
            f.exercise(&words, Mode::Encode, &mut output);
            cases += 1;
        }
        metadata(&mut output);
    }
    output.flush().unwrap();
    let (vector_calls, word_calls) = counts();
    eprintln!("{{\"mode\":\"{mode}\",\"cases\":{cases},\"native_vector_calls\":{vector_calls},\"native_word_calls\":{word_calls}}}");
}
