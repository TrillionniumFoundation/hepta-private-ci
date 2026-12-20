"""Exact arithmetic on 144 saved policy records; no actor/model execution."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import io
import json
import lzma
import struct
import zipfile

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
SCI=BASE/'f32_exact_failure_50559105032/originals/run_01'
checks=[]
def check(n,c):
    checks.append({'name':n,'passed':bool(c)})
    if not c: raise ValueError(n)
def sha(b): return hashlib.sha256(b).hexdigest()
def q(x): return F(int(x[0]),int(x[1]))
def rec(x): return [str(x.numerator),str(x.denominator)]
spec=json.loads((SCI.parent/'INPUT.json').read_bytes())
compressed=(BASE/'originals_59_failed_prefix.zip.xz').read_bytes()
check('hard old compressed pin',sha(compressed)=='27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130')
d=lzma.LZMADecompressor(memlimit=64<<20)
raw=d.decompress(compressed,max_length=(96<<20)+1)
check('hard old bounded zip pin',d.eof and not d.unused_data and len(raw)==23360175
      and sha(raw)=='ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67')
z=zipfile.ZipFile(io.BytesIO(raw))
mb=(SCI/'ARTIFACT_MANIFEST.json').read_bytes()
check('hard new manifest pin',hashlib.sha1(b'blob '+str(len(mb)).encode()+b'\0'+mb).hexdigest()
      =='56a099bcd940a974a17de23c2459430a34866a59')
manifest={x['name']:x for x in json.loads(mb)['files']}

def margin(node,label):
    legal=node['legal_actions'];check(label+' all5',legal==[0,1,2,3,4])
    words=struct.unpack('<5f',bytes.fromhex(node['policy_f32_hex']))
    w=[F.from_float(x) for x in words];check(label+' positive',all(x>0 for x in w))
    p=[x/sum(w) for x in w];check(label+' saved normalization',p==list(map(q,node['normalized_represented_probabilities'])))
    quota=[11*x for x in p];floor=[x.numerator//x.denominator for x in quota]
    rem=[x-f for x,f in zip(quota,floor)];left=11-sum(floor)
    order=sorted(range(5),key=lambda j:(-rem[j],j));selected=set(order[:left])
    counts=[1+floor[j]+int(j in selected) for j in range(5)]
    check(label+' count reproduction',counts==node['integer_counts'] and sum(counts)==16 and 0<=left<5)
    a=min(min(x,1-x) for x in rem)
    gap=min((rem[i]-rem[j] for i in selected for j in range(5) if j not in selected),default=None)
    rho=a/11 if gap is None else min(a/11,gap/22)
    return p,{'rho':rec(rho),'floor_distance':rec(a),'cut_gap':None if gap is None else rec(gap),
              'floors':floor,'selected':sorted(selected),'counts':counts,'rho_decimal':float(rho),
              'cut_tie_with_all_nonintegral_quota':a>0 and gap==0}

rows=[]
for i in range(8):
    role=spec['roles'][f'tree_{i:02d}'];ob=z.read(role['member'])
    check(f'old tree{i} pin',len(ob)==role['bytes'] and sha(ob)==role['sha256'])
    name=f'train_baseline/tree_{i:02d}.json';nb=(SCI/name).read_bytes();pin=manifest[name]
    check(f'new tree{i} pin',len(nb)==pin['bytes'] and sha(nb)==pin['sha256'])
    old=json.loads(ob);new=json.loads(nb)
    check(f'context{i} paired nodes',old['video_id']==new['video_id'] and len(old['policy_nodes'])==len(new['policy_nodes'])==9)
    for h,(an,bn) in enumerate(zip(old['policy_nodes'],new['policy_nodes'])):
        a,ar=margin(an,f'{i}/{h}/old');b,br=margin(bn,f'{i}/{h}/new')
        delta=max(abs(x-y) for x,y in zip(a,b));same=ar['counts']==br['counts']
        covered=delta<q(ar['rho']);reverse=delta<q(br['rho'])
        check(f'{i}/{h} sufficient radius implication',not (covered or reverse) or same)
        rows.append({'context':i,'video_id':old['video_id'],'node':h,'old':ar,'new':br,
                     'observed_probability_linf':rec(delta),'observed_probability_linf_decimal':float(delta),
                     'counts_equal':same,'covered_by_old_sufficient_radius':covered,
                     'covered_by_new_sufficient_radius':reverse})
report={'schema':'hepta.saved-hamilton-count-stability.v1','status':'COMPLETE_SAVED_DATA_ARITHMETIC',
        'rows':rows,'checks':checks,'check_count':len(checks),'all_passed':all(x['passed'] for x in checks),
        'counts_changed':[r for r in rows if not r['counts_equal']],
        'old_cut_ties':sum(r['old']['cut_tie_with_all_nonintegral_quota'] for r in rows),
        'new_cut_ties':sum(r['new']['cut_tie_with_all_nonintegral_quota'] for r in rows),
        'observed_changes_inside_old_radius':sum(r['covered_by_old_sufficient_radius'] for r in rows),
        'limitations':['Sufficient radius may be zero even when a larger exact cell argument would preserve counts.',
                       'Observed differences do not prove a whole-program backend error bound.',
                       'P50 membership does not establish floor satisfaction or unchanged law.']}
(ROOT/'COUNT_MARGINS.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'checks':len(checks),'all_passed':report['all_passed'],'old_cut_ties':report['old_cut_ties'],
                  'new_cut_ties':report['new_cut_ties'],'observed_changes_inside_old_radius':report['observed_changes_inside_old_radius'],
                  'changed':[{'context':r['context'],'video_id':r['video_id'],'node':r['node'],
                              'old_rho':r['old']['rho'],'new_rho':r['new']['rho'],
                              'delta':r['observed_probability_linf']} for r in report['counts_changed']]},ensure_ascii=False))
