#![allow(dead_code)]
use std::io::Read;
use std::io::Write;
use std::io::{self};

#[derive(Clone, Copy, Eq, PartialEq)]
struct FixedQ32(i64);

impl FixedQ32 {
    const ZERO: Self = Self(0);
}

#[derive(Clone, Copy)]
enum SynapseRelationV1 {
    Associative,
    Temporal,
    Causal,
    Procedural,
    Predictive,
    Supports,
    Inhibitory,
    Contradicts,
}

struct SynapseV1 {
    relation: SynapseRelationV1,
    weight: FixedQ32,
}

struct EngramSnapshotV1 {
    synapses: Vec<SynapseV1>,
}

// ORIGINAL_INDEXED_SNAPSHOT

fn word(bytes: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(bytes[index * 8..index * 8 + 8].try_into().unwrap())
}

fn original(frame: &[u8]) -> Vec<u8> {
    assert!(frame.len() >= 64);
    let header: [u64; 8] = std::array::from_fn(|index| word(frame, index));
    assert_eq!(header[0], 1);
    assert!(header[1] <= 4096 && header[2] <= 32768 && header[3] <= 255);
    assert_eq!(&header[4..], &[0; 4]);
    let count = usize::try_from(header[1]).unwrap();
    let edge_count = usize::try_from(header[2]).unwrap();
    assert_eq!(frame.len(), 64 + 8 * count + 16 * edge_count);
    let mut distance: Vec<u8> = (0..count)
        .map(|index| u8::try_from(word(frame, 8 + index)).unwrap())
        .collect();
    let mut endpoints = Vec::with_capacity(edge_count);
    let mut synapses = Vec::with_capacity(edge_count);
    for index in 0..edge_count {
        let row = &frame[64 + 8 * count + 16 * index..];
        let packed = word(row, 0);
        assert!(packed < 1 << 35);
        let source = u16::try_from(packed & 0xffff).unwrap();
        let target = u16::try_from((packed >> 16) & 0xffff).unwrap();
        assert!(usize::from(source) < count && usize::from(target) < count);
        let relation = match packed >> 32 {
            0 => SynapseRelationV1::Associative,
            1 => SynapseRelationV1::Temporal,
            2 => SynapseRelationV1::Causal,
            3 => SynapseRelationV1::Procedural,
            4 => SynapseRelationV1::Predictive,
            5 => SynapseRelationV1::Supports,
            6 => SynapseRelationV1::Inhibitory,
            7 => SynapseRelationV1::Contradicts,
            _ => unreachable!(),
        };
        let weight = FixedQ32(i64::from_le_bytes(row[8..16].try_into().unwrap()));
        endpoints.push((source, target));
        synapses.push(SynapseV1 { relation, weight });
    }
    let snapshot = EngramSnapshotV1 { synapses };
    let graph = IndexedSnapshot {
        snapshot: &snapshot,
        endpoints,
        offsets: Vec::new(),
    };
    graph.expand(&mut distance, u8::try_from(header[3]).unwrap());
    let mut output = frame[..64].to_vec();
    for value in distance {
        output.extend_from_slice(&u64::from(value).to_le_bytes());
    }
    output
}

fn main() {
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut offset = 0;
    while offset < input.len() {
        assert!(offset + 8 <= input.len());
        let size = usize::try_from(word(&input[offset..], 0)).unwrap();
        offset += 8;
        assert!(size <= 557120 && offset + size <= input.len());
        let answer = original(&input[offset..offset + size]);
        output
            .write_all(&u64::try_from(answer.len()).unwrap().to_le_bytes())
            .unwrap();
        output.write_all(&answer).unwrap();
        offset += size;
    }
    assert_eq!(offset, input.len());
    output.flush().unwrap();
}
