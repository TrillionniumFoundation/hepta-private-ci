use super::*;
use pretty_assertions::assert_eq;

struct UnavailableEntropy;

impl TryRngCore for UnavailableEntropy {
    type Error = std::io::Error;

    fn try_next_u32(&mut self) -> Result<u32, Self::Error> {
        Err(std::io::Error::other("entropy unavailable"))
    }

    fn try_next_u64(&mut self) -> Result<u64, Self::Error> {
        Err(std::io::Error::other("entropy unavailable"))
    }

    fn try_fill_bytes(&mut self, _destination: &mut [u8]) -> Result<(), Self::Error> {
        Err(std::io::Error::other("entropy unavailable"))
    }
}

#[test]
fn unavailable_entropy_rejects_product_nonce_without_clock_or_sequence_fallback() {
    let error = product_attempt_nonce_digest(
        &mut UnavailableEntropy,
        Digest32::of_bytes(b"query"),
        "capability",
        /*logical_start_ms*/ 150_000,
    )
    .expect_err("missing entropy must prevent query construction");
    assert_eq!(
        error.to_string(),
        CognitiveStoreError::Unavailable(
            "memory federation OS randomness is unavailable".to_string(),
        )
        .to_string()
    );
}
