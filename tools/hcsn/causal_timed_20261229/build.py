"""Produce an isolated variant of the registered process test, with both samples."""
from pathlib import Path
import hashlib
import difflib

HERE=Path(__file__).resolve().parent
source=HERE.parent/'causal_reopen_20261229'/'causal_reopen.rs'
before=source.read_bytes()
if hashlib.sha256(before).hexdigest()!='8927633fd08daf796516fcac2949b8e74b45a05ec9c078e1f251a07b7f050932':
    raise ValueError('test base')
code=before.decode()


def sub(a,b):
    global code
    if code.count(a)!=1:raise ValueError(a)
    code=code.replace(a,b)


code=code.replace('registered_process_reopen','registered_timed_response')
sub('HCSN_REGISTERED_REOPEN_CHILD_V1','HCSN_TIMED_CHILD_V1')
sub('    latency: u64,','''    latency: u64,
    sampled: [u64; 2],
    checksum: String,''')
sub('    fn persist(name: &str, r: &NeuronFeatureReceiptV1) {','''    // Detect mismatch and accidental corruption, not malicious re-signing.
    fn bind(d: Digest32, pair: [u64;2]) -> String {
        let mut b = b"hepta.test.timed.response.v1".to_vec();
        b.extend_from_slice(d.as_array());
        for value in pair { b.extend_from_slice(&value.to_le_bytes()); }
        Digest32::of_bytes(&b).to_string()
    }

    fn recover_age(bytes: &[u8], c: &NeuronRuntimeConfigV1, request: &NeuronFeatureRequestV1,
                   deadline: u64, max: u64) -> Option<(Digest32,u64)> {
        let r = Self::decode(bytes,c,request).ok()?;
        let saved: Self = serde_json::from_slice(bytes).ok()?;
        let [start,stop] = saved.sampled;
        let age = stop.checked_sub(start)?;
        if age > max || stop >= deadline { return None; }
        Some((r.request_digest,age))
    }

    fn persist(name: &str, r: &NeuronFeatureReceiptV1, pair: [u64; 2]) {''')
sub('            latency: r.latency_micros,','''            latency: r.latency_micros,
            sampled: pair,
            checksum: Self::bind(r.receipt_digest,pair),''')
sub('        Ok(r)\n    }\n}\n\nstruct ChildPort','''        if w.checksum != Self::bind(r.receipt_digest,w.sampled) {
            return Err(NeuronModelError::Rejected);
        }
        Ok(r)
    }
}

struct ChildPort''')
sub('    cut: i32,','''    cut: i32,
    samples: &'a std::cell::Cell<[u64;2]>,''')
sub('{ "second" }, &r);','{ "second" }, &r, self.samples.get());')
sub('No host queue measurement persisted yet.','The journal does not yet hold the host sample.')
sub('        let mut port = ChildPort {','''        let samples = std::cell::Cell::new([0_u64;2]);
        let mut port = ChildPort {
            samples: &samples,''')
sub('            clock += 1;','''            clock += 1;
            let mut pair = samples.get();
            pair[(clock-now-1) as usize] = clock;
            samples.set(pair);''')
sub('    let pending = checked(owner.pending_inference(&req.scope));','''    // Repair only from the raw verified second response and original samples.
    if cut==RESPONDED {
        let pending = checked(owner.pending_inference(&req.scope));
        let saved = pending.as_ref().expect("no admission");
        assert_eq!(saved.host_queue_age_micros,None);
        let feature = crate::cell_inference::feature_request(&saved.model_request);
        let good = checked(fs::read(files.0.join("second")));
        let stale = checked(fs::read(files.0.join("first")));
        let mut bad:Saved = checked(serde_json::from_slice(&good));
        bad.sampled[0] += 1;
        let corrupt = checked(serde_json::to_vec(&bad));
        let parse = |b:&[u8]| Saved::recover_age(b,&def.runtime,&feature,req.deadline_micros,
                                                def.max_queue_age_micros);
        for b in [&stale[..],&good[..good.len()-1],&corrupt[..]] {
            assert!(parse(b).is_none());
        }
        let (request_digest,age) = parse(&good).expect("missing timed response");
        assert_eq!(files.image(), image);
        assert!(owner.record_host_queue_age(&req.scope,&req.operation_id,
                                            Digest32::ZERO,age).is_err());
        assert_eq!(files.image(), image);
        checked(owner.record_host_queue_age(&req.scope,&req.operation_id,request_digest,age));
        let filled = files.image();
        checked(owner.record_host_queue_age(&req.scope,&req.operation_id,request_digest,age));
        assert_eq!(files.image(),filled);
        assert!(owner.record_host_queue_age(&req.scope,&req.operation_id,request_digest,age+1).is_err());
        assert_eq!(files.image(),filled);
        drop(owner);
        owner = checked(files.open(&spec));
    }
    let image = files.image();
    let pending = checked(owner.pending_inference(&req.scope));''')
sub('(cut == MEASURED).then_some(1)','(cut == MEASURED || cut == RESPONDED).then_some(1)')
sub('        if cut != MEASURED {','        if cut == ADMITTED {')
a=code.index('            // Independent inspection')
b=code.index('            assert_eq!(checked(owner.pending_inference',a)
code=code[:a]+code[b:]
sub('        assert!(check_parent(packet, index, RESPONDED).is_none());',
    '        let repaired=check_parent(packet, index, RESPONDED).expect("timed receipt");')
sub('        assert_eq!(recovered, committed);',
    '        assert_eq!(recovered, committed);\n        assert_eq!(repaired, committed);')

name='codex-rs/hepta-neuron/src/causal_reopen.rs'
patch=''.join(difflib.unified_diff(before.decode().splitlines(True),code.splitlines(True),
                                   fromfile='a/'+name,tofile='b/'+name))
if __name__=='__main__':
    with (HERE/'sample.patch').open('x') as f:f.write(patch)
    print(hashlib.sha256(code.encode()).hexdigest())
