use super::*;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

#[test]
fn live_receipt_snapshots_preserve_partial_reads_across_completion() {
    fn check_cursor(control: &mut DurableInferenceControl) -> Vec<u8> {
        checked(control.file.rewind());
        let mut expected = Vec::new();
        checked(control.file.read_to_end(&mut expected));
        assert!(expected.len() > 1);
        for offset in [0, expected.len() / 2, expected.len()] {
            let position = checked(u64::try_from(offset));
            checked(control.file.seek(SeekFrom::Start(position)));
            assert_eq!(owned_journal_bytes(control), expected);
            assert_eq!(checked(control.file.stream_position()), position);
            let mut suffix = Vec::new();
            checked(control.file.read_to_end(&mut suffix));
            assert_eq!(suffix.as_slice(), &expected[offset..]);
        }
        expected
    }

    let fixture = Fixture::new();
    let req = request("snapshot-cursor");
    let mut control = fixture.open();
    checked(assign(&mut control, &req));
    checked(control.begin_neuron_feature(/*now_ms*/ 10, req.clone(), runtime()));
    let pending = check_cursor(&mut control);
    let receipt =
        checked(control.record_neuron_feature_observation(&req, runtime(), observation(&req)));
    checked(verify_neuron_feature_receipt_v1(&req, &receipt));
    let completed = check_cursor(&mut control);
    assert!(completed.len() > pending.len());
    assert!(completed.starts_with(&pending));
    drop(control);
    assert_eq!(checked(fs::read(&fixture.0)), completed);
    let mut restored = fixture.open();
    assert_eq!(check_cursor(&mut restored), completed);
    assert_eq!(
        checked(restored.neuron_feature_record(&req)),
        Some(&NeuronFeatureJournalRecordV1 {
            request: req,
            runtime: runtime(),
            receipt: Some(receipt),
        })
    );
}
