use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::process::Stdio;

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::verify;
use crate::test_support::private_tempdir;
use crate::test_support::ssh_keygen;

const PRINCIPAL: &str = "operator@example";
const NAMESPACE: &str = "hia-sshsig-equivalence-v1";

struct Fixture {
    temporary: TempDir,
    key: PathBuf,
    allowed: Vec<u8>,
    allowed_path: PathBuf,
}

impl Fixture {
    fn new() -> Self {
        let temporary = private_tempdir("SSHSIG independent reference");
        let key = temporary.path().join("operator-key");
        let output = ssh_keygen()
            .args(["-q", "-t", "ed25519", "-N", "", "-f"])
            .arg(&key)
            .output()
            .expect("start original OpenSSH key generator");
        assert!(
            output.status.success(),
            "generate reference key at {key:?}: status={:?}, stdout={}, stderr={}",
            output.status,
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        let public = fs::read_to_string(key.with_extension("pub")).expect("read public key");
        let fields = public.split_ascii_whitespace().collect::<Vec<_>>();
        assert_eq!(fields[0], "ssh-ed25519");
        let allowed = format!("{PRINCIPAL} {} {}\n", fields[0], fields[1]).into_bytes();
        let allowed_path = temporary.path().join("allowed_signers");
        fs::write(&allowed_path, &allowed).expect("write reference public policy");
        Self {
            temporary,
            key,
            allowed,
            allowed_path,
        }
    }

    fn sign(&self, statement: &[u8], hash: &str) -> Vec<u8> {
        let path = self.temporary.path().join("statement");
        let signature = path.with_extension("sig");
        if signature.exists() {
            fs::remove_file(&signature).expect("remove previous test signature");
        }
        fs::write(&path, statement).expect("write reference statement");
        let output = ssh_keygen()
            .args(["-Y", "sign", "-q", "-f"])
            .arg(&self.key)
            .args(["-n", NAMESPACE, "-O", &format!("hashalg={hash}")])
            .arg(&path)
            .output()
            .expect("run original OpenSSH signer");
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        fs::read(signature).expect("read original signature")
    }

    fn compare(
        &self,
        label: &str,
        statement: &[u8],
        signature: &[u8],
        namespace: &str,
        principal: &str,
    ) -> bool {
        let path = self.temporary.path().join("candidate.sig");
        fs::write(&path, signature).expect("write reference candidate");
        let mut child = ssh_keygen()
            .args(["-Y", "verify", "-f"])
            .arg(&self.allowed_path)
            .args(["-I", principal, "-n", namespace, "-s"])
            .arg(path)
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("run independent OpenSSH verifier");
        let written = child
            .stdin
            .take()
            .expect("verifier stdin")
            .write_all(statement);
        let reference = child.wait().expect("reap original verifier").success() && written.is_ok();
        let actual = verify(statement, signature, &self.allowed, principal, namespace);
        assert_eq!(actual.is_ok(), reference, "{label}: {actual:?}");
        reference
    }
}

fn dearmor(signature: &[u8]) -> Vec<u8> {
    let text = std::str::from_utf8(signature).expect("reference armored text");
    let compact = text
        .lines()
        .filter(|line| !line.starts_with("-----"))
        .collect::<String>();
    STANDARD.decode(compact).expect("reference binary SSHSIG")
}

fn armor(blob: &[u8]) -> Vec<u8> {
    let mut output = b"-----BEGIN SSH SIGNATURE-----\n".to_vec();
    for line in STANDARD.encode(blob).as_bytes().chunks(76) {
        output.extend_from_slice(line);
        output.push(b'\n');
    }
    output.extend_from_slice(b"-----END SSH SIGNATURE-----\n");
    output
}

fn fields(blob: &[u8]) -> Vec<Vec<u8>> {
    assert_eq!(&blob[..6], b"SSHSIG");
    let mut offset = 10;
    let mut fields = Vec::new();
    for _ in 0..5 {
        let size = u32::from_be_bytes(blob[offset..offset + 4].try_into().unwrap()) as usize;
        offset += 4;
        fields.push(blob[offset..offset + size].to_vec());
        offset += size;
    }
    assert_eq!(offset, blob.len());
    fields
}

fn assemble(version: u32, fields: &[Vec<u8>]) -> Vec<u8> {
    let mut output = b"SSHSIG".to_vec();
    output.extend_from_slice(&version.to_be_bytes());
    for field in fields {
        output.extend_from_slice(&u32::try_from(field.len()).unwrap().to_be_bytes());
        output.extend_from_slice(field);
    }
    output
}

#[test]
fn original_openssh_and_local_verifier_agree_on_both_hash_algorithms() {
    let fixture = Fixture::new();
    let page = (0..8193).map(|i| (i % 251) as u8).collect::<Vec<_>>();
    for hash in ["sha256", "sha512"] {
        for statement in [
            b"".as_slice(),
            b"statement\0\xff".as_slice(),
            page.as_slice(),
        ] {
            let signature = fixture.sign(statement, hash);
            assert!(fixture.compare(hash, statement, &signature, NAMESPACE, PRINCIPAL));
            let mut changed = statement.to_vec();
            changed.push(1);
            assert!(!fixture.compare(
                "changed statement",
                &changed,
                &signature,
                NAMESPACE,
                PRINCIPAL
            ));
            assert!(!fixture.compare("wrong namespace", statement, &signature, "other", PRINCIPAL));
            assert!(!fixture.compare("wrong principal", statement, &signature, NAMESPACE, "other"));
        }
    }
}

#[test]
fn every_binary_truncation_and_single_byte_drift_matches_openssh() {
    let fixture = Fixture::new();
    let statement = b"full parser and cryptographic boundary";
    let signature = fixture.sign(statement, "sha512");
    let blob = dearmor(&signature);
    assert!(fixture.compare("original", statement, &signature, NAMESPACE, PRINCIPAL));
    for end in 0..blob.len() {
        assert!(!fixture.compare(
            &format!("truncation {end}"),
            statement,
            &armor(&blob[..end]),
            NAMESPACE,
            PRINCIPAL
        ));
    }
    for index in 0..blob.len() {
        let mut changed = blob.clone();
        changed[index] ^= 1;
        fixture.compare(
            &format!("byte drift {index}"),
            statement,
            &armor(&changed),
            NAMESPACE,
            PRINCIPAL,
        );
    }
    let mut changed = blob.clone();
    changed.push(0);
    assert!(!fixture.compare(
        "trailing binary byte",
        statement,
        &armor(&changed),
        NAMESPACE,
        PRINCIPAL
    ));
    println!(
        "SSHSIG_OPENSSH_DIFFERENTIAL truncations={} byte_drifts={}",
        blob.len(),
        blob.len()
    );
}

#[test]
fn original_openssh_wire_variants_remain_accepted() {
    let fixture = Fixture::new();
    let statement = b"ignored reserved bytes and accepted armor";
    let signature = fixture.sign(statement, "sha256");
    let blob = dearmor(&signature);
    let mut parts = fields(&blob);
    assert!(fixture.compare(
        "version zero",
        statement,
        &armor(&assemble(/*version*/ 0, &parts)),
        NAMESPACE,
        PRINCIPAL
    ));
    parts[2] = b"reserved\0\xff".to_vec();
    assert!(fixture.compare(
        "ignored reserved",
        statement,
        &armor(&assemble(/*version*/ 1, &parts)),
        NAMESPACE,
        PRINCIPAL
    ));
    let mut spaced = b"-----BEGIN SSH SIGNATURE-----\n".to_vec();
    for byte in STANDARD.encode(&blob).bytes() {
        spaced.push(byte);
        spaced.extend_from_slice(b" \t\r\n\x0b\x0c");
    }
    spaced.extend_from_slice(b"\n-----END SSH SIGNATURE-----\n");
    assert!(fixture.compare(
        "all ASCII whitespace",
        statement,
        &spaced,
        NAMESPACE,
        PRINCIPAL
    ));
    let mut duplicate_footer = signature;
    duplicate_footer.extend_from_slice(b"ignored suffix\n-----END SSH SIGNATURE-----\n");
    assert!(fixture.compare(
        "first footer",
        statement,
        &duplicate_footer,
        NAMESPACE,
        PRINCIPAL
    ));
}

#[test]
fn malformed_lengths_keys_signatures_and_future_versions_match_openssh() {
    let fixture = Fixture::new();
    let statement = b"malformed wire values";
    let signature = fixture.sign(statement, "sha512");
    let blob = dearmor(&signature);
    let original = fields(&blob);
    for version in [2, u32::MAX] {
        assert!(!fixture.compare(
            "future version",
            statement,
            &armor(&assemble(version, &original)),
            NAMESPACE,
            PRINCIPAL
        ));
    }
    for (index, value) in [
        (0, b"ssh-rsa".as_slice()),
        (1, b"wrong\0namespace".as_slice()),
        (3, b"sha1".as_slice()),
        (4, b"".as_slice()),
    ] {
        let mut changed = original.clone();
        changed[index] = value.to_vec();
        assert!(!fixture.compare(
            "field substitution",
            statement,
            &armor(&assemble(/*version*/ 1, &changed)),
            NAMESPACE,
            PRINCIPAL
        ));
    }
    for index in [10, 10 + 4 + original[0].len()] {
        let mut changed = blob.clone();
        changed[index..index + 4].copy_from_slice(&u32::MAX.to_be_bytes());
        assert!(!fixture.compare(
            "oversized length",
            statement,
            &armor(&changed),
            NAMESPACE,
            PRINCIPAL
        ));
    }
    for length in [0, 1, 31, 63, 65, 127] {
        let mut changed = original.clone();
        let mut value = vec![0, 0, 0, 11];
        value.extend_from_slice(b"ssh-ed25519");
        value.extend_from_slice(&u32::try_from(length).unwrap().to_be_bytes());
        value.resize(value.len() + length, /*value*/ 0);
        changed[4] = value;
        assert!(!fixture.compare(
            "signature extent",
            statement,
            &armor(&assemble(/*version*/ 1, &changed)),
            NAMESPACE,
            PRINCIPAL
        ));
    }
    // Exercise the full scalar-order boundary and small-order R encodings,
    // in addition to every one-bit drift of a real OpenSSH signature above.
    let order = [
        0xed, 0xd3, 0xf5, 0x5c, 0x1a, 0x63, 0x12, 0x58, 0xd6, 0x9c, 0xf7, 0xa2, 0xde, 0xf9, 0xde,
        0x14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10,
    ];
    let mut scalar_order = original[4].clone();
    let end = scalar_order.len();
    scalar_order[end - 32..].copy_from_slice(&order);
    let mut small_order_r = original[4].clone();
    small_order_r[19..51].fill(0);
    small_order_r[19] = 1;
    let mut zero_signature = original[4].clone();
    zero_signature[19..].fill(0);
    for value in [scalar_order, small_order_r, zero_signature] {
        let mut changed = original.clone();
        changed[4] = value;
        assert!(!fixture.compare(
            "scalar and point boundary",
            statement,
            &armor(&assemble(/*version*/ 1, &changed)),
            NAMESPACE,
            PRINCIPAL,
        ));
    }
}
