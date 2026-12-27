//! Shape-only scalar codecs. None of these values confer owner authority.

use codex_hepta_types::Digest32;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Deserializer;
use serde::Serialize;
use serde::Serializer;

macro_rules! text_codec {
    ($module:ident, $kind:ty, $parse:expr) => {
        pub(super) mod $module {
            use super::*;
            pub fn serialize<S: Serializer>(
                value: &$kind,
                serializer: S,
            ) -> Result<S::Ok, S::Error> {
                value.to_string().serialize(serializer)
            }
            pub fn deserialize<'de, D: Deserializer<'de>>(
                deserializer: D,
            ) -> Result<$kind, D::Error> {
                let value = String::deserialize(deserializer)?;
                ($parse)(value).map_err(serde::de::Error::custom)
            }
        }
    };
}
text_codec!(digest, Digest32, |value: String| value.parse::<Digest32>());
text_codec!(id, StableId, StableId::new);

pub(super) mod ids {
    use super::*;
    pub fn serialize<S: Serializer>(values: &[StableId], serializer: S) -> Result<S::Ok, S::Error> {
        values
            .iter()
            .map(ToString::to_string)
            .collect::<Vec<_>>()
            .serialize(serializer)
    }
    pub fn deserialize<'de, D: Deserializer<'de>>(
        deserializer: D,
    ) -> Result<Vec<StableId>, D::Error> {
        let values = Vec::<String>::deserialize(deserializer)?;
        if !(1..=128).contains(&values.len()) {
            return Err(serde::de::Error::custom("native capture candidate bound"));
        }
        values
            .into_iter()
            .map(StableId::new)
            .collect::<Result<_, _>>()
            .map_err(serde::de::Error::custom)
    }
}

pub(super) mod signature {
    use super::*;
    pub fn serialize<S: Serializer>(value: &[u8; 64], serializer: S) -> Result<S::Ok, S::Error> {
        value.as_slice().serialize(serializer)
    }
    pub fn deserialize<'de, D: Deserializer<'de>>(deserializer: D) -> Result<[u8; 64], D::Error> {
        Vec::<u8>::deserialize(deserializer)?
            .try_into()
            .map_err(|_| serde::de::Error::custom("signature must have 64 bytes"))
    }
}

macro_rules! number_codec {
    ($module:ident, $kind:ty, $get:ident, $new:ident) => {
        pub(super) mod $module {
            use super::*;
            pub fn serialize<S: Serializer>(
                value: &$kind,
                serializer: S,
            ) -> Result<S::Ok, S::Error> {
                value.$get().serialize(serializer)
            }
            pub fn deserialize<'de, D: Deserializer<'de>>(
                deserializer: D,
            ) -> Result<$kind, D::Error> {
                <$kind>::$new(u64::deserialize(deserializer)?).map_err(serde::de::Error::custom)
            }
        }
    };
}
number_codec!(probability, ProbabilityQ32, raw, from_raw);
number_codec!(sequence, LogicalSequence, get, new);
