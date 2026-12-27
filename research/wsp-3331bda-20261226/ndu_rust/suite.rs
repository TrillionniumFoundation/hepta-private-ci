//! Synthetic numerical transcript. No privileged services or external writes.
#![forbid(unsafe_code)]
use codex_hepta_ndu::{
    NduError, RecursiveUtilityError as E, RecursiveUtilityPath, UtilityEvent,
    evaluate_recursive_utility, mul_q32_ties_even,
};
use codex_hepta_types::{AuthorityPosture, Digest32, FixedQ32};
use std::io::{self, Read, Write};

fn take<const N: usize>(src: &mut impl Read) -> [u8; N] {
    let mut data = [0_u8; N];
    src.read_exact(&mut data).expect("input frame");
    data
}

fn q(src: &mut impl Read) -> FixedQ32 {
    FixedQ32::from_raw(i64::from_le_bytes(take(src)))
}

fn tag(src: &mut impl Read) -> Digest32 {
    Digest32::from_array(take(src))
}

fn count(src: &mut impl Read) -> usize {
    u32::from_le_bytes(take(src)) as usize
}

fn status(err: E) -> u8 {
    match err {
        E::InvalidBounds => 1,
        E::InvalidDiscount => 2,
        E::Horizon => 3,
        E::Arithmetic => 5,
        E::MissingDigest => 7,
        E::Sequence => 8,
        E::DuplicateEvent => 9,
    }
}

fn product(src: &mut impl Read, dst: &mut impl Write) -> io::Result<()> {
    let a = q(src);
    let b = q(src);
    let (x, overflow) = match mul_q32_ties_even(a, b) {
        Ok(v) => (v.raw(), 0),
        Err(NduError::Arithmetic) => (0, 1),
        Err(_) => panic!("unexpected product error"),
    };
    dst.write_all(&x.to_le_bytes())?;
    dst.write_all(&[overflow])
}

fn replay(src: &mut impl Read, dst: &mut impl Write) -> io::Result<()> {
    let n = count(src);
    assert!(n <= 513);
    let terminal = q(src);
    let lower = q(src);
    let upper = q(src);
    let events = (0..n).map(|_| (q(src), q(src))).collect::<Vec<_>>();
    let path = RecursiveUtilityPath {
        terminal, lower, upper,
        objective_digest: tag(src),
        episode_digest: tag(src),
        coefficient_digest: tag(src),
        units_digest: tag(src),
        terminal_outcome_digest: tag(src),
        events: events.into_iter().map(|(instant, discount)| UtilityEvent {
            instant, discount,
            sequence: u64::from_le_bytes(take(src)),
            event_digest: tag(src),
            preference_digest: tag(src),
        }).collect(),
    };
    let old = path.clone();
    let result = evaluate_recursive_utility(&path);
    assert_eq!(path, old);
    match result {
        Err(e) => dst.write_all(&[status(e)]),
        Ok(receipt) => {
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert!(!receipt.evidence_digest.is_zero());
            assert_eq!(receipt.values.len(), n + 1);
            dst.write_all(&[0])?;
            dst.write_all(&receipt.projection_count.to_le_bytes())?;
            for x in &receipt.values {
                dst.write_all(&x.raw().to_le_bytes())?;
            }
            // Continuations are outside the receipt. Query the upstream multiplier separately.
            for (event, next) in path.events.iter().zip(&receipt.values[1..]) {
                let c = mul_q32_ties_even(event.discount, *next).expect("bounded continuation");
                dst.write_all(&c.raw().to_le_bytes())?;
            }
            Ok(())
        }
    }
}

fn main() -> io::Result<()> {
    let mut src = io::BufReader::new(io::stdin().lock());
    let mut dst = io::BufWriter::new(io::stdout().lock());
    assert_eq!(&take::<4>(&mut src), b"NDU1");
    let pairs = count(&mut src);
    let paths = count(&mut src);
    assert!(pairs <= 1_000_000 && paths <= 100_000);
    for _ in 0..pairs { product(&mut src, &mut dst)?; }
    for _ in 0..paths { replay(&mut src, &mut dst)?; }
    assert_eq!(src.read(&mut [0])?, 0);
    dst.flush()
}
