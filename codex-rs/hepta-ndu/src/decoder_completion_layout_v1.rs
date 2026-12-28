// Canonical returned-byte layouts for the MP1 completion seam.
use super::DecoderBinding;
use super::JoinError;
use super::Modality;

const MAX_TEXT_BYTES: usize = 1_048_576;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum RawLayout {
    Utf8,
    PcmS16Le {
        frames: u64,
        channels: u32,
        sample_rate_hz: u32,
    },
    PcmS16LeUpTo {
        maximum_frames: u64,
        channels: u32,
        sample_rate_hz: u32,
    },
    Rgb8 {
        width: u32,
        height: u32,
    },
    VideoRgb8 {
        width: u32,
        height: u32,
        frames: u32,
        fps_num: u32,
        fps_den: u32,
    },
    VideoRgb8UpTo {
        width: u32,
        height: u32,
        maximum_frames: u32,
        fps_num: u32,
        fps_den: u32,
    },
}

fn checked_product(values: &[u64]) -> Option<u64> {
    values.iter().try_fold(1_u64, |product, value| {
        if *value == 0 {
            None
        } else {
            product.checked_mul(*value)
        }
    })
}

pub(super) fn validate_layout(binding: &DecoderBinding, bytes: &[u8]) -> Result<(), JoinError> {
    let length = u64::try_from(bytes.len()).map_err(|_| JoinError::OutputLimit)?;
    let expected = match (&binding.modality, &binding.layout) {
        (Modality::Text, RawLayout::Utf8) => {
            if bytes.is_empty()
                || bytes.len() > MAX_TEXT_BYTES
                || std::str::from_utf8(bytes).is_err()
            {
                return Err(JoinError::InvalidLayout);
            }
            return Ok(());
        }
        (
            Modality::Audio,
            RawLayout::PcmS16Le {
                frames,
                channels,
                sample_rate_hz,
            },
        ) if *sample_rate_hz > 0 => checked_product(&[*frames, u64::from(*channels), 2]),
        (
            Modality::Audio,
            RawLayout::PcmS16LeUpTo {
                maximum_frames,
                channels,
                sample_rate_hz,
            },
        ) if *sample_rate_hz > 0 && *maximum_frames > 0 => {
            let stride =
                checked_product(&[u64::from(*channels), 2]).ok_or(JoinError::InvalidLayout)?;
            if length == 0 || length % stride != 0 || length / stride > *maximum_frames {
                return Err(JoinError::InvalidLayout);
            }
            return Ok(());
        }
        (Modality::Image, RawLayout::Rgb8 { width, height }) => {
            checked_product(&[u64::from(*width), u64::from(*height), 3])
        }
        (
            Modality::Video,
            RawLayout::VideoRgb8 {
                width,
                height,
                frames,
                fps_num,
                fps_den,
            },
        ) if *fps_num > 0 && *fps_den > 0 => {
            checked_product(&[u64::from(*width), u64::from(*height), u64::from(*frames), 3])
        }
        (
            Modality::Video,
            RawLayout::VideoRgb8UpTo {
                width,
                height,
                maximum_frames,
                fps_num,
                fps_den,
            },
        ) if *maximum_frames > 0 && *fps_num > 0 && *fps_den > 0 => {
            let stride = checked_product(&[u64::from(*width), u64::from(*height), 3])
                .ok_or(JoinError::InvalidLayout)?;
            if length == 0 || length % stride != 0 || length / stride > u64::from(*maximum_frames) {
                return Err(JoinError::InvalidLayout);
            }
            return Ok(());
        }
        _ => return Err(JoinError::InvalidLayout),
    };
    if expected != Some(length) {
        return Err(JoinError::InvalidLayout);
    }
    Ok(())
}
