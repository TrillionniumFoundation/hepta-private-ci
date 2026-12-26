"""Generate a separate nextest target from the unmodified integration harness."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from withheld_bind import HERE,interval,once
from withheld_more import extended


def generate(dest):
    v = extended(dest)
    v["priced.rs"] = v.pop("withheld.rs")
    p = "support/withheld_fit.rs"
    v[p] = interval(v[p],"fn bit(action:","async fn observed_trial(",(HERE/"priced_trial.rs").read_text()+"\n")
    v[p] = once(v[p],"AgentdTerminalPairV1::model_evaluation_profile()",
                "AgentdTerminalPairV1::priced_model_profile()")
    p = "support/withheld_observer.rs"
    v[p] = once(v[p],'digest("withheld-paired-binary-v1")',
                "codex_hepta_agentd::AgentdTerminalPairV1::priced_unit()")
    p = "support/withheld_continuation.rs"
    v[p] = once(v[p],"i64::from(item.intent.outcome.value == Some(FixedQ32::ONE))",
                'item.intent.outcome.value.ok_or("missing credit")?.raw()')
    v[p] = once(v[p],"correct[i]*FixedQ32::ONE.raw()","correct[i]")
    return v


if __name__=="__main__":
    dest = Path(sys.argv[1])
    files = generate(dest)
    if any((dest/k).exists() for k in files):
        raise FileExistsError("require new copy")
    for k,s in files.items():
        with (dest/k).open("xb") as out:
            out.write(s.encode())
    print(json.dumps({k:sha256(s.encode()).hexdigest() for k,s in files.items()},sort_keys=True))
