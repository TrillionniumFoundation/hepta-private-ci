use super::MAX_YEAR;
use super::MIN_YEAR;
use super::Timestamp;
use time::Date;
use time::Month;
use time::Time;
use time::PrimitiveDateTime;
use time::UtcOffset;

use crate::CanonicalUtcTimestamp;
use crate::TimestampError;
use crate::check_seconds;

pub(super) fn filename_timestamp(mut input: &str) -> Option<Timestamp> {
    input = input.trim_start();
    let (sign, width) = if let Some(rest) = input.strip_prefix('-') {
        input = rest;
        (-1, usize::MAX)
    } else if let Some(rest) = input.strip_prefix('+') {
        input = rest;
        (1, usize::MAX)
    } else {
        (1, 4)
    };
    if width == usize::MAX && input.starts_with(char::is_whitespace) {
        return None;
    }
    let year = i32::try_from(number(&mut input, width)?.checked_mul(sign)?).ok()?;
    input = input.strip_prefix('-')?;
    let month = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.strip_prefix('-')?;
    let day = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.strip_prefix('T')?;
    let hour = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.strip_prefix('-')?;
    let minute = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.strip_prefix('-')?;
    let second = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    if !input.is_empty() || second > 60 {
        return None;
    }
    let base = Timestamp::from_ymd_hms(
        year,
        u32::from(month),
        u32::from(day),
        u32::from(hour),
        u32::from(minute),
        u32::from(second.min(59)),
    )?;
    if second == 60 {
        base.with_nanosecond(/*nanoseconds*/ 1_000_000_000)
    } else {
        Some(base)
    }
}

pub(super) fn strict_timestamp(input: &str) -> Option<Timestamp> {
    let bytes = input.as_bytes();
    let fixed = bytes.get(..19)?;
    for (index, byte) in fixed.iter().enumerate() {
        let valid = match index {
            4 | 7 => *byte == b'-',
            10 => matches!(byte, b'T' | b't' | b' '),
            13 | 16 => *byte == b':',
            _ => byte.is_ascii_digit(),
        };
        if !valid {
            return None;
        }
    }
    let mut suffix = input.get(19..)?;
    if let Some(fraction) = suffix.strip_prefix('.') {
        let count = fraction.bytes().take_while(u8::is_ascii_digit).count();
        if count == 0 {
            return None;
        }
        suffix = &fraction[count..];
    }
    if suffix != "Z" && suffix != "z" {
        let offset = suffix
            .strip_prefix(['+', '-'])
            .or_else(|| suffix.strip_prefix('−'))?;
        if offset.len() != 5 || offset.as_bytes()[2] != b':' {
            return None;
        }
        if !offset
            .as_bytes()
            .iter()
            .enumerate()
            .all(|(index, byte)| index == 2 || byte.is_ascii_digit())
        {
            return None;
        }
    }
    timestamp(input)
}

