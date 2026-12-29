"""Emit optional evidence lines without changing gates, observations or hashes."""
from pathlib import Path
from hashlib import sha256
import argparse

ROOT=Path(__file__).resolve().parent
SOURCE="28f71480ada140b789a6fa2720651035f4b4bd0766561e4a65465ccbe609302b"


def produce():
    original=(ROOT/"causal_blend_consumer.rs").read_bytes()
    if sha256(original).hexdigest()!=SOURCE:
        raise ValueError("unexpected source")
    code=original.decode()
    changes=[
        ("        appended.extend([proof,committed,",
        '''        if phase==3 {
            eprintln!("BLEND_VIEW width={} expert={} path={} workflow={} digest={}",m.width,m.artifact[1][0],
                      u8::from(control),which,sha(&outputs.iter().flat_map(|x|x.to_be_bytes()).collect::<Vec<_>>()));
        }
'''),
        ("            appended.extend([proof,receipt(&r)]);",
        '''            eprintln!("BLEND_VIEW width={} expert={} path=2 workflow={} digest={}",m.width,m.artifact[1][0],
                      which,sha(&out.iter().flat_map(|x|x.to_be_bytes()).collect::<Vec<_>>()));
'''),
        ("                assert_ne!(pin,next.to_string());",
        '''                println!("BLEND_PHASE width={} expert={} phase={} parts={} digest={}",
                    [1024,2048,2560][which],method,phase,
                    hashes.iter().map(|h|h.to_string()).collect::<Vec<_>>().join(","),next);
''')]
    for key,add in changes:
        if code.count(key)!=1:
            raise ValueError("unexpected source line")
        code=code.replace(key,add+key)
    return code.encode()


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--create",action="store_true")
    args=cli.parse_args()
    raw=produce()
    dest=ROOT/"causal_blend_trace.rs"
    if args.create:
        with dest.open("xb") as f:
            f.write(raw)
    if raw!=dest.read_bytes():
        raise ValueError("trace source")
    print(dest.name,len(raw),sha256(raw).hexdigest())
