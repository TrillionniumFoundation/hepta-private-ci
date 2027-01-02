mod temporal_q61_admission;

use std::env;
use std::fs;
use temporal_q61_admission::admit_reply;

fn u32_at(raw: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(raw[at..at + 4].try_into().expect("u32"))
}

fn u64_at(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().expect("u64"))
}

fn with_state(source: &[u8], value: i128) -> Vec<u8> {
    let magnitude = (value.unsigned_abs() >> 37) as i64;
    let activation = if value < 0 { -magnitude } else { magnitude };
    let prediction = u64_at(source, 56) as i64;
    let mut reply = source.to_vec();
    reply.extend_from_slice(&value.to_le_bytes());
    reply.extend_from_slice(&activation.to_le_bytes());
    reply.extend_from_slice(&(activation - prediction).unsigned_abs().to_le_bytes());
    reply.extend_from_slice(&u64::from(activation > 0).to_le_bytes());
    reply.extend_from_slice(&(if u64_at(source, 8) == 1 { 102_u64 } else { 0 }).to_le_bytes());
    reply
}

fn main() {
    let args: Vec<_> = env::args().collect();
    assert_eq!(args.len(), 2, "one original ledger path");
    let raw = fs::read(&args[1]).expect("read original ledger");
    assert_eq!(raw.len(), 948456, "frozen ledger byte count");
    let mut offset = 0_usize;
    let mut successes = 0_u64;
    let mut rejected = 0_u64;
    let mut negative_cases = 0_u64;
    let mut wall = 0_u64;
    let mut cpu = 0_u64;
    while offset < raw.len() {
        assert!(offset + 32 <= raw.len(), "ledger header");
        let source_len = u32_at(&raw, offset) as usize;
        let output_len = u32_at(&raw, offset + 4) as usize;
        let returned = u64_at(&raw, offset + 8);
        wall += u64_at(&raw, offset + 16);
        cpu += u64_at(&raw, offset + 24);
        offset += 32;
        assert!(source_len <= 65 && output_len <= 135, "ledger shape");
        assert!(offset + source_len + output_len <= raw.len(), "ledger payload");
        let source = &raw[offset..offset + source_len];
        offset += source_len;
        let output = &raw[offset..offset + output_len];
        offset += output_len;
        let written = u32::try_from(returned).expect("u32 return");
        if returned != 112 {
            assert!(admit_reply(source, &output[..output.len().min(112)], written).is_err());
            assert!(output.iter().all(|value| *value == 0xa5));
            rejected += 1;
            continue;
        }
        let reply = &output[..112];
        let actual = admit_reply(source, reply, written).expect("admit original native success");
        successes += 1;
        assert!(output[112..].iter().all(|value| *value == 0xa5));
        for value in [actual.state_q61 - 1, actual.state_q61 + 1, -(1_i128 << 64), 1_i128 << 64] {
            if value != actual.state_q61 {
                assert!(admit_reply(source, &with_state(source, value), 112).is_err());
                negative_cases += 1;
            }
        }
        for at in (0..64).step_by(8).chain([80, 88, 96, 104]) {
            let mut changed = reply.to_vec();
            changed[at] ^= 1;
            assert!(admit_reply(source, &changed, 112).is_err());
            negative_cases += 1;
        }
        assert!(admit_reply(source, &reply[..111], 112).is_err());
        let mut longer = reply.to_vec();
        longer.push(0);
        assert!(admit_reply(source, &longer, 112).is_err());
        assert!(admit_reply(source, reply, 111).is_err());
        assert!(admit_reply(source, reply, 113).is_err());
        negative_cases += 4;
    }
    assert_eq!((offset, successes, rejected), (raw.len(), 4089, 19));
    assert_eq!((wall, cpu), (12539392, 19959255));
    println!("{{\"original_successful_replies_admitted\":{},\"original_rejected_calls_not_admitted\":{},\"negative_reply_cases_rejected\":{},\"original_ffi_wall_ns\":{},\"original_process_cpu_ns\":{},\"new_hia_calls\":0,\"new_model_calls\":0}}",
        successes, rejected, negative_cases, wall, cpu);
}