pub(super) fn timestamp(mut input: &str) -> Option<Timestamp> {
    input = input.trim_start();
    let (sign, width) = if let Some(rest) = input.strip_prefix('-') {
        input = rest;
        (-1, usize::MAX)
    } else if let Some(rest) = input.strip_prefix('+') {
        input = rest;
        (1, usize::MAX)
    } else {
        (1, 4)
    };
    if width == usize::MAX && input.starts_with(char::is_whitespace) {
        return None;
    }
    let year = i32::try_from(number(&mut input, width)?.checked_mul(sign)?).ok()?;
    if !(MIN_YEAR..=MAX_YEAR).contains(&year) {
        return None;
    }
    input = input.trim_start().strip_prefix('-')?;
    let month = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.trim_start().strip_prefix('-')?;
    let day = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.strip_prefix(['T', 't', ' '])?;
    let hour = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.trim_start().strip_prefix(':')?;
    let minute = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    input = input.trim_start().strip_prefix(':')?;
    let second = u8::try_from(number(&mut input, /*width*/ 2)?).ok()?;
    if second > 60 {
        return None;
    }

    let mut nanos = 0_u32;
    if let Some(fraction) = input.strip_prefix('.') {
        let count = fraction.bytes().take_while(u8::is_ascii_digit).count();
        if count == 0 {
            return None;
        }
        // The persisted parser truncates extra decimal places; it does not round.
        let significant = count.min(9);
        nanos = fraction[..significant].parse::<u32>().ok()?
            * 10_u32.pow(u32::try_from(9 - significant).ok()?);
        input = &fraction[count..];
    }
    input = input.trim_start();
    let offset = if input
        .get(..3)
        .is_some_and(|prefix| prefix.eq_ignore_ascii_case("UTC"))
    {
        input = &input[3..];
        0
    } else if let Some(rest) = input.strip_prefix(['Z', 'z']) {
        input = rest;
        0
    } else {
        let sign = match input.chars().next()? {
            '+' => {
                input = &input[1..];
                1
            }
            '-' => {
                input = &input[1..];
                -1
            }
            '−' => {
                input = &input['−'.len_utf8()..];
                -1
            }
            _ => return None,
        };
        // Offset fields always have two digits, even in the relaxed legacy format.
        let hours = offset_number(&mut input)?;
        input = input.trim_start_matches(|c: char| c == ':' || c.is_whitespace());
        let minutes = offset_number(&mut input)?;
        if hours > 23 || minutes > 59 {
            return None;
        }
        sign * (i64::from(hours) * 3600 + i64::from(minutes) * 60)
    };
    if !input.trim_start().is_empty() {
        return None;
    }

    let date = Date::from_calendar_date(year, Month::try_from(month).ok()?, day).ok()?;
    let time = Time::from_hms(hour, minute, second.min(59)).ok()?;
    let seconds = date
        .with_time(time)
        .assume_utc()
        .unix_timestamp()
        .checked_sub(offset)?;
    let utc = time::OffsetDateTime::from_unix_timestamp(seconds).ok()?;
    if !(MIN_YEAR..=MAX_YEAR).contains(&utc.year()) {
        return None;
    }
    if second == 60 {
        nanos += 1_000_000_000;
    }
    Some(Timestamp {
        seconds,
        nanoseconds: nanos,
    })
}

fn number(input: &mut &str, width: usize) -> Option<i64> {
    *input = input.trim_start();
    let count = input
        .bytes()
        .take(width)
        .take_while(u8::is_ascii_digit)
        .count();
    if count == 0 {
        return None;
    }
    let value = input[..count].parse().ok()?;
    *input = &input[count..];
    Some(value)
}

fn offset_number(input: &mut &str) -> Option<u8> {
    let digits = input.as_bytes().get(..2)?;
    if !digits.iter().all(u8::is_ascii_digit) {
        return None;
    }
    let value = (digits[0] - b'0') * 10 + digits[1] - b'0';
    *input = &input[2..];
    Some(value)
}

#[derive(Clone, Copy, Eq, PartialEq)]
pub(crate) enum Grammar {
    Rfc3339,
    LegacySerde,
}

struct Input<'a> {
    rest: &'a str,
    grammar: Grammar,
}

pub(crate) fn parse(
    value: &str,
    grammar: Grammar,
) -> Result<CanonicalUtcTimestamp, TimestampError> {
    let mut input = Input {
        rest: value,
        grammar,
    };
    let year = input.year()?;
    input.separator('-')?;
    let month = input.component()?;
    input.separator('-')?;
    let day = input.component()?;
    if !(input.consume('T') || input.consume('t') || input.consume(' ')) {
        return Err(TimestampError::InvalidSyntax);
    }
    let hour = input.component()?;
    input.separator(':')?;
    let minute = input.component()?;
    input.separator(':')?;
    let second = input.component()?;
    let nanos = input.fraction()?;
    let offset = input.offset()?;
    input.whitespace();
    if !input.rest.is_empty() {
        return Err(TimestampError::InvalidSyntax);
    }
    if !(-262_143..=262_142).contains(&year) || second > 60 {
        return Err(TimestampError::OutOfRange);
    }
    let month = Month::try_from(month).map_err(|_| TimestampError::OutOfRange)?;
    let date =
        Date::from_calendar_date(year, month, day).map_err(|_| TimestampError::OutOfRange)?;
    let leap_second = second == 60;
    let second = if leap_second { 59 } else { second };
    let time =
        Time::from_hms_nano(hour, minute, second, nanos).map_err(|_| TimestampError::OutOfRange)?;
    let value = PrimitiveDateTime::new(date, time)
        .assume_offset(offset)
        .to_offset(UtcOffset::UTC);
    check_seconds(value.unix_timestamp())?;
    Ok(CanonicalUtcTimestamp { value, leap_second })
}

