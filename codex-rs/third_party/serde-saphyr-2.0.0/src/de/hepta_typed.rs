//! Typed manifest contracts under the existing scalar compatibility feature.
//! Validation uses the current event stream so anchors and traversal budgets
//! keep their original accounting.

use super::error::Error;
use super::events::Ev;
use super::events::Events;
use super::tags::SfTag;
use granit_parser::ScalarStyle;

pub(super) fn require_unsigned_style<'de>(
    events: &mut dyn Events<'de>,
    ty: &'static str,
) -> Result<(), Error> {
    if let Some(Ev::Scalar {
        style,
        raw_tag,
        location,
        ..
    }) = events.peek()?
        && !(matches!(style, ScalarStyle::Plain)
            || (matches!(style, ScalarStyle::Literal)
                && raw_tag.as_deref() == Some("tag:yaml.org,2002:int")))
    {
        return Err(Error::InvalidScalar {
            ty,
            location: *location,
        });
    }
    Ok(())
}

pub(super) fn untyped_scalar_tag<'de>(
    events: &mut dyn Events<'de>,
    tag: SfTag,
) -> Result<SfTag, Error> {
    // Tagged<Kind> retains the original tag. A local application tag such as
    // !int does not force its value through a resolved YAML core type.
    // Keep the event itself unchanged for anchors and alias replay.
    match events.peek()? {
        Some(Ev::Scalar {
            raw_tag: Some(raw_tag),
            ..
        }) if raw_tag.starts_with('!') && tag != SfTag::NonSpecific => Ok(SfTag::None),
        _ => Ok(tag),
    }
}

pub(super) fn consume_unit_payload<'de>(events: &mut dyn Events<'de>) -> Result<(), Error> {
    let is_null = match events.peek()? {
        Some(Ev::Scalar {
            value,
            style: ScalarStyle::Plain,
            ..
        }) => value.is_empty() || matches!(value.as_ref(), "null" | "Null" | "NULL" | "~"),
        None => true,
        _ => false,
    };
    if is_null {
        let _ = events.next()?;
        Ok(())
    } else {
        Err(Error::UnexpectedValueForUnitEnumVariant {
            location: events.last_location(),
        })
    }
}
