use super::Fixture;
use super::journal_bytes;
use crate::cell_test_support::Encoder;
use crate::cell_test_support::checked;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::proposal;
use crate::*;
use pretty_assertions::assert_eq;
use std::io::Write;

// Captured by executing the original owner at f3f73e2a24371ddea2d72e50733649bb4c50d298,
// before introducing typed kernels. Includes the header, admission and commit.
const SPARSE_JOURNAL_HEX: &str = concat!(
    "48505441434a30333b044f70300a2a52fd4b2b8d72811f8bdd6358dcd428cd6c3daac10d18303a95000001f903000000",
    "0000000000000000000000000000000000000000010fbc262210e04d41527c899a20e438336e18a80433a3ee811816c2",
    "a298f93bcd89780072d36f4bf2be2f2a808bf642d18711379d22dd808f1a1c2e987d1ea24ac7575274a20d035b5a72ba",
    "a824b2b6f8fcc29ab184bd322947dd27b6168ab1aa000000000000000000000000000000000000000000000000000000",
    "000000000000000000000000096f7065726174696f6e415d8c8123328beeb9b4abdaef1c217627801f7182458f26d3df",
    "10e2fae094510000000000000064000000000000000b000000000000004b63656c6c2d696e6665723a30306366643366",
    "373234646231303136613037366634383930333437613131643931346332316466636561383665313833643336656336",
    "6566353564363865330000000000000006636f6e66696700000000000000056d6f64656c00000000000000019ff94c3e",
    "b0c1d350b76101c553e6e70c1178b96fc7fd738182e39e2a3f1b9ebe9f2e6d33a3717ee826353a404ba4618d1aeeb687",
    "9ad7936bce8ed5f46814924d9a129038d9a00aed0cf6a7ea059ca50a813449061ab87848cf1a13eafdf33b2ccbef6b68",
    "41fca6b73bea3b16a32a02615feb15366c954d82392f67622f8393ac0000000000000002000000000100000000000000",
    "0080000000000000000000050100000000000000001f0e32eb461e20f2ad8ea83cab7465271025b189ff445997e19129",
    "4879291671000002c8000000000000000000000000000000000000000000000000010000000000000064000000000000",
    "000c000000000000000d0fbc262210e04d41527c899a20e438336e18a80433a3ee811816c2a298f93bcdd454bec656d3",
    "2723404961023ed9cb3c37221687c40b498a57b3eefa93c4c5f4a767a3f738f9a757a31ab2737e4f4dab63c94f608d3d",
    "45cebbd5c926a6e311511e6ed65d77d6364eeaed5a745ba5c4985ae2b700dd85d7cf7f027bdf294a33fccbef6b6841fc",
    "a6b73bea3b16a32a02615feb15366c954d82392f67622f8393ac0000000000000001000000000000000a000000000000",
    "000500000000010000000000000000800000000000000000000000000000000000000000000000000000000000000000",
    "000500000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000",
    "00096f7065726174696f6ecbef6b6841fca6b73bea3b16a32a02615feb15366c954d82392f67622f8393ac415d8c8123",
    "328beeb9b4abdaef1c217627801f7182458f26d3df10e2fae094511e6ed65d77d6364eeaed5a745ba5c4985ae2b700dd",
    "85d7cf7f027bdf294a33fcc7575274a20d035b5a72baa824b2b6f8fcc29ab184bd322947dd27b6168ab1aa0000000000",
    "000000000000000000000000000000000000000000000000000000fea7eca2ae9487a5d00a1989ac00cd99e2fb8cdf13",
    "29cba2b4a98dab3cc4ac25433fb878403ea91aff35f1aeaa7fba88b6e12f7402d7bca508bd04029bebbf7f0000000000",
    "0000016100000000000e4e1c000000000001e8480000000000000000030000000000000001610100000000000f424000",
    "000000000000016201000000000000000000000000000000076162737461696e01000000000000000000000000000000",
    "1400000000000000030000000000001000000000000000100000000000000001c0000000000000000500000000000000",
    "00e4c0869b9d318e151bb26c41abc682e8850900f0cb2aaf2c33d59288b14afe10",
);

fn sparse_journal_bytes() -> Vec<u8> {
    SPARSE_JOURNAL_HEX
        .as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            checked(u8::from_str_radix(
                checked(std::str::from_utf8(pair)),
                /*radix*/ 16,
            ))
        })
        .collect()
}

#[test]
fn default_sparse_owner_preserves_frozen_journal_bytes() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let proposal = proposal(&mut journal, input("run1"));
    checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 13,
    ));
    assert_eq!(journal_bytes(&mut journal), sparse_journal_bytes());
}

#[test]
fn original_sparse_journal_recovers_without_model_dispatch() {
    let fixture = Fixture::new();
    let mut file = fixture.file("journal");
    checked(file.write_all(&sparse_journal_bytes()));
    checked(file.sync_all());
    drop(file);
    // Restore this fixture's frozen admission and commit anchors too.
    // A fresh witness cannot legitimately jump directly to journal sequence 2.
    let mut witness = fixture.witness();
    let admitted = JournalAnchor {
        sequence: 1,
        checkpoint_digest: checked(
            "1f0e32eb461e20f2ad8ea83cab7465271025b189ff445997e191294879291671".parse(),
        ),
    };
    let committed = JournalAnchor {
        sequence: 2,
        checkpoint_digest: checked(
            "e4c0869b9d318e151bb26c41abc682e8850900f0cb2aaf2c33d59288b14afe10".parse(),
        ),
    };
    checked(witness.compare_and_swap(/*expected*/ None, admitted));
    checked(witness.compare_and_swap(Some(admitted), committed));
    drop(witness);
    let journal = fixture.open();
    let replayed = checked(enter_cell_step(
        &definition(),
        &journal,
        &Encoder,
        input("run1"),
        /*now_micros*/ 20,
    ));
    let CellStepEntryV1::Replayed(receipt) = replayed else {
        panic!("frozen committed request was prepared again")
    };
    assert_eq!(receipt.selected_candidate, id("a"));
    assert_eq!(
        receipt.checkpoint_after,
        checked("fea7eca2ae9487a5d00a1989ac00cd99e2fb8cdf1329cba2b4a98dab3cc4ac25".parse())
    );
    assert_eq!(
        checked(definition().semantic_digest()),
        checked("89780072d36f4bf2be2f2a808bf642d18711379d22dd808f1a1c2e987d1ea24a".parse())
    );
}
