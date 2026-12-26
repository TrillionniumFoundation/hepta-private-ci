use super::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

type TestResult = Result<(), Box<dyn std::error::Error + Send + Sync>>;

fn table(
    sensors: usize,
    actions: usize,
) -> Result<Vec<TabularOperatorCellV1>, Box<dyn std::error::Error + Send + Sync>> {
    let mut cells = Vec::with_capacity(sensors * actions);
    for sensor in 0..sensors {
        for action in 0..actions {
            let ordinal = cells.len();
            let value = FixedQ32::from_raw(ordinal as i64 - 64);
            let mut digest = [0; 32];
            digest[..8].copy_from_slice(&(ordinal as u64 + 1).to_le_bytes());
            cells.push(TabularOperatorCellV1 {
                sensor_id: StableId::new(format!("sensor{sensor:04}"))?,
                action_id: StableId::new(format!("action{action:03}"))?,
                sample_count: 1,
                mean_target: value,
                minimum_target: value,
                maximum_target: value,
                evidence_digest: Digest32::from_array(digest),
            });
        }
    }
    Ok(cells)
}

fn native(s: &[u8], o: &mut [u8], w: &mut [u8]) -> Result<u32, NativeAbiError> {
    codex_utils_hia_native::tabular_grid_lookup(s, o, w)
}

#[test]
fn index_serializes_only_original_row_heads_and_first_actions() -> TestResult {
    let cells = table(3, 7)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    assert_eq!(index.bytes.len(), 32 + 10 * 144);
    assert_eq!(
        (
            word(&index.bytes, 0),
            word(&index.bytes, 8),
            word(&index.bytes, 16),
            word(&index.bytes, 24)
        ),
        (1, 3, 7, 21)
    );
    for sensor in 0..3 {
        let start = 32 + sensor * 144;
        let key = cells[sensor * 7].sensor_id.as_str().as_bytes();
        assert_eq!(&index.bytes[start + 16..start + 16 + key.len()], key);
        assert_eq!(word(&index.bytes, start + 8), 0);
    }
    for action in 0..7 {
        let start = 32 + (3 + action) * 144;
        let key = cells[action].action_id.as_str().as_bytes();
        assert_eq!(&index.bytes[start + 16..start + 16 + key.len()], key);
    }
    let cloned = index.clone();
    assert!(Arc::ptr_eq(&index.bytes, &cloned.bytes));
    Ok(())
}

#[test]
fn empty_and_oversized_windows_do_not_invoke_native() -> TestResult {
    let cells = table(1, 2)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let sensor = &cells[0].sensor_id;
    assert_eq!(
        index.find_indices_with(&cells, sensor, &[], true, |_, _, _| panic!("empty call"))?,
        vec![]
    );
    assert_eq!(
        index.find_indices_with(
            &cells,
            sensor,
            &vec![cells[0].action_id.clone(); 513],
            true,
            |_, _, _| panic!("oversized call")
        ),
        Err(TabularPayloadError::Bounds)
    );
    Ok(())
}

#[test]
fn one_borrowed_call_resolves_all512_original_indices_in_order() -> TestResult {
    let cells = table(4, 128)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let sensor = &cells[2 * 128].sensor_id;
    let actions = (0..512)
        .map(|i| cells[(i * 37) % 128].action_id.clone())
        .collect::<Vec<_>>();
    let expected = actions
        .iter()
        .map(|action| {
            cells
                .binary_search_by(|cell| (&cell.sensor_id, &cell.action_id).cmp(&(sensor, action)))
                .map_err(|_| TabularPayloadError::UnsupportedCell)
        })
        .collect::<Vec<_>>();
    let mut calls = 0;
    let pointer = index.bytes.as_ptr();
    let got = index.find_indices_with(&cells, sensor, &actions, false, |s, o, w| {
        calls += 1;
        assert_eq!(s.as_ptr(), pointer);
        assert_eq!(o.len(), 86_192);
        assert!(w.is_empty());
        native(s, o, w)
    })?;
    assert_eq!(got, expected);
    assert_eq!(calls, 1);
    Ok(())
}

#[test]
fn full262144_cells_and4096_sensors_keep_original_budget() -> TestResult {
    let cells = table(4096, 64)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    assert_eq!(index.bytes.len(), 599_072);
    for position in [0, 63, 64, 131_072, 262_143] {
        let cell = &cells[position];
        assert_eq!(
            index.find_indices(
                &cells,
                &cell.sensor_id,
                std::slice::from_ref(&cell.action_id),
                true
            )?,
            vec![Ok(position)]
        );
    }
    Ok(())
}

#[test]
fn first_missing_cell_wins_over_later_request_or_reply_damage() -> TestResult {
    let cells = table(1, 8)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let actions = [
        cells[0].action_id.clone(),
        StableId::new("absent")?,
        cells[7].action_id.clone(),
    ];
    for kind in 0..2 {
        let got =
            index.find_indices_with(&cells, &cells[0].sensor_id, &actions, true, |s, o, w| {
                let size = native(s, o, w)?;
                let reply_base = REQUEST_HEADER + actions.len() * KEY_SLOT;
                if kind == 0 {
                    o[REQUEST_HEADER + 2 * KEY_SLOT + 16] ^= 1;
                } else {
                    put_word(o, reply_base + REPLY_HEADER + 2 * REPLY_SLOT, u64::MAX);
                }
                Ok(size)
            })?;
        assert_eq!(got, vec![Ok(0), Err(TabularPayloadError::UnsupportedCell)]);
    }
    Ok(())
}

