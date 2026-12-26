//! Original native ACL readback bounds and scope regressions.

use super::super::*;
use crate::token::LocalSid;
use pretty_assertions::assert_eq;
use windows_sys::Win32::Security::IsValidAcl;
use windows_sys::Win32::Security::IsValidSid;

pub(super) fn native_deny_entries(path: &Path, sid: &LocalSid) -> Result<Vec<(u8, u32)>> {
    // SAFETY: the existing path is live; this function owns the returned descriptor.
    let (dacl, descriptor) = unsafe { fetch_dacl_handle(path)? };
    let result = (|| {
        // A successful security query may return a null DACL. Neither ACL
        // validation nor GetAclInformation accepts that pointer.
        if dacl.is_null() {
            return Err(anyhow!("native fixture returned a null DACL"));
        }
        // SAFETY: the descriptor owns this non-null native ACL.
        if unsafe { IsValidAcl(dacl) } == 0 {
            return Err(anyhow!("native fixture returned an invalid ACL"));
        }
        let mut entries = Vec::new();
        let mut info: ACL_SIZE_INFORMATION = unsafe { std::mem::zeroed() };
        // SAFETY: the descriptor retains the ACL; info is writable and correctly sized.
        if unsafe {
            GetAclInformation(
                dacl,
                (&mut info as *mut ACL_SIZE_INFORMATION).cast(),
                std::mem::size_of::<ACL_SIZE_INFORMATION>() as u32,
                AclSizeInformation,
            )
        } == 0
        {
            return Err(std::io::Error::last_os_error().into());
        }
        let acl_start = dacl as usize;
        let acl_bytes_in_use = info.AclBytesInUse as usize;
        for index in 0..info.AceCount {
            let mut ace = std::ptr::null_mut();
            // SAFETY: the descriptor retains each ACE returned by the ACL query.
            if unsafe { GetAce(dacl, index, &mut ace) } == 0 {
                return Err(std::io::Error::last_os_error().into());
            }
            if ace.is_null()
                || !ace.cast::<ACCESS_DENIED_ACE>().is_aligned()
                || !native_ace_span_fits_acl(
                    acl_start,
                    acl_bytes_in_use,
                    ace as usize,
                    std::mem::size_of::<ACE_HEADER>(),
                )
            {
                return Err(anyhow!("native fixture returned an invalid ACE pointer"));
            }
            // SAFETY: the complete header lies within the retained ACL bytes.
            let header = unsafe { std::ptr::read_unaligned(ace.cast::<ACE_HEADER>()) };
            let ace_size = usize::from(header.AceSize);
            if !native_ace_span_fits_acl(acl_start, acl_bytes_in_use, ace as usize, ace_size) {
                return Err(anyhow!("native fixture ACE extends outside the ACL"));
            }
            if header.AceType == ACCESS_DENIED_ACE_TYPE {
                if !native_deny_sid_fits_ace(ace_size, /*sub_authority_count*/ 0) {
                    return Err(anyhow!("native fixture deny ACE has a truncated SID"));
                }
                let sid_offset = std::mem::offset_of!(ACCESS_DENIED_ACE, SidStart);
                // SAFETY: the fixed SID header is contained in the checked ACE.
                // Retain its original address, not SidStart in a stack copy.
                let trustee = unsafe { ace.cast::<u8>().add(sid_offset) }.cast::<c_void>();
                // SAFETY: the count byte is inside the checked fixed SID header.
                let sub_authority_count = unsafe {
                    *trustee.cast::<u8>().add(/*count*/ 1)
                };
                if !native_deny_sid_fits_ace(ace_size, sub_authority_count)
                    // SAFETY: the complete SID lies within the retained ACE.
                    || unsafe { IsValidSid(trustee) } == 0
                {
                    return Err(anyhow!("native fixture deny ACE has an invalid SID"));
                }
                // SAFETY: all fixed fields fit within the checked deny ACE.
                let deny = unsafe { std::ptr::read_unaligned(ace.cast::<ACCESS_DENIED_ACE>()) };
                // SAFETY: both SIDs are valid and live throughout the comparison.
                if unsafe { EqualSid(trustee, sid.as_ptr()) } != 0 {
                    entries.push((header.AceFlags, deny.Mask));
                }
            }
        }
        Ok(entries)
    })();
    // SAFETY: no ACL or ACE reference escapes the closure; release the owned descriptor.
    unsafe { LocalFree(descriptor as HLOCAL) };
    result
}

fn native_ace_span_fits_acl(
    acl_start: usize,
    acl_bytes_in_use: usize,
    ace_start: usize,
    span: usize,
) -> bool {
    if span < std::mem::size_of::<ACE_HEADER>() {
        return false;
    }
    let Some(first_ace) = acl_start.checked_add(std::mem::size_of::<ACL>()) else {
        return false;
    };
    let Some(acl_end) = acl_start.checked_add(acl_bytes_in_use) else {
        return false;
    };
    let Some(ace_end) = ace_start.checked_add(span) else {
        return false;
    };
    ace_start >= first_ace && ace_end <= acl_end
}

