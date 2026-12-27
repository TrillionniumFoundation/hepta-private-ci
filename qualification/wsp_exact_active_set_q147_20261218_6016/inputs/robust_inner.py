"""Exact stored-word compiler for the predeclared BP4-centered convex inner set.

No Actor, optimizer, world generation, or file mutation occurs on import.
Absolute Q variables avoid an unaccounted floating B+delta formation step.
"""
from fractions import Fraction as F
import math
import numpy as np

D = F(1, 2**10)
TARGET = F(1, 2**15)
STRICT = F(1, 2**40)
NUMERICAL = F(1, 2**42)
U32 = F(1, 2**24)
U64 = F(1, 2**53)
GAMMA = F(100, 2**53-100)
TINY = F(100, 2**1074)/(1-100*U64)
EDITABLE = (1, 2, 3)


def need(ok, text):
    if not ok:
        raise ValueError(text)


def fr(x):
    return F.from_float(float(x))


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), F(0))


def nearest_f32_exact(x):
    """Single exact rational -> nearest-even binary32, avoiding double rounding."""
    approximate = np.float32(float(x))
    need(np.isfinite(approximate), 'finite nearest-even neighborhood')
    candidates = [approximate,
                  np.nextafter(approximate, np.float32(-np.inf), dtype=np.float32),
                  np.nextafter(approximate, np.float32(np.inf), dtype=np.float32)]
    candidates = [v for v in candidates if np.isfinite(v)]
    def key(v):
        bits = int(np.asarray(v, np.float32).view(np.uint32))
        return abs(fr(v)-x), bits & 1, bits
    return min(candidates, key=key)


def inward_f32(x, lower):
    word = nearest_f32_exact(x)
    direction = np.float32(np.inf if lower else -np.inf)
    for _ in range(3):
        if (fr(word) >= x if lower else fr(word) <= x):
            return float(word)
        word = np.nextafter(word, direction, dtype=np.float32)
    raise ValueError('inward binary32 endpoint did not converge')


