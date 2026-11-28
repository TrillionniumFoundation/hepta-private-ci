//! Bounded Ed25519 SSHSIG verification for the existing single-signer policy.
//!
//! Windows has no Unix inherited-descriptor paths. Verify the already pinned
//! signer and detached signature bytes with the existing Ed25519 dependency;
//! Unix retains its original OpenSSH verifier. The wire format and ignored
//! reserved field follow OpenSSH PROTOCOL.sshsig and sshsig_wrap_verify.

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;
use sha2::Digest as _;
use sha2::Sha256;
use sha2::Sha512;

use crate::AcceptanceError;

const HEADER: &[u8] = b"-----BEGIN SSH SIGNATURE-----\n";
const FOOTER: &[u8] = b"-----END SSH SIGNATURE-----\n";
const FOOTER_START: &[u8] = b"\n-----END SSH SIGNATURE-----";

pub(crate) fn verify(
    statement: &[u8],
    signature_bytes: &[u8],
    allowed_signers: &[u8],
    principal: &str,
    namespace: &str,
) -> Result<(), AcceptanceError> {
    if signature_bytes.len() > 4 * 1024 || allowed_signers.len() > 16 * 1024 {
        return Err(invalid("SSHSIG input exceeds the original read bound"));
    }
    if namespace.is_empty() || namespace.as_bytes().contains(&0) {
        return Err(invalid("SSHSIG namespace is invalid"));
    }
    let allowed = std::str::from_utf8(allowed_signers)
        .map_err(|_| invalid("allowed_signers is not UTF-8"))?;
    if !allowed.ends_with('\n') || allowed.contains('\r') || allowed.lines().count() != 1 {
        return Err(invalid(
            "SSHSIG requires the original single-line signer policy",
        ));
    }
    let fields = allowed.split_ascii_whitespace().collect::<Vec<_>>();
    if fields.len() != 3 || fields[0] != principal || fields[1] != "ssh-ed25519" {
        return Err(invalid("SSHSIG signer does not match the pinned principal"));
    }
    let allowed_blob = STANDARD
        .decode(fields[2])
        .map_err(|_| invalid("allowed_signers key is not valid base64"))?;

    let encoded = signature_bytes
        .strip_prefix(HEADER)
        .filter(|_| signature_bytes.ends_with(FOOTER))
        .ok_or_else(|| invalid("detached signature is not an OpenSSH SSHSIG envelope"))?;
    // OpenSSH consumes the first footer after the required header. Its base64
    // decoder ignores all six ASCII whitespace characters, including VT.
    let end = encoded
        .windows(FOOTER_START.len())
        .position(|window| window == FOOTER_START)
        .ok_or_else(|| invalid("SSHSIG footer is missing"))?;
    let compact = encoded[..end]
        .iter()
        .copied()
        .filter(|byte| !matches!(byte, b' ' | b'\t' | b'\r' | b'\n' | 0x0b | 0x0c))
        .collect::<Vec<_>>();
    let blob = STANDARD
        .decode(compact)
        .map_err(|_| invalid("SSHSIG body is not valid base64"))?;
    let payload = blob
        .strip_prefix(b"SSHSIG")
        .ok_or_else(|| invalid("SSHSIG preamble is invalid"))?;
    let mut envelope = Reader(payload);
    // OpenSSH accepts versions through 1, including version 0.
    if envelope.number()? > 1 {
        return Err(invalid("SSHSIG version is unsupported"));
    }
    let public_blob = envelope.string()?;
    let signed_namespace = envelope.string()?;
    let _reserved = envelope.string()?;
    let hash_algorithm = envelope.string()?;
    let signature_blob = envelope.string()?;
    if !envelope.0.is_empty() || signed_namespace != namespace.as_bytes() {
        return Err(invalid("SSHSIG namespace or trailing data differs"));
    }
    if public_blob != allowed_blob {
        return Err(invalid("SSHSIG key differs from the pinned allowed signer"));
    }
    let mut public = Reader(public_blob);
    let algorithm = public.string()?;
    let key: [u8; 32] = public
        .string()?
        .try_into()
        .map_err(|_| invalid("SSHSIG Ed25519 key must be 32 bytes"))?;
    let key = VerifyingKey::from_bytes(&key)
        .map_err(|_| invalid("SSHSIG Ed25519 key point is invalid"))?;
    if algorithm != b"ssh-ed25519" || !public.0.is_empty() || key.is_weak() {
        return Err(invalid("SSHSIG key is malformed or weak"));
    }
    let mut signature = Reader(signature_blob);
    if signature.string()? != b"ssh-ed25519" {
        return Err(invalid("SSHSIG signature algorithm differs"));
    }
    let value = Signature::from_slice(signature.string()?)
        .map_err(|_| invalid("SSHSIG Ed25519 signature must be 64 bytes"))?;
    if !signature.0.is_empty() {
        return Err(invalid("SSHSIG signature contains trailing data"));
    }
    let message_hash = match hash_algorithm {
        b"sha256" => Sha256::digest(statement).to_vec(),
        b"sha512" => Sha512::digest(statement).to_vec(),
        _ => return Err(invalid("SSHSIG hash algorithm is unsupported")),
    };
    let mut signed = b"SSHSIG".to_vec();
    put_string(&mut signed, namespace.as_bytes())?;
    // sshsig_wrap_verify ignores the envelope's reserved field and signs the
    // empty reserved string; retaining its bytes here would change OpenSSH's API.
    put_string(&mut signed, b"")?;
    put_string(&mut signed, hash_algorithm)?;
    put_string(&mut signed, &message_hash)?;
    key.verify_strict(&signed, &value)
        .map_err(|_| invalid("Ed25519 SSHSIG verification failed"))
}

struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    fn number(&mut self) -> Result<u32, AcceptanceError> {
        let bytes = self
            .0
            .get(..4)
            .ok_or_else(|| invalid("truncated SSHSIG length or version"))?;
        let value = u32::from_be_bytes(
            bytes
                .try_into()
                .map_err(|_| invalid("invalid SSHSIG integer"))?,
        );
        self.0 = &self.0[4..];
        Ok(value)
    }

    fn string(&mut self) -> Result<&'a [u8], AcceptanceError> {
        let length = usize::try_from(self.number()?)
            .map_err(|_| invalid("SSHSIG length exceeds the address space"))?;
        let value = self
            .0
            .get(..length)
            .ok_or_else(|| invalid("truncated SSHSIG field"))?;
        self.0 = &self.0[length..];
        Ok(value)
    }
}

fn put_string(output: &mut Vec<u8>, value: &[u8]) -> Result<(), AcceptanceError> {
    let length = u32::try_from(value.len()).map_err(|_| invalid("SSHSIG field is too large"))?;
    output.extend_from_slice(&length.to_be_bytes());
    output.extend_from_slice(value);
    Ok(())
}

fn invalid(message: &str) -> AcceptanceError {
    AcceptanceError::Invalid(message.to_owned())
}

#[cfg(test)]
#[path = "sshsig_tests.rs"]
mod tests;