fn native_deny_sid_fits_ace(ace_size: usize, sub_authority_count: u8) -> bool {
    let Some(sid_bytes) = ace_size.checked_sub(std::mem::offset_of!(ACCESS_DENIED_ACE, SidStart))
    else {
        return false;
    };
    let required_bytes = 8 + usize::from(sub_authority_count) * 4;
    sid_bytes >= required_bytes
}

#[test]
fn native_ace_spans_reject_truncation_and_overflow() {
    let acl_start = 0x1000_usize;
    let acl_header = std::mem::size_of::<ACL>();
    let ace_header = std::mem::size_of::<ACE_HEADER>();
    let first_ace = acl_start + acl_header;
    let allocated = acl_header + 32;
    for (acl, bytes, ace, span, expected) in [
        (acl_start, allocated, first_ace, ace_header, true),
        (acl_start, allocated, first_ace, 32, true),
        (acl_start, allocated, acl_start, ace_header, false),
        (acl_start, allocated, first_ace - 1, ace_header, false),
        (acl_start, allocated, first_ace, ace_header - 1, false),
        (acl_start, allocated, first_ace + 1, 32, false),
        (acl_start, acl_header - 1, first_ace, ace_header, false),
        (usize::MAX - 1, 32, usize::MAX - 1, ace_header, false),
        (acl_start, allocated, usize::MAX - 1, 32, false),
    ] {
        assert_eq!(native_ace_span_fits_acl(acl, bytes, ace, span), expected);
    }
}

#[test]
fn native_deny_sid_spans_reject_truncated_sub_authorities() {
    let sid_offset = std::mem::offset_of!(ACCESS_DENIED_ACE, SidStart);
    for (size, count, expected) in [
        (sid_offset - 1, 0, false),
        (sid_offset + 7, 0, false),
        (sid_offset + 8, 0, true),
        (sid_offset + 11, 1, false),
        (sid_offset + 12, 1, true),
        (sid_offset + 12, u8::MAX, false),
    ] {
        assert_eq!(native_deny_sid_fits_ace(size, count), expected);
    }
}

#[test]
fn native_file_and_directory_denies_retain_full_masks_and_are_idempotent() -> Result<()> {
    let fixture = tempfile::tempdir()?;
    let sid = LocalSid::from_string("S-1-5-21-191-292-393-494")?;
    let mapping = GENERIC_MAPPING {
        GenericRead: FILE_GENERIC_READ,
        GenericWrite: FILE_GENERIC_WRITE,
        GenericExecute: FILE_GENERIC_EXECUTE,
        GenericAll: FILE_ALL_ACCESS,
    };
    for (kind, name, expected_mask) in [
        (DenyAceKind::Read, "read", FILE_GENERIC_READ),
        (
            DenyAceKind::Write,
            "write",
            FILE_WRITE_DATA
                | FILE_APPEND_DATA
                | FILE_WRITE_EA
                | FILE_WRITE_ATTRIBUTES
                | DELETE
                | FILE_DELETE_CHILD,
        ),
    ] {
        for directory in [false, true] {
            let path = fixture.path().join(format!("{name}-{directory}"));
            if directory {
                std::fs::create_dir(&path)?;
            } else {
                std::fs::write(&path, "preserved")?;
            }
            // SAFETY: the native fixture object and validated SID remain live.
            let first = unsafe { add_deny_ace(&path, sid.as_ptr(), kind)? };
            let after_first = native_deny_entries(&path, &sid)?;
            // SAFETY: repeat the repair against the same existing native object.
            let second = unsafe { add_deny_ace(&path, sid.as_ptr(), kind)? };
            let after_second = native_deny_entries(&path, &sid)?;
            assert_eq!((first, second), (true, false));
            assert_eq!(after_first, after_second);
            // Windows may split effective and inherit-only components. Preserve
            // every required right in each actual scope, without requiring one ACE.
            let known_flags =
                OBJECT_INHERIT_ACE | CONTAINER_INHERIT_ACE | u32::from(INHERIT_ONLY_ACE);
            let mut effective_mask = 0;
            let mut object_inherit_mask = 0;
            let mut container_inherit_mask = 0;
            for (flags, mut mask) in after_first {
                // Native ACEs may retain generic rights. Compare their file rights;
                // the raw before/after equality above still checks idempotence.
                // SAFETY: both pointers refer to initialized stack values.
                unsafe { MapGenericMask(&mut mask, &mapping) };
                assert_eq!(mask, expected_mask);
                assert_eq!(u32::from(flags) & !known_flags, 0);
                if flags & INHERIT_ONLY_ACE == 0 {
                    effective_mask |= mask;
                }
                if u32::from(flags) & OBJECT_INHERIT_ACE != 0 {
                    object_inherit_mask |= mask;
                }
                if u32::from(flags) & CONTAINER_INHERIT_ACE != 0 {
                    container_inherit_mask |= mask;
                }
            }
            assert_eq!(effective_mask, expected_mask);
            if directory {
                assert_eq!(
                    (object_inherit_mask, container_inherit_mask),
                    (expected_mask, expected_mask),
                );
            }
        }
    }
    Ok(())
}
