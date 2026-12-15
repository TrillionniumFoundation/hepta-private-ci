"""Offline diagnosis, candidate design, held-out native replay and fail-closed review.
Does not expose a publish or live-replace operation. Input paths select trusted code/data.
"""
from pathlib import Path
import argparse
import json
import sys
import numpy as np
from scipy.special import softmax
from sweep import load,fit,forward,evaluate,sha,row


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def screen(rows,selected):
    # C chose at most one intervention. Never substitute the best F candidate.
    if selected == 'WAIT':
        return 'retain_original', ['C_abstained']
    hits = [r for r in rows if r['name']==selected]
    require(len(hits)==1, 'unrecognized C choice')
    winner=hits[0]
    reasons=[]
    if not winner['C_eligible']:
        reasons.append('validation_failed')
    if not winner['fits_original_budget']:
        reasons.append('wide_radius_diagnostic_only')
    require(type(winner.get("all_condition_mask")) is int and
            0<=winner['all_condition_mask']<4096,'missing or invalid native stress verdict')
    if winner['all_condition_mask']:
        reasons.append('native_joint_stress_failed')
    if winner['stress_mask']:
        reasons.append('incomplete_or_failed_stress')
    if winner['F_nominal_and_coverage_mask'] & 7:
        reasons.append('no_joint_pass')
    if winner['F_nominal_and_coverage_mask'] & 8:
        reasons.append('incomplete_forward_evidence')
    if not winner['reverted']:
        raise RuntimeError('unverified restoration')
    return ('retain_original' if reasons else 'offline_review_only'), reasons


def process(path,binary,reference,expected_packet=None):
    require(__debug__,'use Python with assertions enabled')
    ref=json.loads(reference.read_text())
    from_dir=binary.resolve().parent.parent
    sys.path.insert(0,str(from_dir))
    from forward_packet import native_forward
    m=load(path)
    prior,models=fit(m)
    src=m['src']
    images=[]
    mixtures=[]
    names=[]
    for name,(x,_) in models.items():
        if name=='source':
            continue
        raw=softmax(forward(m,x),axis=1)
        u,C,_=evaluate(m,1,prior,raw)
        require(str(u)==ref['models'][name]['C']['mix'],'C selection drift')
        require(C['pick_pass']==ref['models'][name]['C']['pick_pass'],'C gate drift')
        names.append(name)
        images.append(x)
        mixtures.append(u)
    eligible=[name for name in names if ref['models'][name]['C']['pick_pass']]
    def rank(name):
        c=ref['models'][name]['C']
        # The numeric order only breaks exact ties after the economic keys.
        return c['worst_ndu_lower'], c['worst_cash'], -float(mixtures[names.index(name)])
    selected = max(eligible,key=rank) if eligible else 'WAIT'
    require(selected==ref['selection'],'frozen choice mismatch')
    result=native_forward(binary.resolve(),m,images,mixtures,pinned=expected_packet)
    require(result['readout_forward_recomputed'] and not result['encoder_recomputed'],'invalid forward scope')
    require(result['source_sha256']==sha(src),'source drift')
    require(result['panel_sha256']==ref['native']['panel_sha256'],'independent gate digest mismatch')
    require(len(result['reports'])==len(images),'replay size')
    parent=(path/'native/input/parent.safetensors').read_bytes()
    require(sha(parent)=='52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73','parent drift')
    meta=json.loads(parent[8:8+int.from_bytes(parent[:8],'little')])
    def tensor(key):
        off=8+int.from_bytes(parent[:8],'little')
        a,b=meta['model.scorer.3.'+key]['data_offsets']
        return np.frombuffer(parent[off+a:off+b],'<f4').astype(float)
    center=tensor('A')*tensor('B').item()
    summary=[]
    for name,x,r in zip(names,images,result['reports']):
        p=ref['models'][name]
        f=p['F']
        require(sha(x)==r['candidate'] and r['inverse_readback'],'unverified edit')
        require(r['calls']==f['calls'] and r['puts']==f['puts'] and
                r['max_holes']==f['any_holes'],'action or coverage drift')
        actual=[r['raw_nll'],r['mixed_nll'],r['prior_nll'],sum(r['nominal_cash']),
                sum(r['nominal_ndu_lower']),sum(r['nominal_ndu_upper']),r['worst_ndu_lower']]
        saved=[p['raw_nll'],p['mixed_nll'],p['prior_nll'],f['cash_known_nominal'],
               f['ndu_nominal_lower'],f['ndu_nominal_upper'],f['worst_ndu_lower']]
        np.testing.assert_allclose(actual,saved,rtol=0,atol=1e-10)
        d3=float(np.linalg.norm(row(x)[:-1]*row(x)[-1]-center))
        raw=float(np.linalg.norm(row(x)-row(src)))
        # First and ACT are unchanged. The combined radius is slack for this support.
        ok=d3<=0.0020821878778443555 and raw<=1. and r['words']<=1024
        summary.append(dict(name=name,raw_distance=raw,absolute_row_distance=d3,C_eligible=p['C']['pick_pass'],words=r['words'],
            F_nominal_and_coverage_mask=r['reject_mask'],stress_mask=r['stress_mask'],
            all_condition_mask=r['all_condition_mask'],worst_ndu_floor_micro=r['worst_ndu_floor_micro'],
            reverted=r['inverse_readback'],fits_original_budget=ok))
    count=sum(item['all_condition_mask']==0 for item in summary)
    require(count==result['intersection_count'] and result['empty_patch']==(count==0)
            and (result['offline_pick'] is None)==(count==0),'invalid native intersection')
    decision,reasons=screen(summary,selected)
    require((path/'native/input/latest.safetensors').read_bytes()==src,'source no longer matches')
    return dict(schema='wsp19.offline_review.v2',decision=decision,
        native_common_count=count,native_empty_patch=result['empty_patch'],
        reasons=reasons,
        mechanism='last PRICE LoRA A only',locked=['first layer','ACT','v3 production profile'],
        proposal_count=len(names),selected_on_C=ref['selection'],review=summary,
        data_binding={k:result[k] for k in ['packet_sha256','panel_sha256','source_sha256','source_readout_sha256']},
        candidate_forward=True,encoder_forward=False,deployment_authorized=False,
        live_writes=0,source_verified=True,labels=result['labels'],covered=result['known'],slots=result['total'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('binary',type=Path)
    parser.add_argument('--pin')
    args=parser.parse_args()
    print(json.dumps(process(args.path,args.binary,Path(__file__).with_name('results.json'),args.pin),
                     indent=2,allow_nan=False))
