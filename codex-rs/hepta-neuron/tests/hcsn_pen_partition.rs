use std::collections::BTreeMap;
use std::error::Error;
use std::io;

use codex_hepta_neuron::HcsnPenParameterPartitionV1;
use codex_hepta_neuron::HcsnPenPartitionErrorV1;
use codex_hepta_neuron::HcsnPenPartitionFetchErrorV1;
use codex_hepta_neuron::HcsnPenPhaseErrorV1;
use codex_hepta_neuron::HcsnPenPhaseV1;
use codex_hepta_neuron::assemble_hcsn_pen_phase_v1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

const MODEL: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1.bin");
const ROWS: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1-rows.bin");
const MODEL_PIN: &str = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";
const PYTHON_MANIFEST_PIN: &str =
    "fbfc90b17cd77db1c8b2c4788ccb60eea4faffb826465a7e08be8702361850f2";

fn partition() -> Result<HcsnPenParameterPartitionV1, Box<dyn Error>> {
    Ok(HcsnPenParameterPartitionV1::from_model(
        MODEL,
        MODEL_PIN.parse()?,
    )?)
}

fn fetched(
    partition: &HcsnPenParameterPartitionV1,
    pin: Digest32,
    size: usize,
) -> io::Result<Vec<u8>> {
    let bytes = partition
        .components()
        .get(&pin)
        .ok_or_else(|| io::Error::from(io::ErrorKind::NotFound))?;
    assert_eq!(bytes.len(), size);
    Ok(bytes.clone())
}

// Walk the original decoder's field sequence, not the production byte offsets.
// Record both the destination cell word and every original source byte position.
fn field_word_oracle() -> (Vec<Vec<u8>>, Vec<Vec<usize>>) {
    let mut parts = vec![vec![0; 100]; 25];
    parts[0] = vec![0; 8264];
    let mut positions: Vec<Vec<usize>> = parts.iter().map(|part| vec![0; part.len()]).collect();
    let mut covered = vec![0; MODEL.len()];
    parts[0][..8].copy_from_slice(&MODEL[..8]);
    for index in 0..8 {
        positions[0][index] = index;
        covered[index] += 1;
    }
    let mut cursor = 8;
    {
        let mut word = |role: usize, destination: usize| {
            for byte in 0..4 {
                parts[role][destination + byte] = MODEL[cursor + byte];
                positions[role][destination + byte] = cursor + byte;
                covered[cursor + byte] += 1;
            }
            cursor += 4;
        };
        for index in 0..4 + 1025 * 2 {
            word(0, 8 + 4 * index);
        }
        for cell in 0..24 {
            for coordinate in 0..2 {
                word(cell + 1, 4 * coordinate);
            }
        }
        for cell in 0..24 {
            word(cell + 1, 8);
        }
        for gain in 0..2 {
            for cell in 0..24 {
                word(cell + 1, 12 + 4 * gain);
            }
        }
        for class in 0..10 {
            for feature in 0..48 {
                word(feature % 24 + 1, 20 + 4 * (10 * (feature / 24) + class));
            }
        }
        for class in 0..10 {
            word(0, 8 + 4 * (4 + 1025 * 2 + class));
        }
    }
    assert_eq!(cursor, MODEL.len());
    assert_eq!(covered, vec![1; MODEL.len()]);
    (parts, positions)
}

#[test]
fn real_component_bytes_match_independent_field_oracle_and_python_manifest()
-> Result<(), Box<dyn Error>> {
    let split = partition()?;
    assert_eq!(
        Digest32::of_bytes(split.manifest()),
        PYTHON_MANIFEST_PIN.parse::<Digest32>()?
    );
    let metadata: Value = serde_json::from_slice(split.manifest())?;
    let references =
        std::iter::once(&metadata["shared"]).chain(metadata["cells"].as_array().unwrap());
    let (parts, _) = field_word_oracle();
    for (reference, original) in references.zip(parts) {
        let pin: Digest32 = reference["sha256"].as_str().unwrap().parse()?;
        assert_eq!(split.components().get(&pin), Some(&original));
    }
    Ok(())
}

