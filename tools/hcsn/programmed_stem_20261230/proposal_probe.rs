//! Test-only vector generator for the existing hepta-compiled-use crate.
use codex_hepta_compiled_use::*;
use codex_hepta_types::Digest32;

fn main() {
    let verifier = ActionVerifierV1 {
        generation: 7,
        grant: CapabilityGrantV1 {digest: Digest32::of_bytes(b"grant"), allowed: 31},
    };
    use ActionArgumentsV1::*;
    let args = vec![
        Click { target_digest: Digest32::of_bytes(b"element"), x: 3, y: 4 },
        ReadAccessibilityTree,
        TypeText { text: "数字 7".into() },
        Scroll { delta: i32::MIN },
        CaptureRegion { x: -1, y: i32::MAX, width: 4096, height: 4096 },
        TypeText { text: "x".repeat(160) },
    ];
    let actions: Vec<_> = args.into_iter().enumerate().map(|(i,arguments)| ActionFrameV1 {
        generation: 7, sequence: i as u64 + 1, capability_digest: verifier.grant.digest, arguments
    }).collect();
    let proposal = propose_compiled_use_v1(verifier, actions).unwrap();
    verify_compiled_use_proposal_v1(verifier, &proposal).unwrap();
    assert!(!proposal.authority.grants_any());
    let mut bad_bytes = 0;
    for frame in &proposal.actions {
        let raw = frame.encode().unwrap();
        assert_eq!(*frame, ActionFrameV1::decode(&raw).unwrap());
        for n in 0..raw.len() {
            let mut b = raw;
            b[n] ^= 1;
            assert!(ActionFrameV1::decode(&b).is_err());
            bad_bytes += 1;
        }
        for b in &raw { print!("{:02x}",b); }
        println!();
    }
    println!("{}",proposal.proposal_digest);
    println!("{}",bad_bytes);
}
