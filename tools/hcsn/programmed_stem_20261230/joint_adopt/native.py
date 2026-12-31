"""Generate a small change on top of the frozen native seven-role consumer."""
from hashlib import sha256
from pathlib import Path
D=Path(__file__).resolve().parent
def source():
    base=(D.parent/'joint_guard/main.rs').read_bytes()
    assert sha256(base).hexdigest()=='0e0a91d01e807c45b0b327a152b6518508c0e397ee74ca1e760d007c5d942029'
    s=base.decode()
    def change(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    change('Test three controller editions decoded from actual F32 projections.', 'Paired stress test of editable error policies. All actions remain disabled.')
    change('check: bool,','policy: i64,')
    change('[0, 1].contains(&x[6])','[0, 1, 2].contains(&x[6])')
    change('check: x[6] != 0,','policy: x[6],')
    change('    mismatch: bool,','    mismatch: bool,\n    recover: bool,')
    change('compare: if self.edit.check {','compare: if self.edit.policy != 0 {')
    change('mismatch: false,','mismatch: false,\n            recover: self.edit.policy == 2,')
    change('''                // Preserve the time step. No injected activation enters this checkpoint.
                drive_q24.fill(0);
                prediction_q24.fill(0);
                prediction_q24[2] = Q;''','''                if self.recover {
                    // A policy, not an assumption of correctness. The independent tap can be wrong.
                    drive_q24[0] = w;
                    drive_q24[1] = -w;
                    prediction_q24[0] = w;
                    prediction_q24[1] = -w;
                } else {
                    drive_q24.fill(0);
                    prediction_q24.fill(0);
                    prediction_q24[2] = Q;
                }''')
    change('                    &raw,','''                    if row["tap"] == true && j == k {
                        &other
                    } else {
                        &raw
                    },''')
    change('        let decisions: Vec<_>', '''        let other: Vec<i64> = raw.iter().map(|x| -*x).collect();
        let decisions: Vec<_>''')
    return s.encode()
if __name__=='__main__': print(sha256(source()).hexdigest())