impl Input<'_> {
    fn consume(&mut self, character: char) -> bool {
        if let Some(rest) = self.rest.strip_prefix(character) {
            self.rest = rest;
            return true;
        }
        false
    }

    fn whitespace(&mut self) {
        if self.grammar == Grammar::LegacySerde {
            self.rest = self.rest.trim_start();
        }
    }

    fn separator(&mut self, character: char) -> Result<(), TimestampError> {
        self.whitespace();
        if !self.consume(character) {
            return Err(TimestampError::InvalidSyntax);
        }
        Ok(())
    }

    fn number(&mut self, minimum: usize, maximum: usize) -> Result<i64, TimestampError> {
        let mut number = 0i64;
        let mut count = 0;
        for digit in self.rest.bytes().take(maximum) {
            if !digit.is_ascii_digit() {
                break;
            }
            number = number
                .checked_mul(10)
                .and_then(|value| value.checked_add(i64::from(digit - b'0')))
                .ok_or(TimestampError::OutOfRange)?;
            count += 1;
        }
        if count < minimum {
            return Err(TimestampError::InvalidSyntax);
        }
        // The consumed prefix contains only single-byte ASCII digits.
        self.rest = &self.rest[count..];
        Ok(number)
    }

    fn year(&mut self) -> Result<i32, TimestampError> {
        self.whitespace();
        let year = match self.grammar {
            Grammar::Rfc3339 => self.number(4, 4)?,
            Grammar::LegacySerde => {
                if self.consume('-') {
                    -self.number(1, usize::MAX)?
                } else if self.consume('+') {
                    self.number(1, usize::MAX)?
                } else {
                    self.number(1, 4)?
                }
            }
        };
        i32::try_from(year).map_err(|_| TimestampError::OutOfRange)
    }

    fn component(&mut self) -> Result<u8, TimestampError> {
        self.whitespace();
        let minimum = match self.grammar {
            Grammar::Rfc3339 => 2,
            Grammar::LegacySerde => 1,
        };
        u8::try_from(self.number(minimum, 2)?).map_err(|_| TimestampError::OutOfRange)
    }

    fn fraction(&mut self) -> Result<u32, TimestampError> {
        if !self.consume('.') {
            return Ok(0);
        }
        let count = self.rest.bytes().take_while(u8::is_ascii_digit).count();
        if count == 0 {
            return Err(TimestampError::InvalidSyntax);
        }
        let significant = count.min(9);
        let nanos = self.rest.as_bytes()[..significant]
            .iter()
            .fold(0u32, |value, digit| value * 10 + u32::from(digit - b'0'))
            * 10u32.pow(9 - significant as u32);
        self.rest = &self.rest[count..];
        Ok(nanos)
    }

    fn offset(&mut self) -> Result<UtcOffset, TimestampError> {
        self.whitespace();
        if self.grammar == Grammar::LegacySerde
            && self
                .rest
                .get(..3)
                .is_some_and(|prefix| prefix.eq_ignore_ascii_case("UTC"))
        {
            self.rest = &self.rest[3..];
            return Ok(UtcOffset::UTC);
        }
        if self.consume('Z') || self.consume('z') {
            return Ok(UtcOffset::UTC);
        }
        let sign = if self.consume('+') {
            1
        } else if self.consume('-') || self.consume('−') {
            -1
        } else {
            return Err(TimestampError::InvalidSyntax);
        };
        let hours = self.number(2, 2)?;
        match self.grammar {
            Grammar::Rfc3339 => self.separator(':')?,
            Grammar::LegacySerde => {
                self.rest = self.rest.trim_start_matches(|character: char| {
                    character == ':' || character.is_whitespace()
                });
            }
        }
        let minutes = self.number(2, 2)?;
        if hours > 23 || minutes > 59 {
            return Err(TimestampError::OutOfRange);
        }
        let seconds = sign * (hours * 3_600 + minutes * 60);
        UtcOffset::from_whole_seconds(seconds as i32).map_err(|_| TimestampError::OutOfRange)
    }
}
