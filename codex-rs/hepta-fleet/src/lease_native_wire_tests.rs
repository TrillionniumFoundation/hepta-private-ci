use super::*;
use pretty_assertions::assert_eq;

fn response(request: &Request, status: u64, values: [u64; 3]) -> Vec<u8> {
    let mut bytes = Vec::new();
    for word in [
        1,
        request.operation as u64,
        status,
        values[0],
        values[1],
        values[2],
        0,
        0,
    ] {
        bytes.extend_from_slice(&word.to_le_bytes());
    }
    bytes.extend_from_slice(&request.bytes);
    bytes
}

#[test]
fn reply_admission_rejects_each_header_reserved_and_echo_byte_change() -> Result<(), Error> {
    let mut request = Request::new(Operation::ResourceAdd, /* bytes */ 64);
    request.resources(
        /* offset */ 16,
        Resources {
            cpu_millis: u64::MAX,
            memory_bytes: 1 << 63,
            accelerator_millis: 7,
        },
    );
    let reply = response(&request, /* status */ 0, [u64::MAX, 1 << 63, 7]);
    let length = u32::try_from(reply.len()).map_err(|_| Error::NativeBoundary)?;
    assert_eq!(
        request.admit(length, &reply)?,
        Reply {
            status: 0,
            values: [u64::MAX, 1 << 63, 7]
        }
    );
    for index in (0..24).chain(48..reply.len()) {
        let mut changed = reply.clone();
        changed[index] ^= 1;
        assert_eq!(
            request.admit(length, &changed),
            Err(Error::NativeBoundary),
            "byte {index}"
        );
    }
    assert_eq!(
        request.admit(length - 1, &reply),
        Err(Error::NativeBoundary)
    );
    assert_eq!(
        request.admit(length, &reply[..reply.len() - 1]),
        Err(Error::NativeBoundary)
    );
    let mut trailing = reply;
    trailing.push(0);
    assert_eq!(request.admit(length, &trailing), Err(Error::NativeBoundary));
    Ok(())
}

#[test]
fn domain_errors_require_the_original_command_field_and_zero_payload() -> Result<(), Error> {
    let request = Request::new(Operation::ResourceAdd, /* bytes */ 64);
    let mut error = response(&request, /* status */ 45, [0; 3]);
    let length = u32::try_from(error.len()).map_err(|_| Error::NativeBoundary)?;
    assert_eq!(
        request.admit(length, &error),
        Err(Error::ArithmeticOverflow)
    );
    error[24] = 1;
    assert_eq!(request.admit(length, &error), Err(Error::NativeBoundary));
    for (operation, wrong_status) in [
        (Operation::ResourceFits, 45),
        (Operation::HostAdmission, 45),
        (Operation::Issue, 37),
        (Operation::RenewOrRevoke, 38),
    ] {
        let request = Request::new(operation, /* bytes */ 64);
        let bytes = response(&request, wrong_status, [0; 3]);
        assert_eq!(request.admit(length, &bytes), Err(Error::NativeBoundary));
    }
    let request = Request::new(Operation::HostAdmission, /* bytes */ 64);
    let invalid_host = response(&request, /* status */ 32, [4, 0, 0]);
    assert_eq!(
        request.admit(length, &invalid_host),
        Err(Error::InvalidIdentity("host"))
    );
    let invalid_allocation = response(&request, /* status */ 32, [1, 0, 0]);
    assert_eq!(
        request.admit(length, &invalid_allocation),
        Err(Error::NativeBoundary)
    );
    Ok(())
}

#[test]
fn text_slots_preserve_full_invalid_length_exact_prefix_and_canonical_padding() -> Result<(), Error>
{
    let mut request = Request::new(Operation::HostAdmission, /* bytes */ 672);
    let oversized = "é".repeat(80);
    request.text(/* offset */ 80, &oversized)?;
    assert_eq!(&request.bytes[80..88], &160_u64.to_le_bytes());
    assert_eq!(&request.bytes[88..216], &oversized.as_bytes()[..128]);
    request.text(/* offset */ 216, "rack.1")?;
    assert_eq!(&request.bytes[216..224], &6_u64.to_le_bytes());
    assert_eq!(&request.bytes[224..230], b"rack.1");
    assert!(request.bytes[230..352].iter().all(|byte| *byte == 0));
    let reply = response(&request, /* status */ 32, [4, 0, 0]);
    let length = u32::try_from(reply.len()).map_err(|_| Error::NativeBoundary)?;
    assert_eq!(
        request.admit(length, &reply),
        Err(Error::InvalidIdentity("host"))
    );
    let mut changed = reply;
    changed[REPLY_HEADER_BYTES + 230] = 1;
    assert_eq!(request.admit(length, &changed), Err(Error::NativeBoundary));
    Ok(())
}
