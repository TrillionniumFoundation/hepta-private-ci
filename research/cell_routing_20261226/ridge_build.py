"""Turn the offline example into the signed Q40 to Q24 ridge projection driver."""
from hashlib import sha256
from pathlib import Path
import sys
from four_build import source as four

PROJECTION = r"""struct Counts {
    view: usize,
    words: Vec<u64>,
    alpha: Vec<i64>,
}
fn even(z: i64) -> i64 {
    let q = z.div_euclid(1 << 22);
    let r = z.rem_euclid(1 << 22);
    q + i64::from(r > (1 << 21) || (r == (1 << 21) && (q & 1) == 1))
}
impl Counts {
    fn solve(&self, session: &Session) -> Result<Vec<i64>, CellExecutionError> {
        let view = session.domain.split('-').nth(2).and_then(|x| x.parse::<usize>().ok());
        if view != Some(self.view)
            || self.view >= 4
            || self.words.len() > 64
            || self.words.len() != self.alpha.len()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut weights = vec![0_i64; DIM + 1];
        let end = 1 + (245_usize - self.view).div_ceil(4);
        if self.view == 0 {
            weights[DIM] = -(1_i64 << 39);
        }
        for (&word, &a) in self.words.iter().zip(&self.alpha) {
            if word & 1 == 0 || word >> end != 0 || !(-(2_i64 << 40)..=(2_i64 << 40)).contains(&a) {
                return Err(CellExecutionError::InvalidInput);
            }
            for (j, v) in weights.iter_mut().enumerate().take(end).skip(1) {
                if ((word >> j) & 1) != 0 {
                    *v += a;
                }
            }
            if self.view == 0 {
                weights[DIM] += a;
            }
        }
        for x in &mut weights {
            *x = even(*x);
        }
        if weights.iter().map(|v| v.abs()).sum::<i64>() > Q {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(weights)
    }
}
"""


def source():
    base = four()
    i = base.index("struct Counts {")
    j = base.index("struct Learner",i)
    s = base[:i]+PROJECTION+base[j:]
    for a,b,n in (
        ("Synthetic set membership","Synthetic dual ridge",1),
        ("self.counts.solve()?","self.counts.solve(self.session)?",1),
        ("view-membership","ridge-view",1),
        ("tool-membership:","ridge-label:",1),
        ("success-and-host-grant-v1","terminal-only-ridge-4-q40-v1",2),
        ("small count projection","dual projection",1),
        ('["books","gold" | "script"', '["ridge","script"',1),
    ):
        if s.count(a)!=n:
            raise ValueError(a)
        s = s.replace(a,b)
    return s


if __name__=="__main__":
    content = source().encode()
    with Path(sys.argv[1]).open("xb") as dst:
        dst.write(content)
    print(sha256(content).hexdigest())
