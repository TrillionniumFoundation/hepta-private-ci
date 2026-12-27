"""Public analytic fixtures, immutable-snapshot checks, optional second replay."""
from check import HERE, Path, sys, np, norm, json, cap, gap, replay


def fixtures():
    # Construct optima independently by specifying primal feasibility and
    # nonnegative KKT multipliers before choosing the linear objective.
    rng = np.random.default_rng(28521)
    count = 0
    for p in (2, 6, 7, 32):
        for active in (False, True):
            for clipped in (False, True):
                for _ in range(16):
                    X = rng.normal(size=(p,p))
                    G = X.T@X/p + .2*np.eye(p)
                    r = rng.uniform(.02,3.)
                    u = rng.normal(size=p)
                    v = u/norm(u)*r*(1. if active else .4)
                    h = rng.normal(size=p)
                    c = -(h@v) + (0. if clipped else 1.)
                    a = rng.uniform(.1,1.) if active else 0.
                    b = rng.uniform(.1,1.) if clipped else 0.
                    q = -G@v - a*v + b*h
                    got = cap(G,q,r,h,c)
                    np.testing.assert_allclose(got,v,rtol=0.,atol=1.e-10)
                    assert gap(got,G@got+q,r,h,c)<1.e-10
                    count += 1
    # Semidefinite flat directions, zero-radius and a single-coordinate face.
    G = np.diag([1.,0.])
    for q,expected in [([-.2,0.],[.2,0.]),([0.,-2.],[0.,1.])]:
        np.testing.assert_allclose(cap(G,np.array(q),1.,np.ones(2),1.),expected,atol=1.e-13)
    np.testing.assert_array_equal(cap(G,np.ones(2),0.,np.ones(2),1.),[0.,0.])
    np.testing.assert_allclose(cap(np.eye(1),np.ones(1),1.,np.ones(1),-.2),[.2])
    return count + 4


def check():
    data=json.loads((HERE/'results.json').read_text())
    cases=data['arms']
    assert set(cases)=={'keep8','free7','keep33','permuted','moment'}
    assert data['restored_per_reader']==36
    assert len(set(x['support_sha256'] for x in cases.values()))==5
    for name,item in cases.items():
        m = item['methods']
        assert m['quadratic79']['sha256']==m['gradient79']['sha256']
        assert m['quadratic79']['continuous_energy_gap_upper'] < 1.e-11
        assert m['metric_adam79']['continuous_energy_gap_upper'] < 1.e-11
        assert m['adam79']['continuous_energy'] - m['quadratic79']['continuous_energy'] > .0003
        assert m['direct']['continuous_energy_gap_upper'] < 5.e-8
        assert m['remove_B_only']['words']+1==m['direct']['words']
        for row in m.values():
            assert row['hits']==9 and row['day_pass']==dict(C=0,F=0)
            assert row['raw_l2']<=1. and row['radius']<=.04860 and row['aggregate']<.04900116063
    keep = cases['keep8']['methods']
    assert keep['archived_noB']['ulp_difference']==1
    assert keep['archived_noB']['sha256']!=keep['remove_B_only']['sha256']
    m=cases['keep33']['methods']
    assert m['metric_adam79']['sha256']==m['quadratic79']['sha256']
    return data


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print('KKT and boundary tests',fixtures())
    expected=check()
    print('Aggregate diagnostics verified')
    if len(sys.argv)>1:
        assert expected==replay(Path(sys.argv[1]))
        print('Real replay matches across all 36 ablations')
