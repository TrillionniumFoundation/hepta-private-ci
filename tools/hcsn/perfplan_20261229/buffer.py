"""Print a unified diff. Never writes to a repository or opens a live database."""
from difflib import unified_diff
from pathlib import Path
from hashlib import sha256
import sys
GUARD='0c499299d0327ba11fdf74697dc340bdb30772d32666fb9328f819644b8aff55'
NAME='codex-rs/hepta-agentd/src/objective_empty_schema_tests.rs'

def revise(data):
    if sha256(data).hexdigest()!=GUARD:raise ValueError('test helper drift')
    source=data.decode('utf-8')
    def replace(old,new,count=1):
        nonlocal source
        if source.count(old)!=count:raise ValueError('source anchor')
        source=source.replace(old,new)
    replace('''struct Templates {
    memory: Vec<u8>,
    evidence: Vec<u8>,
    frontier: Digest32,
}''','''enum Sections {
    Built([Vec<u8>; 2]),
    #[cfg(target_os = "linux")]
    Received(Vec<u8>, [std::ops::Range<usize>; 2]),
}

struct Templates {
    sections: Sections,
    frontier: Digest32,
}

impl Templates {
    fn image(&self, which: usize) -> &[u8] {
        match &self.sections {
            Sections::Built(images) => &images[which],
            #[cfg(target_os = "linux")]
            Sections::Received(bytes, offsets) => &bytes[offsets[which].clone()],
        }
    }
}''')
    replace('        memory,\n        evidence,\n        frontier,','        sections: Sections::Built([memory, evidence]),\n        frontier,')
    replace('&templates.evidence','templates.image(1)')
    replace('&templates.memory','templates.image(0)')
    replace('pair.memory.len() + pair.evidence.len()','pair.image(0).len() + pair.image(1).len()')
    replace('[&pair.memory, &pair.evidence]','[pair.image(0), pair.image(1)]')
    replace('fn image(rest: &mut &[u8]) -> Option<Vec<u8>> {',
            'fn image(rest: &mut &[u8], total: usize) -> Option<std::ops::Range<usize>> {')
    replace('        b.starts_with(b"SQLite format 3\\0").then(|| b.to_vec())',
            '        let end = total.checked_sub(rest.len())?;\n'
            '        let start = end.checked_sub(len)?;\n'
            '        b.starts_with(b"SQLite format 3\\0").then_some(start..end)')
    replace('fn decode(mut raw: &[u8], nonce: Digest32, digest: Digest32) -> Option<Templates> {',
            'fn decode(packet: Vec<u8>, nonce: Digest32, digest: Digest32) -> Option<Templates> {\n'
            '        let mut raw = packet.as_slice();')
    replace('image(&mut raw)?','image(&mut raw, packet.len())?',2)
    replace('then_some(Templates { memory, evidence, frontier })','''then_some(Templates {
            sections: Sections::Received(packet, [memory, evidence]),
            frontier,
        })''')
    replace('decode(&raw, nonce, digest)','decode(raw, nonce, digest)')
    replace('decode(&raw, ','decode(raw.clone(), ',5)
    replace('got.memory, pair.memory','got.image(0), pair.image(0)')
    replace('got.evidence, pair.evidence','got.image(1), pair.image(1)')
    return source
def diff(raw):
    return ''.join(unified_diff(raw.decode().splitlines(True),revise(raw).splitlines(True),
                                fromfile='a/'+NAME,tofile='b/'+NAME))
if __name__=='__main__':
    print(diff((Path(sys.argv[1])/NAME).read_bytes()),end='')
