//! Fixed three-packet research profile; hidden truth is absent from this module.

use super::Result;
use codex_hepta_neuron::CellMemRegisterV1;
use serde::Deserialize;
use serde_json::Value;

pub const SCALE: i64 = 2048;
pub const GRID: i32 = 8192;
pub type Belief = [[i64; 7]; 2];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Episode {
    pub schema: String,
    pub packets: [[i64; 2]; 3],
}

pub fn initial() -> Belief {
    [[1, 0, 0, 0, 0, 0, 0], [0; 7]]
}

fn index(source: usize, target: usize, event: usize, visible: usize) -> usize {
    ((source * 2 + target) * 3 + event) * 2 + visible
}

pub fn weights() -> [u64; 24] {
    let mut result = [0; 24];
    result[index(0, 0, 1, 0)] = 1;
    result[index(0, 1, 2, 1)] = 1;
    result[index(1, 0, 1, 0)] = 1;
    result[index(1, 1, 0, 1)] = 1;
    result
}

fn validate(rows: &Belief) -> Result<()> {
    for row in rows {
        let [w, vf, mf, sf, vl, ml, sl] = *row;
        if !(0..=8).contains(&w) || !(0..=w).contains(&vf) || vf != vl {
            return Err("tag mass / paired validity".into());
        }
        for (v, m, s) in [(vf, mf, sf), (vl, ml, sl)] {
            if v == 0 {
                if m != 0 || s != 0 {
                    return Err("invalid moments".into());
                }
            } else {
                if !(-SCALE * v..=SCALE * v).contains(&m) {
                    return Err("moment mean".into());
                }
                let k = m.div_euclid(v);
                if !((2 * k + 1) * m - k * (k + 1) * v..=SCALE * SCALE * v).contains(&s) {
                    return Err("integer moment hull".into());
                }
            }
        }
    }
    if rows.iter().map(|r| r[0]).sum::<i64>() > 8 {
        return Err("bounded episode mass exceeded".into());
    }
    Ok(())
}

pub fn observe(rows: &Belief, packet: [i64; 2]) -> Result<Belief> {
    validate(rows)?;
    let visible = match packet {
        [0, SCALE] => 0,
        [1, value] if value == -SCALE => 1,
        _ => return Err("zero-probability visible packet".into()),
    };
    let payload = packet[1];
    let mut next = [[0_i64; 7]; 2];
    let kernel = weights();
    for (source, row) in rows.iter().enumerate() {
        let [w, vf, mf, sf, _, _, _] = *row;
        for (target, destination) in next.iter_mut().enumerate() {
            for event in 0..3 {
                let moved = match event {
                    0 => *row,
                    1 => [
                        w,
                        w,
                        mf + payload * (w - vf),
                        sf + payload * payload * (w - vf),
                        w,
                        payload * w,
                        payload * payload * w,
                    ],
                    2 => [w, 0, 0, 0, 0, 0, 0],
                    _ => unreachable!(),
                };
                let weight = kernel[index(source, target, event, visible)] as i64;
                for (value, add) in destination.iter_mut().zip(moved) {
                    *value = value
                        .checked_add(weight.checked_mul(add).ok_or("moment overflow")?)
                        .ok_or("moment overflow")?;
                }
            }
        }
    }
    validate(&next)?;
    if next.iter().map(|r| r[0]).sum::<i64>() == 0 {
        return Err("zero posterior mass has no executable action".into());
    }
    Ok(next)
}

pub fn actual(registers: [CellMemRegisterV1; 2]) -> Result<[i64; 3]> {
    let [first, latest] = registers;
    if first.present != latest.present
        || registers.iter().any(|r| {
            r.value_q24 % GRID != 0
                || !(-SCALE..=SCALE).contains(&i64::from(r.value_q24 / GRID))
                || (!r.present && r.value_q24 != 0)
        })
    {
        return Err("actual MEM is outside the exact H12 grid".into());
    }
    Ok([
        i64::from(first.value_q24 / GRID),
        i64::from(latest.value_q24 / GRID),
        i64::from(first.present),
    ])
}

pub fn frame(rows: &Belief, actual: [i64; 3], payload: i64, horizon: usize) -> Result<Vec<u8>> {
    validate(rows)?;
    if horizon > 2
        || !(-SCALE..=SCALE).contains(&payload)
        || !(-SCALE..=SCALE).contains(&actual[0])
        || !(-SCALE..=SCALE).contains(&actual[1])
        || !(0..=1).contains(&actual[2])
        || (actual[2] == 0 && actual[..2] != [0, 0])
    {
        return Err("finite task horizon/payload".into());
    }
    let mut words = vec![
        1,
        2048,
        horizon as u64,
        2,
        1,
        2,
        1,
        100,
        (SCALE + actual[0]) as u64,
        (SCALE + actual[1]) as u64,
        actual[2] as u64,
        (SCALE + payload) as u64,
        0,
        4096,
        1,
        0,
    ];
    for [w, vf, mf, sf, vl, ml, sl] in rows {
        words.extend([
            *w as u64,
            *vf as u64,
            ((1 << 23) + mf) as u64,
            *sf as u64,
            *vl as u64,
            ((1 << 23) + ml) as u64,
            *sl as u64,
        ]);
    }
    words.extend(weights());
    Ok(words.into_iter().flat_map(u64::to_le_bytes).collect())
}

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

pub fn unhex(text: &str) -> Result<Vec<u8>> {
    if !text.len().is_multiple_of(2) || !text.is_ascii() {
        return Err("invalid hex".into());
    }
    (0..text.len())
        .step_by(2)
        .map(|i| Ok(u8::from_str_radix(&text[i..i + 2], 16)?))
        .collect()
}

pub fn action(request: &Value, reply: &Value) -> Result<u64> {
    if reply["binding"] != request["binding"]
        || reply["source_hex"] != request["source_hex"]
        || reply["workspace_hex"] != ""
        || reply["core_status"] != 96
    {
        return Err("planner input/owner binding mismatch".into());
    }
    let source = unhex(request["source_hex"].as_str().ok_or("source hex")?)?;
    let output = unhex(reply["output_hex"].as_str().ok_or("output hex")?)?;
    if source.len() != 432 || output.len() != 96 {
        return Err("planner full buffers".into());
    }
    let read = |bytes: &[u8], i: usize| -> u64 {
        u64::from_le_bytes(
            bytes[i * 8..i * 8 + 8]
                .try_into()
                .expect("checked complete frame"),
        )
    };
    let h = read(&source, 2);
    let mass = read(&source, 16)
        .checked_add(read(&source, 23))
        .ok_or("mass overflow")?;
    let scores = [read(&output, 2), read(&output, 3), read(&output, 4)];
    let choice = (0..3).min_by_key(|i| scores[*i]).ok_or("empty actions")? as u64;
    if h > 2
        || mass == 0
        || mass > 8
        || read(&output, 0) != 1
        || read(&output, 1) != choice
        || reply["action"].as_u64() != Some(choice)
        || scores.iter().any(|n| *n >= 1 << 60)
        || read(&output, 5) != 10 * 2048_u64.pow(2) * 100 * 4_u64.pow(h as u32)
        || [
            read(&output, 6),
            read(&output, 7),
            read(&output, 8),
            read(&output, 9),
            read(&output, 10),
            read(&output, 11),
        ] != [mass, 1, h, 2, 2, 1]
    {
        return Err("planner output/action/domain binding mismatch".into());
    }
    Ok(choice)
}
