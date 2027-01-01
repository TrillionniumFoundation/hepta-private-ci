//! Numeric ABI answers derived from the real timestamp and duration implementations.
use codex_utils_time::Timestamp;
use serde_json::json;
use serde_json::Value;
use std::time::Duration;

fn invalid() -> Value {
    json!({"status": u32::MAX, "reply_words": null})
}

pub fn evaluate(words: &[u64]) -> Value {
    if words.len() != 10
        || words[0] != 1
        || words[1] > 1
        || words[8] != 0
        || words[9] != 0
        || words[5] >= 1_000_000_000
        || (words[1] == 0 && (words[6] != 0 || words[7] != 0))
    {
        return invalid();
    }
    let (Ok(fetched_fraction), Ok(now_fraction)) =
        (u32::try_from(words[3]), u32::try_from(words[7]))
    else {
        return invalid();
    };
    let Some(fetched) = Timestamp::from_timestamp(words[2] as i64, fetched_fraction) else {
        return invalid();
    };
    let Some(now) = Timestamp::from_timestamp(words[6] as i64, now_fraction) else {
        return invalid();
    };
    let ttl = Duration::new(words[4], u32::try_from(words[5]).unwrap());
    let converted = codex_utils_time::duration_from_std(ttl);
    let eligible = !ttl.is_zero() && converted.is_some();
    if words[1] == 1 && !eligible {
        return invalid();
    }
    let mut reply = [0_u64; 16];
    reply[0] = 1;
    reply[4..14].copy_from_slice(words);
    if words[1] == 0 {
        reply[1] = u64::from(eligible);
    } else {
        let age = now.signed_duration_since(fetched);
        let nanos = age.whole_nanoseconds();
        reply[1] = if age <= converted.unwrap() { 2 } else { 0 };
        reply[2] = i64::try_from(nanos.div_euclid(1_000_000_000)).unwrap() as u64;
        reply[3] = u64::try_from(nanos.rem_euclid(1_000_000_000)).unwrap();
    }
    json!({"status": 128, "reply_words": reply})
}