#[test]
fn exact_assembly_and_owned_native_predictions_match_all_original_rows()
-> Result<(), Box<dyn Error>> {
    assert_eq!(
        Digest32::of_bytes(ROWS),
        "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10".parse::<Digest32>()?
    );
    let split = partition()?;
    let mut calls = BTreeMap::<Digest32, usize>::new();
    let image = assemble_hcsn_pen_phase_v1(
        split.manifest(),
        Digest32::of_bytes(split.manifest()),
        MODEL_PIN.parse()?,
        MODEL.len(),
        |pin, size| {
            *calls.entry(pin).or_default() += 1;
            fetched(&split, pin, size)
        },
    )?;
    assert_eq!(image, MODEL);
    assert_eq!(
        calls,
        split
            .components()
            .keys()
            .map(|pin| (*pin, 1))
            .collect::<BTreeMap<_, _>>()
    );
    let loaded = HcsnPenPhaseV1::load_partition(
        split.manifest(),
        Digest32::of_bytes(split.manifest()),
        MODEL_PIN.parse()?,
        MODEL.len(),
        |pin, size| fetched(&split, pin, size),
    )?;
    let direct = HcsnPenPhaseV1::load(MODEL, MODEL_PIN.parse()?)?;
    drop(split);
    for row in ROWS[12..].chunks_exact(61) {
        let source_index = u16::from_le_bytes([row[0], row[1]]);
        let original = direct.predict(&row[2..18])?;
        let assembled = loaded.predict(&row[2..18])?;
        let original_bits = original.logits.map(f32::to_bits);
        let assembled_bits = assembled.logits.map(f32::to_bits);
        // Retain these already-computed observations; no extra prediction or trace API.
        println!(
            "HCSN_PARTITION_NATIVE_ROW={}",
            json!({"source_index":source_index,
            "direct_f32_bits":original_bits,"assembled_f32_bits":assembled_bits,
            "class":original.class(),"spike_count":original.spike_count})
        );
        assert_eq!(
            (assembled_bits, assembled.class(), assembled.spike_count),
            (original_bits, original.class(), original.spike_count)
        );
    }
    Ok(())
}

#[test]
fn external_pins_and_logical_budget_refuse_before_fetch() -> Result<(), Box<dyn Error>> {
    let split = partition()?;
    let manifest_pin = Digest32::of_bytes(split.manifest());
    let model_pin = MODEL_PIN.parse()?;
    for (pin, model, budget, expected) in [
        (
            Digest32::ZERO,
            model_pin,
            MODEL.len(),
            HcsnPenPartitionErrorV1::ManifestIdentity,
        ),
        (
            manifest_pin,
            Digest32::ZERO,
            MODEL.len(),
            HcsnPenPartitionErrorV1::Model(HcsnPenPhaseErrorV1::Identity),
        ),
        (
            manifest_pin,
            model_pin,
            MODEL.len() - 1,
            HcsnPenPartitionErrorV1::PayloadBudget,
        ),
    ] {
        let mut calls = 0;
        let result = assemble_hcsn_pen_phase_v1(split.manifest(), pin, model, budget, |_, _| {
            calls += 1;
            Err::<Vec<u8>, _>(io::Error::from(io::ErrorKind::PermissionDenied))
        });
        assert!(
            matches!(result, Err(HcsnPenPartitionFetchErrorV1::Partition(error)) if error == expected)
        );
        assert_eq!(calls, 0);
    }
    Ok(())
}

