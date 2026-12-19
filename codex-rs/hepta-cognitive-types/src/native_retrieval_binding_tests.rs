use super::*;
use pretty_assertions::assert_eq;

#[test]
fn publication_ids_preserve_original_request_and_incarnation_bytes() {
    for (request, expected) in [
        (
            900,
            "retrieval-assignment-v2:98487b5337baf66d759a7bf51417262eb1036e71b0b7ac599fdad2f0a82be798",
        ),
        (
            901,
            "retrieval-assignment-v2:02bf30873b2305884e3a256a6147355a71c1da8769d914ecf35eb8f31979ebaa",
        ),
    ] {
        let actual = retrieval_assignment_record_id_v2(
            "memory-agent",
            9,
            request,
            Digest32::from_array([0x42; 32]),
        )
        .expect("original publication encoding");
        assert_eq!(actual.as_str(), expected);
    }
    let original =
        retrieval_assignment_record_id_v2("memory-agent", 9, 900, Digest32::from_array([0x42; 32]))
            .expect("original");
    for (owner, generation, publication) in [
        ("different-agent", 9, [0x42; 32]),
        ("memory-agent", 10, [0x42; 32]),
        ("memory-agent", 9, [0x43; 32]),
    ] {
        assert_ne!(
            retrieval_assignment_record_id_v2(
                owner,
                generation,
                900,
                Digest32::from_array(publication),
            )
            .expect("other publication"),
            original,
        );
    }
}

#[test]
fn original_maximum_and_zero_integer_encoding_is_unchanged() {
    let maximum = retrieval_assignment_record_id_v2(
        &"a".repeat(256),
        u64::MAX,
        u64::MAX,
        Digest32::from_array([255; 32]),
    )
    .expect("maximum original encoding");
    assert_eq!(
        maximum.as_str(),
        "retrieval-assignment-v2:8eabd8712c263390014701b5bb6b26fe3ce79353bcf0a84990c0bc99b58a6c70",
    );
    // Admission rejects zero generation separately; this encoder never silently
    // changed the original helper's domain, field widths or validation contract.
    let zero = retrieval_assignment_record_id_v2("memory-agent", 0, 0, Digest32::ZERO)
        .expect("original zero encoding");
    assert_eq!(
        zero.as_str(),
        "retrieval-assignment-v2:703b5ea1caca986fe4922d55c801c4a2007967fd8afb83554e323c4f66a95bdc",
    );
}
