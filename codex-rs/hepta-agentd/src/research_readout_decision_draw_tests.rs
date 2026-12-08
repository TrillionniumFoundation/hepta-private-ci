//! Reader mechanics only: bytes are supplied fixtures, never actual OS draws.
use super::*;
use pretty_assertions::assert_eq;

struct PartialFailure {calls:u32}
impl Read for PartialFailure {
    fn read(&mut self,buffer:&mut [u8]) -> std::io::Result<usize> {
        self.calls+=1;
        if self.calls==1 {buffer[..2].copy_from_slice(&[0x11,0x22]);Ok(2)}
        else {Err(std::io::Error::other("original incomplete read"))}
    }
}
#[test]
fn partial_original_entropy_is_retained_without_completing_a_second_operation() {
    let mut reader=PartialFailure {calls:0};let captured=capture_entropy(&mut reader);
    assert_eq!((&captured.bytes[..captured.length],captured.read_calls),(&[0x11,0x22][..],2));
    assert!(captured.complete().is_err());assert_eq!(reader.calls,2);
    assert_eq!(captured.report()["complete_words"],0);
}
#[test]
fn complete_supplied_word_retains_all_bytes_and_never_consumes_a_second_word() -> Result<()> {
    let mut reader=std::io::Cursor::new([1,2,3,4,5,6,7,8]);let captured=capture_entropy(&mut reader);
    assert_eq!(captured.complete()?,[1,2,3,4]);assert_eq!((captured.read_calls,reader.position()),(1,4));
    assert_eq!(captured.report()["complete_words"],1);Ok(())
}