#[test]
fn malformed_noncanonical_and_wrong_index_metadata_has_no_read_side_effect()
-> Result<(), Box<dyn Error>> {
    let split = partition()?;
    let original: Value = serde_json::from_slice(split.manifest())?;
    let mut cases = vec![
        (
            b" ".iter()
                .chain(split.manifest())
                .copied()
                .collect::<Vec<_>>(),
            HcsnPenPartitionErrorV1::ManifestFormat,
        ),
        (Vec::new(), HcsnPenPartitionErrorV1::ManifestSize),
        (vec![b' '; 8193], HcsnPenPartitionErrorV1::ManifestSize),
    ];
    for case in 0..7 {
        let mut value = original.clone();
        match case {
            0 => {
                value["cells"].as_array_mut().unwrap().pop();
            }
            1 => value["cells"][23]["index"] = json!(0),
            2 => value["cells"][23]["bytes"] = json!(100.0),
            3 => value["shared"]["bytes"] = json!(true),
            4 => value["shared"]["extra"] = json!(0),
            5 => value["cells"][23]["sha256"] = json!("A".repeat(64)),
            6 => value["schema"] = json!("other-layout"),
            _ => unreachable!(),
        }
        cases.push((
            serde_json::to_vec(&value)?,
            HcsnPenPartitionErrorV1::ManifestFormat,
        ));
    }
    let mut duplicate = b"{\"schema\":\"duplicate\",".to_vec();
    duplicate.extend_from_slice(&split.manifest()[1..]);
    cases.push((duplicate, HcsnPenPartitionErrorV1::ManifestFormat));
    for (encoded, expected) in cases {
        let mut calls = 0;
        let result = assemble_hcsn_pen_phase_v1(
            &encoded,
            Digest32::of_bytes(&encoded),
            MODEL_PIN.parse()?,
            MODEL.len(),
            |_, _| {
                calls += 1;
                Err::<Vec<u8>, _>(io::Error::from(io::ErrorKind::PermissionDenied))
            },
        );
        assert!(
            matches!(result, Err(HcsnPenPartitionFetchErrorV1::Partition(error)) if error == expected)
        );
        assert_eq!(calls, 0);
    }
    Ok(())
}

#[test]
fn last_component_failure_never_returns_partial_bytes_or_retries() -> Result<(), Box<dyn Error>> {
    let split = partition()?;
    for case in 0..4 {
        let mut calls = 0;
        let result = assemble_hcsn_pen_phase_v1(
            split.manifest(),
            Digest32::of_bytes(split.manifest()),
            MODEL_PIN.parse()?,
            MODEL.len(),
            |pin, size| {
                calls += 1;
                let mut bytes = fetched(&split, pin, size)?;
                if calls == 25 {
                    match case {
                        0 => {
                            return Err(io::Error::new(
                                io::ErrorKind::NotFound,
                                "original final component failure",
                            ));
                        }
                        1 => {
                            bytes.pop();
                        }
                        2 => bytes.push(0),
                        3 => bytes[0] ^= 1,
                        _ => unreachable!(),
                    }
                }
                Ok(bytes)
            },
        );
        match result {
            Err(HcsnPenPartitionFetchErrorV1::Fetch(error)) if case == 0 => {
                assert_eq!(
                    (error.kind(), error.to_string()),
                    (
                        io::ErrorKind::NotFound,
                        "original final component failure".to_owned()
                    )
                );
            }
            Err(HcsnPenPartitionFetchErrorV1::Partition(error)) => assert_eq!(
                error,
                if case == 3 {
                    HcsnPenPartitionErrorV1::ComponentIdentity
                } else {
                    HcsnPenPartitionErrorV1::ComponentSize
                }
            ),
            other => panic!("unexpected last-component result: {other:?}"),
        }
        assert_eq!(calls, 25);
    }
    Ok(())
}