#[test]
fn earlier_record_damage_wins_over_later_missing_cell() -> TestResult {
    let cells = table(1, 8)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let actions = [cells[0].action_id.clone(), StableId::new("absent")?];
    for kind in 0..2 {
        let got =
            index.find_indices_with(&cells, &cells[0].sensor_id, &actions, true, |s, o, w| {
                let size = native(s, o, w)?;
                if kind == 0 {
                    o[REQUEST_HEADER + 16] ^= 1;
                } else {
                    put_word(
                        o,
                        REQUEST_HEADER + actions.len() * KEY_SLOT + REPLY_HEADER,
                        1,
                    );
                }
                Ok(size)
            })?;
        assert_eq!(got, vec![Err(TabularPayloadError::NativeBoundary)]);
    }
    Ok(())
}

#[test]
fn independent_mode_keeps_each_error_at_its_ordinal() -> TestResult {
    let cells = table(1, 8)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let actions = [
        StableId::new("absent")?,
        cells[1].action_id.clone(),
        cells[7].action_id.clone(),
    ];
    let got =
        index.find_indices_with(&cells, &cells[0].sensor_id, &actions, false, |s, o, w| {
            let size = native(s, o, w)?;
            put_word(
                o,
                REQUEST_HEADER + actions.len() * KEY_SLOT + REPLY_HEADER + REPLY_SLOT + 8,
                9,
            );
            Ok(size)
        })?;
    assert_eq!(
        got,
        vec![
            Err(TabularPayloadError::UnsupportedCell),
            Err(TabularPayloadError::NativeBoundary),
            Ok(7)
        ]
    );
    Ok(())
}

#[test]
fn malformed_global_reply_or_shared_request_fails_closed() -> TestResult {
    let cells = table(1, 8)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let actions = [cells[0].action_id.clone()];
    for kind in 0..4 {
        let got =
            index.find_indices_with(&cells, &cells[0].sensor_id, &actions, true, |s, o, w| {
                let size = native(s, o, w)?;
                let reply = REQUEST_HEADER + KEY_SLOT;
                match kind {
                    0 => o[32] ^= 1,
                    1 => put_word(o, reply, 9),
                    2 => put_word(o, reply + 8, 2),
                    _ => return Ok(size - 1),
                }
                Ok(size)
            });
        assert_eq!(got, Err(TabularPayloadError::NativeBoundary));
    }
    Ok(())
}

#[test]
fn false_found_index_cannot_replace_original_cell_identity() -> TestResult {
    let cells = table(2, 8)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let actions = [cells[0].action_id.clone()];
    for replacement in [1, 8, cells.len() as u64, u64::MAX] {
        let got =
            index.find_indices_with(&cells, &cells[0].sensor_id, &actions, true, |s, o, w| {
                let size = native(s, o, w)?;
                put_word(
                    o,
                    REQUEST_HEADER + KEY_SLOT + REPLY_HEADER + 16,
                    replacement,
                );
                Ok(size)
            })?;
        assert_eq!(got, vec![Err(TabularPayloadError::NativeBoundary)]);
    }
    Ok(())
}

#[test]
fn shortened_reply_without_error_fails_at_first_omitted_ordinal() -> TestResult {
    let cells = table(1, 8)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let actions = [
        cells[0].action_id.clone(),
        cells[1].action_id.clone(),
        cells[2].action_id.clone(),
    ];
    for stop in [false, true] {
        let got =
            index.find_indices_with(&cells, &cells[0].sensor_id, &actions, stop, |s, o, w| {
                native(s, o, w)?;
                let reply = REQUEST_HEADER + actions.len() * KEY_SLOT;
                put_word(o, reply + 8, 1);
                Ok((reply + REPLY_HEADER + REPLY_SLOT) as u32)
            })?;
        let mut expected = vec![Ok(0), Err(TabularPayloadError::NativeBoundary)];
        if !stop {
            expected.push(Err(TabularPayloadError::NativeBoundary));
        }
        assert_eq!(got, expected);
    }
    Ok(())
}

#[test]
fn transport_failure_never_becomes_missing_or_rust_fallback() -> TestResult {
    let cells = table(1, 8)?;
    let index = KeyIndex::from_admitted_cells(&cells)?;
    let mut calls = 0;
    let got = index.find_indices_with(
        &cells,
        &cells[0].sensor_id,
        &[cells[0].action_id.clone()],
        true,
        |_, _, _| {
            calls += 1;
            Err(NativeAbiError::InvalidRequest)
        },
    );
    assert_eq!(got, Err(TabularPayloadError::NativeBoundary));
    assert_eq!(calls, 1);
    Ok(())
}

#[test]
fn bounded_serializer_does_not_accept_an_empty_or_oversized_layout() -> TestResult {
    assert_eq!(
        KeyIndex::from_admitted_cells(&[]),
        Err(TabularPayloadError::Bounds)
    );
    assert_eq!(
        KeyIndex::from_admitted_cells(&table(1, 129)?),
        Err(TabularPayloadError::Grid)
    );
    assert_eq!(
        KeyIndex::from_admitted_cells(&table(4097, 1)?),
        Err(TabularPayloadError::Bounds)
    );
    Ok(())
}
