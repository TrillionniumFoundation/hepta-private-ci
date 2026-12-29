//! Experimental single-round readout of one constant-drive segment.
//! The caller supplies the frozen Q102 retention coefficient. The two
//! outputs are rounded independently from the same exact product.
//! Existing checkpoints and signal identities are not changed here.

use std::cmp::Ordering;

const DEN: u128 = 1 << 102;
const RADIX: u128 = 1 << 51;
const UNIT: u128 = 1 << 48;
const LIMIT: i128 = 1 << 75;

// Exact divmod(magnitude * retention, DEN). The total product can exceed
// u128. Each low limb is below 2^51 and the middle subtotal is below 2^103.
fn parts(magnitude: u128, retention: u128) -> (u128, u128) {
    let (a, b) = (magnitude / RADIX, magnitude % RADIX);
    let (c, d) = (retention / RADIX, retention % RADIX);
    let low = b * d;
    let mid = a * d + b * c + low / RADIX;
    let whole = a * c + mid / RADIX;
    let residue = (mid % RADIX) * RADIX + low % RADIX;
    (whole, residue)
}

// Compare the magnitude of the remaining fraction with 1/2. Ties depend on
// the parity of the final integer candidate, including any odd signed drive.
fn nearest(base: i128, direction: i128, order: Ordering) -> i128 {
    if order == Ordering::Greater || (order == Ordering::Equal && base % 2 != 0) {
        base + direction
    } else {
        base
    }
}

/// Anchor is a signed Q24 integer with 48 extra bits. Drive and the final
/// public readout are signed Q24 integers. The first output retains all 48
/// extra bits and follows the existing nearest-even state update.
pub fn readout(anchor: i128, drive: i64, retention: u128) -> Option<(i128, i64)> {
    let target = i128::from(drive) << 48;
    let range = -LIMIT..=LIMIT;
    if !range.contains(&anchor) || !range.contains(&target) || retention > DEN {
        return None;
    }
    let delta = anchor - target;
    let direction = delta.signum();
    let (q, r) = parts(delta.unsigned_abs(), retention);
    let internal = target + direction * i128::try_from(q).ok()?;
    let hidden = nearest(internal, direction, r.cmp(&(DEN / 2)));
    let external = i128::from(drive) + direction * i128::try_from(q / UNIT).ok()?;
    // (q % UNIT) * DEN + r can be 150 bits. Compare as two limbs.
    let order = (q % UNIT, r).cmp(&(UNIT / 2, 0));
    let projected = nearest(external, direction, order);
    Some((hidden, i64::try_from(projected).ok()?))
}

fn main() {
    use std::io::{self, BufRead, Write};

    let mut out = io::BufWriter::new(io::stdout().lock());
    for row in io::stdin().lock().lines() {
        let row = row.expect("input row");
        let mut fields = row.split_ascii_whitespace();
        let anchor = fields.next().expect("anchor").parse().expect("signed anchor");
        let drive = fields.next().expect("drive").parse().expect("signed drive");
        let keep = fields.next().expect("retention").parse().expect("unsigned retention");
        assert!(fields.next().is_none());
        let (hidden, value) = readout(anchor, drive, keep).expect("valid bounded segment");
        writeln!(out, "{hidden} {value}").expect("write answer");
    }
    out.flush().expect("flush answers");
}
