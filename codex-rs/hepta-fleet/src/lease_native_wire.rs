use super::AllocationGrant;
use super::Error;
use super::HostObservation;
use super::Resources;

pub(super) const TEXT_BYTES: usize = 136;
pub(super) const HOST_BYTES: usize = 320;
pub(super) const GRANT_BYTES: usize = 880;
pub(super) const FOLD_HEADER_BYTES: usize = 192;
pub(super) const FOLD_ROW_BYTES: usize = 176;
pub(super) const FOLD_ROWS: usize = 256;
const REPLY_HEADER_BYTES: usize = 64;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Operation {
    ResourceAdd = 1,
    ResourceFits = 2,
    HostAdmission = 3,
    Issue = 4,
    RenewOrRevoke = 5,
    CommitmentFold = 6,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct Reply {
    pub(super) status: u64,
    pub(super) values: [u64; 3],
}

pub(super) struct Request {
    operation: Operation,
    bytes: Vec<u8>,
}

impl Request {
    pub(super) fn new(operation: Operation, bytes: usize) -> Self {
        let mut request = Self {
            operation,
            bytes: vec![0; bytes],
        };
        request.word(/* offset */ 0, /* value */ 1);
        request.word(/* offset */ 8, operation as u64);
        request
    }

    pub(super) fn word(&mut self, offset: usize, value: u64) {
        self.bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }

    pub(super) fn text(&mut self, offset: usize, value: &str) -> Result<(), Error> {
        let length = u64::try_from(value.len()).map_err(|_| Error::NativeBoundary)?;
        self.word(offset, length);
        let prefix = value.len().min(128);
        self.bytes[offset + 8..offset + 8 + prefix].copy_from_slice(&value.as_bytes()[..prefix]);
        Ok(())
    }

    pub(super) fn resources(&mut self, offset: usize, value: Resources) {
        for (index, value) in [
            value.cpu_millis,
            value.memory_bytes,
            value.accelerator_millis,
        ]
        .into_iter()
        .enumerate()
        {
            self.word(offset + index * 8, value);
        }
    }

    pub(super) fn host(&mut self, offset: usize, value: &HostObservation) -> Result<(), Error> {
        self.word(offset, value.generation);
        self.word(offset + 8, value.observed_at_ms);
        self.word(offset + 16, value.valid_until_ms);
        self.resources(offset + 24, value.capacity);
        self.text(offset + 48, &value.host_id)?;
        self.text(offset + 48 + TEXT_BYTES, &value.failure_domain_id)
    }

    pub(super) fn grant(&mut self, offset: usize, value: &AllocationGrant) -> Result<(), Error> {
        self.word(offset, value.host_generation);
        self.word(offset + 8, value.authority_epoch);
        self.word(offset + 16, value.lease_generation);
        self.word(offset + 24, value.expires_at_ms);
        self.resources(offset + 32, value.resources);
        self.word(offset + 56, u64::from(value.revoked));
        for (index, text) in [
            &value.allocation_id,
            &value.request_id,
            &value.principal_id,
            &value.host_id,
            &value.failure_domain_id,
            &value.semantic_digest,
        ]
        .into_iter()
        .enumerate()
        {
            self.text(offset + 64 + index * TEXT_BYTES, text)?;
        }
        Ok(())
    }

    pub(super) fn run(&self) -> Result<Reply, Error> {
        let mut output = vec![0xA5; REPLY_HEADER_BYTES + self.bytes.len()];
        let written = codex_utils_hia_native::fleet_lease(&self.bytes, &mut output, &mut [])
            .map_err(|_| Error::NativeBoundary)?;
        self.admit(written, &output)
    }

    pub(super) fn admit(&self, written: u32, output: &[u8]) -> Result<Reply, Error> {
        let expected = REPLY_HEADER_BYTES + self.bytes.len();
        if usize::try_from(written).map_err(|_| Error::NativeBoundary)? != expected
            || output.len() != expected
            || output[REPLY_HEADER_BYTES..] != self.bytes
        {
            return Err(Error::NativeBoundary);
        }
        let mut words = [0_u64; 8];
        for (index, bytes) in output[..REPLY_HEADER_BYTES].chunks_exact(8).enumerate() {
            words[index] = u64::from_le_bytes(bytes.try_into().map_err(|_| Error::NativeBoundary)?);
        }
        if words[0] != 1 || words[1] != self.operation as u64 || words[6] != 0 || words[7] != 0 {
            return Err(Error::NativeBoundary);
        }
        let reply = Reply {
            status: words[2],
            values: [words[3], words[4], words[5]],
        };
        self.admit_domain(reply)
    }

    fn admit_domain(&self, reply: Reply) -> Result<Reply, Error> {
        let accepted = match self.operation {
            Operation::ResourceAdd | Operation::ResourceFits | Operation::CommitmentFold => {
                reply.status == 0
            }
            Operation::HostAdmission | Operation::Issue => matches!(reply.status, 0 | 1),
            Operation::RenewOrRevoke => matches!(reply.status, 1..=3),
        };
        if accepted {
            return Ok(reply);
        }
        let permitted = match self.operation {
            Operation::ResourceAdd | Operation::CommitmentFold => reply.status == 45,
            Operation::ResourceFits => false,
            Operation::HostAdmission => matches!(reply.status, 32 | 35 | 36 | 37 | 41),
            Operation::Issue => matches!(reply.status, 32..=36 | 38 | 39 | 41 | 42),
            Operation::RenewOrRevoke => matches!(reply.status, 32..=34 | 39..=45),
        };
        if !permitted {
            return Err(Error::NativeBoundary);
        }
        if reply.status == 32 {
            if reply.values[1..] != [0, 0] {
                return Err(Error::NativeBoundary);
            }
            let field = match (self.operation, reply.values[0]) {
                (Operation::Issue | Operation::RenewOrRevoke, 1) => "allocation",
                (Operation::Issue, 2) => "request",
                (Operation::Issue, 3) => "principal",
                (Operation::Issue | Operation::HostAdmission, 4) => "host",
                (Operation::Issue | Operation::HostAdmission, 5) => "failure domain",
                _ => return Err(Error::NativeBoundary),
            };
            return Err(Error::InvalidIdentity(field));
        }
        if reply.values != [0; 3] {
            return Err(Error::NativeBoundary);
        }
        Err(match reply.status {
            33 => Error::InvalidDigest,
            34 => Error::InvalidTime,
            35 => Error::InvalidGeneration,
            36 => Error::HostCapacity,
            37 => Error::CapacityExceeded,
            38 => Error::GrantCapacityExceeded,
            39 => Error::HostNotFound,
            40 => Error::AllocationNotFound,
            41 => Error::Conflict,
            42 => Error::StaleHost,
            43 => Error::StaleLease,
            44 => Error::Revoked,
            45 => Error::ArithmeticOverflow,
            _ => Error::NativeBoundary,
        })
    }
}

#[cfg(test)]
#[path = "lease_native_wire_tests.rs"]
mod tests;
