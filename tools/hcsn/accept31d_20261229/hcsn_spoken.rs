//! One fixed spoken-prototype operation. Decode all arithmetic in little-endian i64.
use super::*;
pub(super) const NAME: &str = "spoken.prototype.row00";
pub(super) const CREDIT: &[u8] = b"spoken.leave.slot0.round6over5.v1";
pub(super) const BYTES: usize = 40 * 256 * 8;
pub(super) const SUPPORT: usize = 6 * 256 * 8;
pub(super) const PY: &str = include_str!("hcsn_spoken_editor.py");
const LOCKS: [(&str, &str); 3] = [
    (
        "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
        "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635",
    ),
    (
        "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
        "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612",
    ),
    (
        "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
        "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23",
    ),
];
const LIMIT: i64 = 2 << 20;

pub(super) fn selected(r: &CellUpdateRequestV1) -> bool {
    r.trainable_parameters
        .first()
        .is_some_and(|v| v.as_str() == NAME)
}

fn identity(model: &Digest32, head: &Digest32) -> Digest32 {
    let mut b = b"spoken.v1.projection.q20.centroids6.margin8.dt91.dt135".to_vec();
    b.extend_from_slice(model.as_array());
    b.extend_from_slice(head.as_array());
    Digest32::of_bytes(&b)
}

pub(super) fn matches_definition(def: &Definition, req: &CellUpdateRequestV1) -> bool {
    let model = def.runtime.weights_digest;
    let head = def.runtime.head_digest;
    let seal = def.native.role();
    def.native.family() == CellFamilyV1::Perception
        && seal.role == CellRoleV1::Representation
        && seal.capability_profile.update_mode == CellUpdateModeV1::BatchCandidate
        && def.runtime.model_manifest_digest == def.bundle_digest
        && def.runtime.input_feature_dimension == 256
        && def.runtime.state_width == 11
        && def.runtime.encoder_digest == Digest32::of_bytes(b"perception.dct8x16.x2.leu32.q20")
        && def.runtime.normalization_digest == Digest32::of_bytes(b"two.dct8.unit.q20.shifted")
        && def.state_schema_digest
            == Digest32::of_bytes(b"HCSN.dual.clock.eleven.width.eight.words.q30")
        && identity(&model, &head) == req.base_bundle_digest
        && LOCKS
            .iter()
            .any(|&(m, h)| model.to_string() == m && head.to_string() == h)
}

fn word(data: &[u8], position: usize) -> Result<i64, Error> {
    Ok(i64::from_le_bytes(
        data[position * 8..position * 8 + 8]
            .try_into()
            .map_err(|_| Error::InvalidInput)?,
    ))
}

pub(super) fn expected(req: &CellUpdateRequestV1, source: &[u8]) -> Result<Vec<u8>, Error> {
    if source.len() != BYTES + SUPPORT {
        return Err(Error::InvalidInput);
    }
    let (parent, six) = source.split_at(BYTES);
    let head = Digest32::of_bytes(parent);
    if Digest32::of_bytes(six) != req.dataset_digest
        || !LOCKS.iter().any(|&(m, h)| {
            head.to_string() == h
                && m.parse::<Digest32>()
                    .is_ok_and(|model| identity(&model, &head) == req.base_bundle_digest)
        })
    {
        return Err(Error::IncompatibleBundle);
    }
    let mut wanted = parent.to_vec();
    for j in 0..256 {
        let mut total = 0;
        for i in 0..6 {
            let v = word(six, i * 256 + j)?;
            if !(0..=LIMIT).contains(&v) {
                return Err(Error::InvalidInput);
            }
            total += v;
        }
        if total != word(parent, j)? {
            return Err(Error::InvalidInput);
        }
        let scaled = (total - word(six, j)?) * 6;
        let replacement = scaled / 5 + i64::from(scaled % 5 >= 3);
        wanted[8 * j..8 * j + 8].copy_from_slice(&replacement.to_le_bytes());
    }
    if wanted == parent {
        return Err(Error::InvalidInput);
    }
    Ok(wanted)
}
