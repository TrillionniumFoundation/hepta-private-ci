use super::Error;
use std::error::Error as StdError;
use std::fmt;
use std::io;

#[test]
fn source_preserves_typed_schannel_statuses() -> Result<(), Box<dyn StdError>> {
    for status in [0x8009_0326_u32, 0x8009_0302_u32, 0x800b_0109_u32] {
        let cause = io::Error::from_raw_os_error(status as i32);
        let display = cause.to_string();
        let debug = format!("{cause:?}");
        let error = ::Error::from(Error::from(cause));
        let source = StdError::source(&error).ok_or("missing Windows error source")?;
        let typed = source
            .downcast_ref::<io::Error>()
            .ok_or("lost io::Error type")?;
        assert_eq!(typed.raw_os_error(), Some(status as i32));
        assert_eq!(error.to_string(), display);
        assert_eq!(format!("{error:?}"), debug);
    }
    Ok(())
}

#[test]
fn source_preserves_custom_io_error_context() -> Result<(), Box<dyn StdError>> {
    let cause = io::Error::new(io::ErrorKind::PermissionDenied, fmt::Error);
    let display = cause.to_string();
    let error = ::Error::from(Error::from(cause));
    let source = StdError::source(&error).ok_or("missing Windows error source")?;
    let typed = source
        .downcast_ref::<io::Error>()
        .ok_or("lost io::Error type")?;
    assert_eq!(typed.kind(), io::ErrorKind::PermissionDenied);
    assert!(typed
        .get_ref()
        .ok_or("lost custom context")?
        .is::<fmt::Error>());
    assert_eq!(error.to_string(), display);
    Ok(())
}
