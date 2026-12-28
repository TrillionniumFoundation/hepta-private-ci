use jiff::Timestamp;

pub(super) fn seconds_now() -> String {
    seconds_at(Timestamp::now())
}

fn seconds_at(timestamp: Timestamp) -> String {
    format!("{timestamp:.0}")
}

#[cfg(test)]
#[path = "timestamp_tests.rs"]
mod tests;
