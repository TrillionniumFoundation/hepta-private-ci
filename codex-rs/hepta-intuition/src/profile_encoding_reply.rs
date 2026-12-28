//! Inverse-only admission; no replacement preimage or fallback.
use super::Operation;
use super::SENTINEL;
use super::profile_digests;
use crate::qualified::CanonicalPolicyProfileV1;
use crate::qualified::CanonicalRiskRuleV1;
use codex_hepta_types::Digest32;

struct Reader<'a> {
    remaining: &'a [u8],
}

impl Reader<'_> {
    fn bytes(&mut self, expected: &[u8]) -> Option<()> {
        let actual = self.remaining.get(..expected.len())?;
        if actual != expected {
            return None;
        }
        self.remaining = self.remaining.get(expected.len()..)?;
        Some(())
    }
    fn number(&mut self, expected: u64, width: usize) -> Option<()> {
        let bytes = self.remaining.get(..width)?;
        let value = bytes.iter().try_fold(0_u64, |value, byte| {
            value.checked_mul(256)?.checked_add(u64::from(*byte))
        })?;
        if value != expected {
            return None;
        }
        self.remaining = self.remaining.get(width..)?;
        Some(())
    }
    fn risk_rule(&mut self, expected: CanonicalRiskRuleV1) -> Option<()> {
        let actual = match *self.remaining.first()? {
            0 => CanonicalRiskRuleV1::HighOnlySlowPath,
            1 => CanonicalRiskRuleV1::ElevatedAndHighSlowPath,
            2 => CanonicalRiskRuleV1::AlwaysSlowPath,
            _ => return None,
        };
        if actual != expected {
            return None;
        }
        self.remaining = self.remaining.get(1..)?;
        Some(())
    }
    fn digests(&mut self, expected: &[Digest32]) -> Option<()> {
        for digest in expected {
            self.bytes(digest.as_array())?;
        }
        Some(())
    }
}

fn word(bytes: &[u8], offset: usize) -> Option<u64> {
    Some(u64::from_le_bytes(
        bytes.get(offset..offset.checked_add(8)?)?.try_into().ok()?,
    ))
}

pub(super) fn admit<'a>(
    profile: &CanonicalPolicyProfileV1,
    operation: Operation,
    source: &[u8],
    written: u32,
    output: &'a [u8],
) -> Option<&'a [u8]> {
    let written = usize::try_from(written).ok()?;
    let start = 64_usize.checked_add(source.len())?;
    if source.len() != operation.source_len()
        || output.len() > 1_048_576
        || written < start
        || written > output.len()
    {
        return None;
    }
    for (index, value) in [1, operation.code(), 0, 0].iter().enumerate() {
        if word(source, index * 8)? != *value {
            return None;
        }
    }
    let expected = [
        1,
        operation.code(),
        u64::try_from(source.len()).ok()?,
        u64::try_from(written.checked_sub(start)?).ok()?,
        0,
        0,
        0,
        0,
    ];
    if expected
        .iter()
        .enumerate()
        .any(|(index, value)| word(output, index * 8) != Some(*value))
        || output.get(64..start)? != source
        || output.get(written..)?.iter().any(|byte| *byte != SENTINEL)
    {
        return None;
    }
    let payload = output.get(start..written)?;
    let mut reader = Reader { remaining: payload };
    match operation {
        Operation::Profile => {
            reader.bytes(b"hepta.intuition.canonical-policy-profile.v1\0")?;
            let id = profile.profile_id.as_str().as_bytes();
            reader.number(u64::try_from(id.len()).ok()?, 4)?;
            reader.bytes(id)?;
            reader.digests(&profile_digests(profile))?;
            for value in [
                profile.generation,
                profile.valid_from_sequence,
                profile.expires_after_sequence,
                profile.minimum_confidence.raw(),
            ] {
                reader.number(value, 8)?;
            }
            reader.number(u64::from(profile.maximum_ece_ppm), 4)?;
            reader.number(u64::from(profile.maximum_ood_false_acceptance_ppm), 4)?;
            reader.number(profile.maximum_in_domain_score.raw(), 8)?;
            reader.risk_rule(profile.risk_rule)?;
        }
        Operation::Qualification(profile_digest) => {
            reader.bytes(b"hepta.intuition.profile-qualification.v1\0")?;
            reader.bytes(profile_digest.as_array())?;
            reader.digests(&profile_digests(profile)[2..])?;
        }
    }
    reader.remaining.is_empty().then_some(payload)
}
