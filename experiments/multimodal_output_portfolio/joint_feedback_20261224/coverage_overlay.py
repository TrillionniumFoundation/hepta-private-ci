"""Add a different, explicit round-two proposal rule only to the new test target."""
import json
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from owner_overlay import make,once


def create(src,dest):
    out={}
    with TemporaryDirectory()as temp:
        folder=Path(temp)
        specs=make(src,folder)
        for k,v in specs.items():
            path=folder/k
            assert sha256(path.read_bytes()).hexdigest()==v
            content=path.read_text()
            name=k.replace("portfolio/","coverage/").replace("portfolio80.rs","portfolio83.rs")
            if k=="portfolio80.rs":
                content=content.replace('path = "portfolio/','path = "coverage/')
            elif k.endswith("learning_fit.rs"):
                content=once(content,"four-head-ce-atan-strict-win-v1","four-head-ce-atan-round2-cover-v1")
                content+='''
fn offer(parent: &'static str, fitted: &'static str) -> TestResult<&'static str> {
    if !matches!(parent, "read" | "abstain") || !matches!(fitted, "read" | "abstain") {
        return Err("unknown policy action".into());
    }
    let alternate = if parent == "read" { "abstain" } else { "read" };
    Ok(if fitted == parent { alternate } else { fitted })
}
'''
            elif k.endswith("learning_continuation.rs"):
                content=once(content,"    let proposal = ports.read_candidate()?;",'''    let nominal = ports.read_candidate()?;
    let proposal = offer(parent_action, nominal)?;
    assert_ne!(proposal, parent_action);
    crate::panel::save("offer.json", &serde_json::to_vec(&(parent_action, nominal, proposal))?)?;''')
                content=once(content,"        ports.read_candidate()?\n",
                             "        offer(parent_action, ports.read_candidate()?)?\n")
            elif k.endswith("learning_restart.rs"):
                anchor="        let second_pin = TabularPayloadPinV1"
                before,after=content.split(anchor)
                after=once(after,'''        if strictly_better(ScoreUse::Recover, abstain.value, read.value)? {
            "read"
        } else {
            "abstain"
        }
''','''        let nominal = if strictly_better(ScoreUse::Recover, abstain.value, read.value)? {
            "read"
        } else {
            "abstain"
        };
        offer(decision, nominal)?
''')
                content=before+anchor+after
            file=dest/name
            file.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
            with file.open("xb")as f:
                f.write(content.encode())
            out[name]=sha256(file.read_bytes()).hexdigest()
    return out


if __name__=="__main__":
    print(json.dumps(create(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
