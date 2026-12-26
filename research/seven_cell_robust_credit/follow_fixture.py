"""Derive a separate integration test. All previously pinned B/C source and acceptance checks stay byte-identical."""
from hashlib import sha256
from pathlib import Path
import sys

SOURCE = "855137cba572d276db36afbaaace659a979b4a34ae68ede2a9435c33ed876598"
INSERT = """            (0, 2) => (17, 18, 0, 893),
            (1, 2) => (7, 7, 2, 700),
"""
TEST = """
#[test]
fn post_recovery_names_and_bounds() -> TestResult<()> {
    let valid = fixture();
    for (part, count) in [(0, 893_u16), (1, 700_u16)] {
        let mut bytes = valid[part * BYTES..(part + 1) * BYTES].to_vec();
        let c = Case::decode(&bytes)?;
        bytes[1] = 2;
        let d = Case::decode(&bytes)?;
        assert_ne!(c.identity(), d.identity());
        bytes[1] = 0;
        let b = Case::decode(&bytes)?;
        assert_ne!(b.identity(), d.identity());
        bytes[1] = 2;
        bytes[4..6].copy_from_slice(&(count - 1).to_le_bytes());
        Case::decode(&bytes)?;
        bytes[4..6].copy_from_slice(&count.to_le_bytes());
        assert!(Case::decode(&bytes).is_err());
        bytes[4..6].copy_from_slice(&0_u16.to_le_bytes());
        bytes[1] = 3;
        assert!(Case::decode(&bytes).is_err());
        bytes[1] = 2;
        bytes[14..18].copy_from_slice(&(1_u32 << [18, 7][part]).to_le_bytes());
        assert!(Case::decode(&bytes).is_err());
    }
    Ok(())
}
"""


def derive(data):
    if sha256(data).hexdigest()!=SOURCE:
        raise ValueError("B/C host digest")
    anchor = b"            (1, 1) => (7, 7, 2, 2199),\n"
    if data.count(anchor)!=1:
        raise ValueError("stage table")
    body = data.replace(anchor,anchor+INSERT.encode())+TEST.encode()
    if body.removesuffix(TEST.encode()).replace(INSERT.encode(),b"")!=data:
        raise ValueError("unrelated edit")
    return body


if __name__=="__main__":
    source, out = map(Path,sys.argv[1:])
    data = derive(source.read_bytes())
    with out.open("xb") as f:
        f.write(data)
    print(sha256(data).hexdigest())
