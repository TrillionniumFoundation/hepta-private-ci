"""Reuse the exercised consumer and public history verdict. No upstream source patches."""
from pathlib import Path
import argparse
from hashlib import sha256
import json

HERE=Path(__file__).resolve().parent
def pin(folder,name,hash):
    raw=(HERE.with_name("causal_"+folder+"_20261229")/name).read_bytes()
    if sha256(raw).hexdigest()!=hash:raise ValueError(name)
    return raw.decode()


def clip(s,start,end):
    i=s.index(start)
    return s[i:s.index(end,i+len(start))]


def code():
    src=pin("consumer","causal_consumer.rs","79793411175ddffa5562f16be4b634ff92a2d7d909a71091d1ee4873d12dd510")
    gate=pin("history","causal_history.rs","ef7637f62d1c7d4b1bcf64338e699ba3ffedc0fae69fc693907a29c626450076")
    prior=[src[:src.index("const BASE")],clip(src,"fn checked<","struct Dense {"),
        clip(gate,"struct Rows<","    fn prob(")+"}\n",
        clip(gate,"#[derive(Default)]","fn evaluate("),
        clip(src,"struct Event(","fn compact()").replace("    reads: u32,",""),
        clip(src,"#[derive(Clone, Copy, Debug, Eq, PartialEq)]\nstruct ModelId","fn inspect<"),
        clip(src,"#[derive(Clone, Debug, Eq, PartialEq)]\nstruct Memory","fn definition(")
           .replace("vec![m.initial; m.layers*m.d]","vec![[0,0];9]").replace("fn cold(m:&Dense)","fn cold(_m:&Dense)")
           .replace("lose_reply:false, reads:0","lose_reply:false"),
        clip(src,"fn definition(","fn sample(").replace("1,2));","1,16));").replace("deadline_micros:100,","deadline_micros:500,")
           .replace('d("compact:cpu")','d("recorded:cpu")'),
        clip(src,"fn object(","fn parameters("),
        '''fn parameters(m:&Track,k:usize,parent:Option<&Parameters>)->Parameters{
    let base=object("codebook",m.pins[0],4*(4*m.width+1));
    let input=object("adapter",m.pins[1],4*32*m.width);
    let head=object("readout",sha(&m.artifact[k]),m.artifact[k].len());
''',
        clip(src,"    let component=|name","// A local, reset-only activation fixture")
           .replace('d("HCSN:6:192:Q24:8")','d("prefix9.previous8")')
           .replace('d("32->192x6->28")','d("recorded28.dual-head")')
           .replace('d("HCSN:dual-clock:previous8")','d("prefix9.previous8")')
           .replace('id("hcsn.pred.row8")','id("hcsn.pred.guarded.readout")')]
    common="\n".join(prior).replace("Dense","Track")
    template=(HERE/"consumer.in").read_text()
    return (common+template.replace("HASH_OF_PACKET",json.loads((HERE/"PACKET.json").read_bytes())["packet"])).encode()


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--create",action="store_true")
    args=cli.parse_args()
    raw=code()
    dest=HERE/"causal_blend_consumer.rs"
    if args.create:
        with dest.open("xb") as f:f.write(raw)
    if raw!=dest.read_bytes():raise ValueError("fixture changed")
    print(dest.name,len(raw),sha256(raw).hexdigest())
