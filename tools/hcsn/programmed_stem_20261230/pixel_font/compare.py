"""Post hoc matched-prior direct comparison using Euclidean distances on unit shapes."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import run


def main():
    here=run.HERE
    lock=(here/"FROZEN.json").read_bytes()
    assert run.hashes()==json.loads(lock)
    original=json.loads((here/"RESULTS.json").read_bytes())
    assert hashlib.sha256(lock).hexdigest()==original["lock_sha256"]
    old=(here/"Glyphs.java").read_text()
    before="""        double s=0;
        for(int i=0;i<a.length;i++) s+=a[i]*b[i];
        return s;"""
    after="""        double distance=0;
        for(int i=0;i<a.length;i++) {
            double diff=a[i]-b[i];
            distance+=diff*diff;
        }
        return -distance;"""
    assert old.count(before)==1
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        root=Path(tmp)
        (root/"Glyphs.java").write_text(old.replace(before,after))
        (root/"FontTrial.java").write_bytes((here/"FontTrial.java").read_bytes())
        # Only the new Java files come from the temp copy. UP still binds the old Swing/Lab.
        run.HERE=root
        try:
            run.build(root)
        finally:
            run.HERE=here
        raw=subprocess.check_output(run.JAVA+["-cp",str(root),"lab.hepta.eye.FontTrial"],
                                    text=True,cwd=root)
    direct=run.summarize(raw)
    direct["lock_sha256"]=hashlib.sha256(lock).hexdigest()
    normalized=json.loads(json.dumps(direct))
    comparison={
        "primary_trace_sha256":original["trace_sha256"],
        "distance_trace_sha256":normalized["trace_sha256"],
        "all_items_same":original==normalized,
        "n_all":direct["total_trials"],
        "n_affected_arms":4,
        "n_affected_trials":4*direct["total_trials"]//7,
        "differences":[k for k in original if original[k]!=normalized[k]]
    }
    print(json.dumps(comparison,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