class FrozenInner:
    def __init__(self, data):
        self.data = data
        H = data['hidden49']; B = data['reference_head']; q = data['BP4_q']
        masks = data['masks']; labels = data['desired_actions']
        need(H.shape == (1387,49) and B.shape == (4,49) and q.shape == (1387,6), 'fixed design dimensions')
        need(H.dtype == B.dtype == q.dtype == np.float64 and np.isfinite(H).all()
             and np.isfinite(B).all() and np.isfinite(q).all(), 'finite exact stored words')
        need(np.all(np.abs(H) <= 1) and np.all(H[:,-1] == 1), 'hidden49 domain')
        need(np.array_equal(B, B.astype(np.float32).astype(np.float64)), 'deployed baseline binary32')
        need(masks.shape == (1387,6) and masks.dtype == bool and labels.shape == (1387,), 'masks and labels')
        self.target = int(data['target_position'])
        need(self.target == 703 and int(data['global_ids'][self.target]) == 23824
             and int(labels[self.target]) == 1, 'frozen target identity')
        self.B = B; self.base = B[:3].ravel().copy(); self.b = list(map(fr, self.base))
        self.H = [list(map(fr, row)) for row in H]
        self.lower = np.asarray([inward_f32(b-D, True) for b in self.b])
        self.upper = np.asarray([inward_f32(b+D, False) for b in self.b])
        self.lower_exact = list(map(fr, self.lower)); self.upper_exact = list(map(fr, self.upper))
        self.rows = []; self.fixed = []; self.rhs = []; self.reserves = []
        self.A = np.zeros((3423,147), np.float64)
        expected = []
        for i, h in enumerate(self.H):
            legal = np.flatnonzero(masks[i]).astype(int).tolist(); w = int(labels[i])
            need(w in legal, 'frozen legal winner')
            error = {}
            for action in EDITABLE:
                base = self.b[(action-1)*49:action*49]
                eps = [U32*(abs(v)+D)+F(1,2**150) for v in base]
                cast = sum((abs(hh)*ee for hh,ee in zip(h,eps)),F(0))
                old = GAMMA*sum((abs(hh*bb) for hh,bb in zip(h,base)),F(0))+TINY
                new = GAMMA*sum((abs(hh)*(abs(bb)+D+ee) for hh,bb,ee in zip(h,base,eps)),F(0))+TINY
                error[action] = cast+old+new
            for u in legal:
                if u == w:
                    continue
                gap = fr(q[i,w])-fr(q[i,u]); strict = u < w
                if w not in EDITABLE and u not in EDITABLE:
                    need(gap > 0 if strict else gap >= 0, 'exact fixed terminal first-argmax condition')
                    self.fixed.append((i,w,u,gap,strict)); continue
                row = []
                for sign,a in ((1,w),(-1,u)):
                    if a in EDITABLE:
                        for j,v in enumerate(h):
                            if v:
                                row.append(((a-1)*49+j, sign*v))
                target = i == self.target
                semantic = TARGET if target else STRICT if strict else F(0)
                bound = error.get(w,F(0))+error.get(u,F(0))
                reserve = bound+semantic+NUMERICAL
                k = len(self.rows)
                for j,v in row:
                    self.A[k,j] = float(v)
                self.rows.append(row); self.rhs.append(reserve-gap)
                self.reserves.append({'row':k,'position':i,'winner':w,'loser':u,'target':target,
                                      'strict':strict,'saved_gap':gap,'numeric_error_bound':bound,
                                      'semantic_margin':semantic,'numerical_reserve':NUMERICAL})
                expected.append((i,w,u,int(target),int(strict)))
        need(len(self.rows)==3423 and len(self.fixed)==1138, 'all legal comparisons compiled')
        need(np.array_equal(np.asarray(expected,np.int32),data['comparison_rows']), 'exact preflight comparison identities')
        self.target_read_row = next(k for k,r in enumerate(self.reserves)
                                    if r['target'] and r['winner']==1 and r['loser']==2)
        need(sum(r['target'] for r in self.reserves)==4, 'target compares all four legal opponents')

    def exact_residuals(self, q):
        delta = [v-b for v,b in zip(q,self.b)]
        return [sum((a*delta[j] for j,a in row),F(0))-r for row,r in zip(self.rows,self.rhs)]

    def check_exact(self, q):
        need(len(q)==147, 'complete Q147')
        residuals = self.exact_residuals(q)
        lower = [v-lo for v,lo in zip(q,self.lower_exact)]
        upper = [hi-v for v,hi in zip(q,self.upper_exact)]
        return {'feasible':min(residuals)>=0 and min(lower)>=0 and min(upper)>=0,
                'minimum_row_residual':min(residuals),'minimum_box_residual':min(lower+upper),
                'violated_rows':[i for i,v in enumerate(residuals) if v<0],
                'objective':sum(((v-b)**2 for v,b in zip(q,self.b)),F(0))/2}

    def analytic_projection(self):
        k = self.target_read_row; a = self.rows[k]; b = self.rhs[k]
        norm = sum((v*v for _,v in a),F(0))
        need(b>0 and norm>0, 'nontrivial target WAIT minus READ correction')
        q = self.b.copy()
        for j,v in a:
            q[j] += b*v/norm
        return q, {'row':k,'rhs':b,'row_squared_norm':norm,
                   'universal_continuous_lower_bound':b*b/(2*norm),
                   'proof':'Cauchy-Schwarz one-halfspace projection; global optimum only if all frozen rows and box pass.'}

    def stored_verification(self, continuous, original_f64=None):
        stored_words = np.asarray([nearest_f32_exact(v) for v in continuous],np.float32)
        if original_f64 is not None:
            original_f64=np.asarray(original_f64,np.float64)
            need(original_f64.shape==(147,) and list(map(fr,original_f64))==continuous,
                 'exact F64 endpoint identity including separate zero sign')
            negative_zero=(original_f64==0)&np.signbit(original_f64)
            stored_words[negative_zero]=np.float32(-0.0)
        stored = [fr(v) for v in stored_words]
        need(all(abs(s-b)<=D for s,b in zip(stored,self.b)), 'stored F32 exact BP4 box')
        need(all(abs(s-x)<=U32*(abs(b)+D)+F(1,2**150)
                 for s,x,b in zip(stored,continuous,self.b)), 'actual storage error within frozen bound')
        details = []
        for row, description in zip(self.rows,self.reserves):
            i = description['position']; h = self.H[i]
            nominal = description['saved_gap']+sum((a*(stored[j]-self.b[j]) for j,a in row),F(0))
            error = F(0)
            for action in (description['winner'],description['loser']):
                if action not in EDITABLE:
                    continue
                start = (action-1)*49
                old = self.b[start:start+49]; new = stored[start:start+49]
                error += GAMMA*sum((abs(hh*bb)+abs(hh*ss) for hh,bb,ss in zip(h,old,new)),F(0))+2*TINY
            lower = nominal-error; wanted = description['semantic_margin']
            passed = lower >= wanted+NUMERICAL
            details.append({'row':description['row'],'saved_gap_plus_exact_stored_change':nominal,
                            'old_plus_new_dot_error':error,'actual_Actor_margin_lower_bound':lower,
                            'required_semantic_margin':wanted,'pass':passed})
        return stored_words.astype(np.float64), {
            'all_stored_box_pass':True,'all_F32_cast_bounds_pass':True,
            'all_actual_margin_lower_bounds_pass':all(d['pass'] for d in details),
            'continuous_inner':self.check_exact(continuous),
            'stored_continuous_inner':self.check_exact(stored),
            'stored_objective':sum(((v-b)**2 for v,b in zip(stored,self.b)),F(0))/2,
            'maximum_actual_cast_error':max(abs(x-y) for x,y in zip(stored,continuous)),
            'details':details,
            'scope':'Requires original-profile H and fixed terminal bit equality, independently checked by one full Actor pass. Stored-F32 global optimality is not claimed.'}
