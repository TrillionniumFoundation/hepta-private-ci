//! Experimental standalone HCLA/V1 records. This is NOT a registered Cell V1
//! journal record kind and must not be appended to that existing codec.

use crate::local_attempt::*;

const INTENT_LEN: usize = 391;
const OBSERVATION_LEN: usize = 526;

pub fn encode(record: &Record) -> Result<Vec<u8>, Error> {
    let (kind, intent) = match record {
        Record::Intent(intent) => { intent.validate()?; (0, intent) }
        Record::Observation(observation) => { observation.validate()?; (1, &observation.intent) }
    };
    let mut bytes = Vec::with_capacity(OBSERVATION_LEN);
    bytes.extend_from_slice(b"HCLA\x01");
    bytes.push(kind);
    for digest in [intent.scope, intent.owner_epoch, intent.intent_id] { bytes.extend_from_slice(&digest); }
    bytes.push(intent.subject.phase() as u8);
    for digest in intent.subject.commitments() { bytes.extend_from_slice(&digest); }
    for digest in [intent.request, intent.artifact, intent.numeric_profile,
        intent.accounting_manifest, intent.reservation, intent.clock_domain]
    { bytes.extend_from_slice(&digest); }
    if let Record::Observation(observation) = record {
        bytes.push(observation.outcome as u8);
        bytes.extend_from_slice(&observation.evidence);
        for measurement in observation.usage {
            let (tag, value) = match measurement {
                Measurement::Unknown => (0, 0_u128),
                Measurement::Measured(value) => (1, value),
            };
            bytes.push(tag);
            bytes.extend_from_slice(&value.to_le_bytes());
        }
    }
    Ok(bytes)
}

struct Reader<'a> { bytes: &'a [u8], position: usize }

impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], Error> {
        let end = self.position.checked_add(N).ok_or(Error::InvalidRecord)?;
        let result = self.bytes.get(self.position..end).ok_or(Error::InvalidRecord)?
            .try_into().map_err(|_| Error::InvalidRecord)?;
        self.position = end;
        Ok(result)
    }
}

pub fn decode(bytes: &[u8]) -> Result<Record, Error> {
    if !matches!(bytes.len(), INTENT_LEN | OBSERVATION_LEN) { return Err(Error::InvalidRecord); }
    let mut read = Reader { bytes, position: 0 };
    if read.take::<5>()? != *b"HCLA\x01" { return Err(Error::InvalidRecord); }
    let kind = read.take::<1>()?[0];
    if !matches!((kind, bytes.len()), (0, INTENT_LEN) | (1, OBSERVATION_LEN)) {
        return Err(Error::InvalidRecord);
    }
    let scope = read.take()?;
    let owner_epoch = read.take()?;
    let intent_id = read.take()?;
    let phase = read.take::<1>()?[0];
    let a = read.take()?;
    let b = read.take()?;
    let c = read.take()?;
    if phase != 3 && c != [0; 32] { return Err(Error::InvalidRecord); }
    let subject = match phase {
        0 => Subject::Decision { operation: a, snapshot: b },
        1 => Subject::CommitValidation { proposed_record: a, snapshot: b },
        2 => Subject::ColdRecovery { episode: a, source_record: b },
        3 => Subject::Candidate { original_action: a, complete_prefix: b, candidate: c },
        _ => return Err(Error::InvalidRecord),
    };
    let intent = LocalAttemptIntentV1 { scope, owner_epoch, intent_id, subject,
        request: read.take()?, artifact: read.take()?, numeric_profile: read.take()?,
        accounting_manifest: read.take()?, reservation: read.take()?, clock_domain: read.take()? };
    intent.validate()?;
    let record = if kind == 0 { Record::Intent(intent) } else {
        let outcome = match read.take::<1>()?[0] {
            0 => Outcome::Returned,
            1 => Outcome::Rejected,
            2 => Outcome::Unresolved,
            _ => return Err(Error::InvalidRecord),
        };
        let evidence = read.take()?;
        let mut usage = [Measurement::Unknown; 6];
        for value in &mut usage {
            let tag = read.take::<1>()?[0];
            let raw = u128::from_le_bytes(read.take()?);
            *value = match (tag, raw) {
                (0, 0) => Measurement::Unknown,
                (1, raw) => Measurement::Measured(raw),
                _ => return Err(Error::InvalidRecord),
            };
        }
        let observation = LocalAttemptObservationV1 { intent, outcome, evidence, usage };
        observation.validate()?;
        Record::Observation(observation)
    };
    if read.position != bytes.len() { return Err(Error::InvalidRecord); }
    Ok(record)
}
