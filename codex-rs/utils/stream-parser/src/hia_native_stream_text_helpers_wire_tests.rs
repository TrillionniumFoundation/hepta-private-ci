use super::Operation;
use super::Request;
use super::decode;

fn reply(source: &[u8; 64], suffix: [u64; 4]) -> Vec<u8> {
    let mut output = source.to_vec();
    for value in suffix {
        output.extend_from_slice(&value.to_le_bytes());
    }
    output
}

#[test]
fn rejects_wrapper_extent_echo_and_suffix_corruption() {
    let source = Request {
        operation: Operation::Empty,
        selector: 0,
        state: 0,
        first: 0,
        second: 0,
    }
    .encode();
    let output = reply(&source, [1, 0, 1, 0]);
    assert!(matches!(
        decode(&source, /*returned*/ 96, &output),
        Ok(super::Reply {
            action: super::Action::Empty(true),
            next_state: 0
        })
    ));
    for returned in [
        0,
        95,
        97,
        u32::MAX as u64,
        (u32::MAX - 1) as u64,
        96 | (1_u64 << 32),
    ] {
        assert!(decode(&source, returned, &output).is_err());
    }
    for offset in [0, 8, 16, 24, 32, 40, 48, 56, 88] {
        let mut changed = output.clone();
        changed[offset] ^= 1;
        assert!(decode(&source, /*returned*/ 96, &changed).is_err());
    }
    for suffix in [
        [0, 0, 0, 0],
        [17, 0, 0, 0],
        [1, 0, 2, 0],
        [1, 1, 1, 0],
        [2, 1, 0, 0],
    ] {
        assert!(decode(&source, /*returned*/ 96, &reply(&source, suffix)).is_err());
    }
    assert!(decode(&source, /*returned*/ 96, &output[..95]).is_err());
    let mut excess = output;
    excess.push(0);
    assert!(decode(&source, /*returned*/ 96, &excess).is_err());
}

#[test]
fn rejects_collector_replay_and_wrong_child_domain() {
    let source = Request {
        operation: Operation::Collect,
        selector: 0,
        state: 1,
        first: 0,
        second: 0,
    }
    .encode();
    assert!(decode(&source, /*returned*/ 96, &reply(&source, [3, 2, 0, 0])).is_ok());
    for suffix in [
        [2, 1, 0, 0],
        [3, 1, 0, 0],
        [4, 3, 0, 0],
        [6, 2, 0, 0],
        [3, 2, 1, 0],
        [3, 4, 0, 0],
    ] {
        assert!(decode(&source, /*returned*/ 96, &reply(&source, suffix)).is_err());
    }
}

#[test]
fn rejects_extraction_state_outside_its_full_word_domain() {
    let source = Request {
        operation: Operation::Extract,
        selector: 4,
        state: 1,
        first: 0,
        second: 0,
    }
    .encode();
    assert!(
        decode(
            &source,
            /*returned*/ 96,
            &reply(&source, [12, 1, 0, 0])
        )
        .is_ok()
    );
    for state in [2, 1_u64 << 32, u64::MAX] {
        assert!(
            decode(
                &source,
                /*returned*/ 96,
                &reply(&source, [12, state, 0, 0])
            )
            .is_err()
        );
    }
}
