"""Emit a standalone integration test with the pinned, already exercised physical code."""
from pathlib import Path
import hashlib
HERE=Path(__file__).resolve().parent

def source(sub,name,pin):
    raw=(HERE.parent/("causal_"+sub+"_20261229")/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin: raise ValueError(name)
    return raw.decode()

def clip(s,a,b):
    return s[s.index(a):s.index(b,s.index(a)+1)]

def code():
    e=source("execute","causal_execute.rs","211739d9f5d40c63ce6aac4761f69c32c19982fc8d6f1abf9b3d63c4b4e60c80")
    h=source("handoff","causal_handoff.rs","2dcda9870a3ffd7de35039ba8aea2512e5f8cf5de214692a84259d8a28957737")
    pieces=[clip(e,"struct Dense {","impl Dense {"),
            clip(e,"fn project(","impl CellInferenceReadbackPortV1"),
            clip(h,"fn compact()","    fn parse(")+"}\n",
            clip(h,"struct Session<","fn session<"),
            clip(h,"struct Edit(","// Separate owner-supplied")]
    template=(HERE/"consumer.in").read_text()
    if template.count("// INSERT_PHYSICAL")!=1:raise ValueError("slot")
    return template.replace("// INSERT_PHYSICAL","\n".join(pieces)).encode()

if __name__=="__main__":
    raw=code()
    dest=HERE/"causal_consumer.rs"
    if dest.exists():
        if dest.read_bytes()!=raw: raise ValueError("existing test differs")
    else:
        with dest.open("xb") as f:f.write(raw)
    print(hashlib.sha256(raw).hexdigest(),len(raw))
