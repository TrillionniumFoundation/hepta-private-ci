"""Wire four HIA-generated routing bytes and seven grid spacings into the fixed trial consumer."""
from pathlib import Path
from hashlib import sha256
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_adopt'))
import native

def source5():
    raw=native.source()
    assert sha256(raw).hexdigest()=='69e06af9079693512cd8006ba473194a7ecd22a6bfeba04aeb2aaff6be2d36c2'
    s=raw.decode()
    def replace(x,y):
        nonlocal s
        assert s.count(x)==1,x
        s=s.replace(x,y)
    replace('    policy: i64,','''    policy: i64,
    step: i64,
    cap: i64,
    rule: [i64; 4],''')
    replace('assert_eq!(x.len(), 7);','''assert_eq!(x.len(), 13);
        assert!((1..=8192).contains(&x[7]) && (1..=512).contains(&x[8]));
        assert!(x[9..].iter().all(|i| (0..=2).contains(i)));''')
    replace('[0, 1, 2].contains(&x[6])','[1, 3].contains(&x[6])')
    replace('            policy: x[6],','''            policy: x[6],
            step: x[7],
            cap: x[8],
            rule: x[9..].try_into().unwrap(),''')
    replace('    recover: bool,','    routing: Edit,')
    replace('            recover: self.edit.policy == 2,','            routing: self.edit,')
    replace('''                if self.recover {
                    // A policy, not an assumption of correctness. The independent tap can be wrong.
                    drive_q24[0] = w;
                    drive_q24[1] = -w;
                    prediction_q24[0] = w;
                    prediction_q24[1] = -w;
                } else {
                    drive_q24.fill(0);
                    prediction_q24.fill(0);
                    prediction_q24[2] = Q;
                }''','''                let d = drive_q24[0];
                let p = prediction_q24[0];
                let r = self.routing;
                let a = (d - w).abs() <= r.cap && w % r.step == 0 && (p == d || p == w);
                let b = d == p && d % r.step == 0;
                let j = a as usize + 2 * b as usize;
                let route = if r.policy == 3 { r.rule[j] } else { 0 };
                if route == 0 {
                    drive_q24.fill(0);
                    prediction_q24.fill(0);
                    prediction_q24[2] = Q;
                } else {
                    let x = if route == 1 { w } else { d };
                    drive_q24[0] = x;
                    drive_q24[1] = -x;
                    prediction_q24[0] = x;
                    prediction_q24[1] = -x;
                }''')
    return s.encode()
