#[derive(Clone, Debug, Eq, PartialEq)]
pub enum LaneCContractError {
    EmptyCollection(&'static str),
    ZeroValue(&'static str),
    EmptyDigest(&'static str),
    DuplicateIdentity(&'static str),
    DigestMismatch(&'static str),
    InvalidState(&'static str),
    AuthorityGranted,
    LimitExceeded {
        field: &'static str,
        actual: usize,
        maximum: usize,
    },
}

impl fmt::Display for LaneCContractError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for LaneCContractError {}

