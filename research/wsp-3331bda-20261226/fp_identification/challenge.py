"""Seventh-observation perturbation study and separate, explicitly local CPU benchmark."""
from bench import (np, Profile, reference_six, landing, table_error, stats, synthetic, FIXED, BASE,
                   roots, prompts, hidden, gradient, DRAFT, TOL, meta, sha256, g, json, HERE, digest)
from time import process_time_ns
assert digest(HERE/'CHALLENGE.md')=='ac8b40fcd18c0b67ddda1a2b2f4157a7991558c5c4f2f316eebbc71e33b9c77c'
SEED=3461533


def stress():
    rows=[]
    for target in synthetic():
        a=Profile(reference_six(target))
        choice,_=a.select()
        def noisy(cut):
            y=landing(target,cut)
            return max(table_error(a.landing(cut,y+step),target) for step in (-1e-6,1e-6))
        rows.append([noisy(choice),noisy(FIXED)])
    auto,fixed=np.array(rows).T
    return dict(n=len(rows),adaptive=stats(auto),fixed=stats(fixed),
                smaller=int((auto<fixed).sum()),ties=int((auto==fixed).sum()),
                fixed_over_adaptive=stats(fixed/auto),rows_digest=sha256(g.codec.canonical(rows)).hexdigest())


def timing():
    cases=prompts()
    design=roots(cases,BASE['network'])
    six=reference_six(BASE)
    prior=Profile(six)
    cut,_=prior.select()
    pair,_=design.select(prior)
    y=landing(BASE,cut)
    ref=np.r_[six,y]
    z=hidden(BASE,cases,pair)
    def solve():
        path=Profile(six)
        ix,_=path.select()
        assert ix==cut
        return path.landing(ix,y)
    def alternative():
        path=Profile(six)
        ix,_=design.select(path)
        assert ix==pair
        return path.solve(lambda t:design.predict(t)[ix],z)
    stages={'adaptive':solve,'hidden7':alternative,'gradient1':lambda:gradient(ref,cut,DRAFT,1)[0],
            'gradient4':lambda:gradient(ref,cut,DRAFT,4)[0]}
    times={k:[] for k in stages}
    design_times=[]
    rng=np.random.default_rng(SEED)
    for i in range(12):
        for k in rng.permutation(list(stages)):
            tick=process_time_ns()
            solution=stages[k]()
            duration=(process_time_ns()-tick)/1e6
            assert table_error(solution,BASE)<TOL
            if i:
                times[k].append(duration)
        tick=process_time_ns()
        pick,_=design.select(prior)
        elapsed=(process_time_ns()-tick)/1e6
        assert pick==pair
        if i:
            design_times.append(elapsed)
    times['hidden_selection_only']=design_times
    return dict(units='single process CPU ms',seed=SEED,rounds=11,
                timings={k:stats(v) for k,v in times.items()})


if __name__=='__main__':
    import sys
    row=timing() if '--timing' in sys.argv else stress()
    print(json.dumps(dict(**meta('CHALLENGE.md','challenge.py'),**row),
                     indent=2,sort_keys=True,allow_nan=False))
