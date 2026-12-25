use pretty_assertions::assert_eq;

use super::Identity;

#[test]
fn signed_stat_fields_preserve_the_original_identity_bits() {
    let identity = Identity::from_stat_values(
        /*device*/ i32::MIN,
        /*inode*/ i64::MIN,
        /*owner*/ u32::MAX,
        /*mode*/ -1_i32,
    );
    assert_eq!(
        identity,
        Identity {
            device: 0xffff_ffff_8000_0000,
            inode: 0x8000_0000_0000_0000,
            owner: u32::MAX,
            mode: u32::MAX,
        },
    );
}

#[test]
fn unsigned_stat_fields_and_narrow_modes_preserve_the_original_identity_bits() {
    let identity = Identity::from_stat_values(
        /*device*/ u64::MAX,
        /*inode*/ u64::MAX,
        /*owner*/ u32::MAX,
        /*mode*/ u16::MAX,
    );
    assert_eq!(
        identity,
        Identity {
            device: u64::MAX,
            inode: u64::MAX,
            owner: u32::MAX,
            mode: 65_535,
        },
    );
}
