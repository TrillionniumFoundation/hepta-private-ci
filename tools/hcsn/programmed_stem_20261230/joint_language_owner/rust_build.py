"""Assemble local adapters from fixed, unmodified Hepta sources. Write only inside stage."""
import importlib.util,os
from pathlib import Path
from hashlib import sha256

D=Path(__file__).resolve().parent
T=D.parent/'joint_handover'
G=D.parent/'joint_genesis'
SHA=lambda b:sha256(b).hexdigest()


def render(stage):
    checksum=(T/'SHA256SUMS').read_bytes()
    assert SHA(checksum)=='ad1387f2eb1dcfa032a702d3d8901fef955fe4b4f4530f11e239eca9879780ea'
    src={}
    for line in checksum.decode().splitlines():
        key,f=line.split()
        if f in ('journal.rs','neuron.rs'):
            raw=(T/f).read_bytes()
            assert SHA(raw)==key
            src[f]=raw.decode()
    # Reuse the real owner, model receipt, calibration, candidate and retry machinery.
    # Replace only the experimental adapter and the synthetic control's declarations.
    s=src['journal.rs'].split('fn replay(')[0]
    s=s[:s.index('fn drive(')]+s[s.index('impl NeuronInferenceControlPort'):]
    s=s[:s.index('    let candidates =')]+'''
    let candidates = (0..256).map(|j| CellCandidateV1{
        candidate_id:id(&format!("byte-{j}")),activation_index:j,
        kind:if j==255{CellCandidateKindV1::Abstain}else{CellCandidateKindV1::SlowPath},
    }).collect();
''' + s[s.index('    let base ='):]
    s=s[:s.index('    let normalization =')]+'''    let normalization=tag("kn8-q44-with-rank-q24.v1");
''' + s[s.index('    let cell ='):]
    for old,new in [
        ('CellHeadV1','Readout'), ('MAX: usize = 64','MAX: usize = 128'), ('width: 5','width: 256'), ('!= 5','!= 256'),
        ('scaled: bool','_scaled: bool'),('    pub _scaled: bool,',''),
        ('drive(head::forward(self.head, &r.feature_vector_q24), self.scaled)','self.head.drive(&r.feature_vector_q24)'),
        ('8 * (self.head.weights_q24().len() + 3)','14 * self.head.len() + 4'),
        ('vec![0; 5]','vec![0; 256]'),('transient as u64','transient as u64 + 8192'),
        ('max_resident_bytes: 1 << 20','max_resident_bytes: 8 << 20'),
        ('include_bytes!("policy.rs")','include_bytes!("head.rs")'),
        ('q24.jrc1.v1','kn8.prev8.v1'),('advisory.symbol.v1','advisory.byte.v1'),
        ('no-text','byte-window'),('handover-v1','kn8.local.generation.v1'),
        ('tag("lineage")','c.page'),('tag("direct.symbol.agreement")','tag("q44.byte.agreement")')]:
        assert old in s,old
        s=s.replace(old,new)
    s=s.replace("&'a Readout,", "&'a Readout<'a>,").replace('use std::io::Write;','')
    src['journal.rs']=s+(D/'run.rs').read_text()
    n=src['neuron.rs']
    n=n[:n.index('    assert_eq!(\n        out.tick.active_indices')]+'''    assert_eq!(out.tick.active_indices.len(),3);
    assert_eq!(out.signal.signals_q24.len(),256);
''' + n[n.index('    // Safety of local'):]
    n=n[:n.index('    if cold {\n        let anchor = rt')]+'''
    let anchor=rt.current_anchor().unwrap();
    if !cold {
        for (i,&v) in rows.iter().enumerate(){
            let o=tick(&mut rt,&mut model,c,v,i as u64+1,g);
            let winner=o.signal.signals_q24.iter().enumerate().max_by_key(|v|v.1).unwrap().0 as u8;
            chosen.push(winner);
        }
    } else {
        assert_eq!(anchor.unwrap().sequence,rows.len() as u64);
    }
    let a=rt.current_anchor().unwrap().unwrap();
    assert_eq!(a.sequence,rows.len() as u64);
    let e=rt.current_eligibility_sample().unwrap().unwrap();
    assert_eq!(a.checkpoint_digest,e.checkpoint_digest());
    let data:Vec<u8>=e.eligibility_q24().iter().flat_map(|v|v.to_le_bytes()).collect();
    assert_eq!(model.calls,if cold{0}else{rows.len()});
    json!({"anchor":a.checkpoint_digest.to_string(),"binding":binding.to_string(),
           "eligibility":hash(&data).to_string(),"actions":hash(&chosen).to_string()})
}
'''
    n=n.replace('    let anchor=rt.current_anchor().unwrap();','    let mut chosen=vec![]; let anchor=rt.current_anchor().unwrap();')
    src['neuron.rs']=n.replace('width: 5','width: 256').replace('top_k: 1','top_k: 3').replace(
        'CellHeadV1','Readout').replace('scaled: true,','')
    src['neuron.rs']+=(D/'extend.rs').read_text()
    src['main.rs']=(D/'main.rs').read_text()
    src['head.rs']=(D/'head.rs').read_text()
    for name,text in src.items():
        (stage/name).write_text(text)
    return sorted(src),SHA(''.join(src[n] for n in sorted(src)).encode())


def build(work,stage):
    assert stage.parent==D and stage.resolve()==stage
    os.environ.update(CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='1',TMPDIR=str(stage))
    p=G/'replay.py'
    assert SHA(p.read_bytes())=='0194eecb144d254047fa37c0c93709b100cd80ef447880b4e97001833636ce7e'
    spec=importlib.util.spec_from_file_location('genesis',p)
    g=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    names,digest=render(stage)
    g.NAMES=names
    g.D=stage
    here=stage/'site'
    if not here.exists():
        here.mkdir()
        g.prepare(here,work)
    return g.compile_local(here),dict(commit=g.SOURCE,count=97,adapter=digest)