#[test]
fn repeated_component_fetches_once_but_does_not_reduce_logical_budget() -> Result<(), Box<dyn Error>>
{
    // A labelled synthetic codec fixture, not an additional trained model.
    let (_, positions) = field_word_oracle();
    let mut synthetic = MODEL.to_vec();
    for (&from, &to) in positions[1].iter().zip(&positions[2]) {
        synthetic[to] = MODEL[from];
    }
    let pin = Digest32::of_bytes(&synthetic);
    let split = HcsnPenParameterPartitionV1::from_model(&synthetic, pin)?;
    assert!(split.components().len() < 25);
    let mut calls = BTreeMap::<Digest32, usize>::new();
    let image = assemble_hcsn_pen_phase_v1(
        split.manifest(),
        Digest32::of_bytes(split.manifest()),
        pin,
        MODEL.len(),
        |key, size| {
            *calls.entry(key).or_default() += 1;
            fetched(&split, key, size)
        },
    )?;
    assert_eq!(image, synthetic);
    assert_eq!(
        calls,
        split
            .components()
            .keys()
            .map(|key| (*key, 1))
            .collect::<BTreeMap<_, _>>()
    );
    let mut budget_calls = 0;
    let result = assemble_hcsn_pen_phase_v1(
        split.manifest(),
        Digest32::of_bytes(split.manifest()),
        pin,
        MODEL.len() - 100,
        |key, size| {
            budget_calls += 1;
            fetched(&split, key, size)
        },
    );
    assert!(matches!(
        result,
        Err(HcsnPenPartitionFetchErrorV1::Partition(
            HcsnPenPartitionErrorV1::PayloadBudget
        ))
    ));
    assert_eq!(budget_calls, 0);
    Ok(())
}

#[test]
fn independently_repinned_metadata_cannot_replace_the_original_model_pin()
-> Result<(), Box<dyn Error>> {
    let split = partition()?;
    let mut metadata: Value = serde_json::from_slice(split.manifest())?;
    let mut components = split.components().clone();
    let old: Digest32 = metadata["cells"][23]["sha256"].as_str().unwrap().parse()?;
    let mut changed = components[&old].clone();
    changed[0] ^= 1;
    let replacement = Digest32::of_bytes(&changed);
    metadata["cells"][23]["sha256"] = json!(replacement.to_string());
    components.insert(replacement, changed);
    let encoded = serde_json::to_vec(&metadata)?;
    let result = assemble_hcsn_pen_phase_v1(
        &encoded,
        Digest32::of_bytes(&encoded),
        MODEL_PIN.parse()?,
        MODEL.len(),
        |pin, _| Ok::<_, io::Error>(components[&pin].clone()),
    );
    assert!(matches!(
        result,
        Err(HcsnPenPartitionFetchErrorV1::Partition(
            HcsnPenPartitionErrorV1::Model(HcsnPenPhaseErrorV1::Identity)
        ))
    ));
    Ok(())
}

#[test]
fn original_native_model_rejection_survives_complete_partition_loading()
-> Result<(), Box<dyn Error>> {
    let split = partition()?;
    let mut metadata: Value = serde_json::from_slice(split.manifest())?;
    let mut invalid = MODEL.to_vec();
    invalid[16..20].copy_from_slice(&0_f32.to_le_bytes());
    let expected = Digest32::of_bytes(&invalid);
    assert_eq!(
        HcsnPenParameterPartitionV1::from_model(&invalid, expected).err(),
        Some(HcsnPenPartitionErrorV1::Model(
            HcsnPenPhaseErrorV1::Normalization
        ))
    );
    let mut components = split.components().clone();
    let old: Digest32 = metadata["shared"]["sha256"].as_str().unwrap().parse()?;
    let mut shared = components[&old].clone();
    shared[16..20].copy_from_slice(&0_f32.to_le_bytes());
    let shared_pin = Digest32::of_bytes(&shared);
    components.insert(shared_pin, shared);
    metadata["shared"]["sha256"] = json!(shared_pin.to_string());
    metadata["model_sha256"] = json!(expected.to_string());
    let encoded = serde_json::to_vec(&metadata)?;
    let result = HcsnPenPhaseV1::load_partition(
        &encoded,
        Digest32::of_bytes(&encoded),
        expected,
        MODEL.len(),
        |pin, _| Ok::<_, io::Error>(components[&pin].clone()),
    );
    assert!(matches!(
        result,
        Err(HcsnPenPartitionFetchErrorV1::Partition(
            HcsnPenPartitionErrorV1::Model(HcsnPenPhaseErrorV1::Normalization)
        ))
    ));
    Ok(())
}
