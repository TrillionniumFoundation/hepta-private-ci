"""Portable readback checks. Does not require an evaluation dataset."""
from pathlib import Path
from hashlib import sha256
import json,math

HERE=Path(__file__).resolve().parent


def read(name):return json.loads((HERE/name).read_bytes())


def pin(name):return sha256((HERE/name).read_bytes()).hexdigest()


def verify():
    lock=read('lock.json')
    assert pin('lock.json')=='5f4e71077427f21f1cad43b7bf2da9c166b9449f271e6b03e2655f1091bbfd6e'
    assert all(pin(k)==v for k,v in lock['scripts'].items())
    assert lock['pairs']==1024 and lock['seed']==942861735193 and lock['bootstrap']==999
    choice=read('selected.json')
    thermal=read('proposals.json')
    for name,t in thermal.items():
        assert t['gradient_error']<1.e-6
        assert t['calls']==sum(a['calls']for a in t['steps'])
        assert all(1<=a['calls']<=48 for a in t['steps'])
        assert {a['temperature']for a in t['steps']}==set(range(6,35,4))
        assert {a['penalty']for a in t['steps']}=={0,8}
        old=choice[name]
        for tag,n in old['bp_selected'].items():
            arm=old['arms']['bp_'+tag]
            assert arm['delta']==(0. if n==0 else t['steps'][n-1]['delta'])
        assert old['restored']and old['arms']['bp_guard']['protected']
        assert old['arms']['shared']['delta']==2.**-26
        assert old['arms']['protected']['J']>=old['arms']['bp_guard']['J']
    manifest=read('sealed.json')
    assert manifest['lock']==pin('lock.json')
    assert manifest['versions']==24 and manifest['actors']==22
    assert all(z['totals']['actor_trees']==22528 for z in manifest['domains'].values())
    assert manifest['restored']
    verdict=read('decision.json')
    assert verdict['verified']==pin('sealed.json')
    assert len(verdict['files'])==4
    assert not verdict['all_valid']and not any(verdict['pass_counts'].values())
    held=0;contrasts=0
    for name,h in verdict['files'].items():
        assert pin(name)==h
        doc=read(name)
        for k,rows in doc['models'].items():
            assert rows['shared']['tree_changes']==0
            assert not rows['protected']['against_bp']['tree_changes']
            for key,r in rows.items():
                if key=='base':continue
                assert not r['pass_all']
                if key=='pooled'and k=='sum':
                    assert r['gain']['J']>0 and r['paired95'][0]>0
                    assert r['worlds']['joint_regressions']>0
                for z in ([r,r['against_bp']]if 'against_bp'in r else [r]):
                    contrasts+=1
                    terms=z['gain']
                    g=terms['mean']+.25*terms['risk_reduction']+.01*terms['calls_saved']
                    assert abs(g-terms['J'])<1.e-12
                    assert z['tree_changes']>=z['joint_changes']+z['tiny']
                    if not z['tree_changes']:
                        assert all(v==0. for v in terms.values())and z['paired95']==[0.,0.]
                    assert z['protected']==(z['worlds']['joint_regressions']==0
                            and min(terms[k]for k in ('mean','risk_reduction','calls_saved'))>=-1.e-10)
                held+=1
    assert held==80 and contrasts==112
    gap=read('coverage.json')
    assert gap['candidates']==pin('selected.json')
    for name,d in gap['diagnostic'].items():
        assert d['subintervals']==sum(d['reasons'].get(x,0)for x in ('open','unchanged_domain','harm'))
        assert d['excluded']==(d['reasons'].get('open',0)==0)
        assert d['excluded']
        if name=='E6':
            assert d['subintervals']==9 and d['reasons']['harm']==8 and d['reasons']['both_laws_harmed']==8
        else:
            assert d['subintervals']==1 and all(s['varied']==0 for s in d['details'].values())
    print('verified',held,'frozen comparisons',contrasts,'including direct/BP pairs')


if __name__=='__main__':verify()
