"""Paired retained-tree arithmetic. No model, scoring, exp/log or solver."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import io
import json
import lzma
import zipfile

BASE = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
FAIL = BASE / 'f32_exact_failure_50559105032'
SCI = FAIL / 'originals/run_01'
MAPPING = BASE / 'same_ce_cached_breakpoint_v2/actual_local_one/mapping.original.json'
CHECKS = []
IDENTITIES = []

def check(name, condition):
    CHECKS.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def git(b):
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()

def fraction(x):
    return F(int(x[0]), int(x[1]))

def rec(x):
    return [str(x.numerator), str(x.denominator)]

def identity(name, b):
    row = {'name': name, 'bytes': len(b), 'sha256': sha(b), 'git_blob': git(b)}
    IDENTITIES.append(row)
    return row

def pinned(name, b, spec):
    check('pinned '+name, len(b)==spec['bytes'] and sha(b)==spec['sha256'])
    identity(name, b)
    return json.loads(b)

spec_bytes = (FAIL/'originals/INPUT.json').read_bytes()
spec = json.loads(spec_bytes)
identity('actual_failure_INPUT', spec_bytes)
mb = MAPPING.read_bytes()
check('original mapping object', git(mb)=='65a2eaf2c33de1966550cf7c0e3637001e1339d6')
identity('mapping', mb)
mapping = json.loads(mb)
floors = {(r['context'], r['modality']):fraction(r['rhs'])
          for r in mapping['greater_equal_inequalities'] if r['kind']=='quality'}
check('original 32 floors', set(floors)=={(i,m) for i in range(8) for m in range(4)})
manifest_bytes = (SCI/'ARTIFACT_MANIFEST.json').read_bytes()
check('failure prefix manifest object', git(manifest_bytes)=='56a099bcd940a974a17de23c2459430a34866a59')
identity('new_manifest', manifest_bytes)
manifest = {r['name']:r for r in json.loads(manifest_bytes)['files']}
compressed = (BASE/'originals_59_failed_prefix.zip.xz').read_bytes()
ap = spec['archives']['failed59']
check('old archive pin', len(compressed)==ap['bytes'] and sha(compressed)==ap['sha256'])
decoder = lzma.LZMADecompressor(memlimit=64<<20)
raw = decoder.decompress(compressed, max_length=(96<<20)+1)
check('old archive bounded complete', decoder.eof and not decoder.unused_data
      and len(raw)==ap['zip_bytes'] and sha(raw)==ap['zip_sha256'])
archive = zipfile.ZipFile(io.BytesIO(raw))
modes = ['text','image','audio','video']
contexts = []
all_floors = []
old_mapped_leaves = {(r['context'],r['leaf']):r for r in mapping['leaves']}
for i in range(8):
    role = spec['roles'][f'tree_{i:02d}']
    old = pinned(f'old_tree_{i:02d}', archive.read(role['member']), role)
    name = f'train_baseline/tree_{i:02d}.json'
    new = pinned(f'new_tree_{i:02d}', (SCI/name).read_bytes(), manifest[name])
    check(f'context{i} same support', old['video_id']==new['video_id']
          and old['targets_sha256']==new['targets_sha256']
          and len(old['leaves'])==len(new['leaves'])==73
          and old['integer_total']==new['integer_total']==1024)
    check(f'context{i} two complete laws', sum(r['count'] for r in old['leaves'])==1024
          and sum(r['count'] for r in new['leaves'])==1024)
    old_q=[F(0) for _ in modes];new_q=old_q.copy()
    law=old_q.copy();content=old_q.copy();interaction=old_q.copy()
    tv=F(0);r_old=F(0);r_new=F(0);r_law=F(0);r_content=F(0);r_interaction=F(0)
    reward_word_changes=[]
    for j,(a,b) in enumerate(zip(old['leaves'],new['leaves'])):
        saved=old_mapped_leaves[(i,j)]
        check(f'context{i} leaf{j} roles', a['path']==b['path']==saved['path']
              and a['fee']==b['fee'] and a['payload_ids']==b['payload_ids']
              and a['terminal_status']==b['terminal_status']=='complete')
        pa=F(a['count'],1024);pb=F(b['count'],1024)
        tv+=abs(pb-pa)/2
        aq={old['payloads'][k]['mode']:fraction(old['payloads'][k]['quality']) for k in a['payload_ids']}
        bq={new['payloads'][k]['mode']:fraction(new['payloads'][k]['quality']) for k in b['payload_ids']}
        check(f'context{i} leaf{j} four qualities', set(aq)==set(bq)==set(modes)
              and [aq[m] for m in modes]==[fraction(x) for x in saved['quality']])
        check(f'context{i} leaf{j} old reward', a['reward_q32_raw']==saved['reward_q32_raw'])
        for m,mode in enumerate(modes):
            old_q[m]+=pa*aq[mode];new_q[m]+=pb*bq[mode]
            law[m]+=(pb-pa)*aq[mode]
            content[m]+=pa*(bq[mode]-aq[mode])
            interaction[m]+=(pb-pa)*(bq[mode]-aq[mode])
        ar=F(a['reward_q32_raw'],2**32);br=F(b['reward_q32_raw'],2**32)
        r_old+=pa*ar;r_new+=pb*br;r_law+=(pb-pa)*ar
        r_content+=pa*(br-ar);r_interaction+=(pb-pa)*(br-ar)
        if ar!=br:reward_word_changes.append({'leaf':j,'old':a['reward_q32_raw'],'new':b['reward_q32_raw']})
    rows=[]
    for m,mode in enumerate(modes):
        k=floors[(i,m)]; delta=new_q[m]-old_q[m]
        check(f'context{i} {mode} exact paired decomposition',delta==law[m]+content[m]+interaction[m])
        check(f'context{i} {mode} old baseline floor',old_q[m]>=k)
        # Check the old full occupancy matrix against the same independently paired leaf value.
        row=next(r for r in mapping['greater_equal_inequalities'] if r['kind']=='quality'
                 and r['context']==i and r['modality']==m)
        matrix_value=sum((F(int(n),int(d))*fraction(mapping['baseline_occupancy'][v])
                          for v,n,d in row['terms']),F(0))
        check(f'context{i} {mode} old matrix value',matrix_value==old_q[m])
        out={'context':i,'video_id':new['video_id'],'modality':mode,'old':rec(old_q[m]),
             'new':rec(new_q[m]),'kappa':rec(k),'old_margin':rec(old_q[m]-k),
             'new_margin':rec(new_q[m]-k),'new_floor_holds':new_q[m]>=k,
             'new_minus_old':rec(delta),'law_only_at_old_content':rec(law[m]),
             'content_only_at_old_law':rec(content[m]),'interaction':rec(interaction[m]),
             'decimal_display':{'delta':float(delta),'new_margin':float(new_q[m]-k),
                                'law':float(law[m]),'content':float(content[m]),'interaction':float(interaction[m])}}
        rows.append(out);all_floors.append(out)
    check(f'context{i} reward exact paired decomposition',r_new-r_old==r_law+r_content+r_interaction)
    contexts.append({'index':i,'video_id':new['video_id'],'leaf_total_variation':rec(tv),
                     'leaf_total_variation_decimal':float(tv),'qualities':rows,
                     'Q32_expected_reward':{'old':rec(r_old),'new':rec(r_new),
                        'delta':rec(r_new-r_old),'law':rec(r_law),'content':rec(r_content),
                        'interaction':rec(r_interaction)},'reward_word_changes':reward_word_changes})
global_tv=sum((fraction(r['leaf_total_variation']) for r in contexts),F(0))/8
report={'schema':'hepta.f32-paired-saved-law-and-original-floor.v1','status':'COMPLETE_SAVED_DATA_ARITHMETIC',
        'checks':CHECKS,'check_count':len(CHECKS),'all_checks_passed':all(c['passed'] for c in CHECKS),
        'identities':IDENTITIES,'contexts':contexts,'global_joint_context_leaf_TV':rec(global_tv),
        'global_joint_context_leaf_TV_decimal':float(global_tv),
        'new_baseline_original_floor_violations':[r for r in all_floors if not r['new_floor_holds']],
        'original_floor_holds':sum(r['new_floor_holds'] for r in all_floors),'original_floor_total':32,
        'limits':['Pure saved-data observation; actual runner stopped before evaluating these floor rows.',
                  'Q32 expected reward is not entropic CE; the previously saved CE interval remains separate.',
                  'No attribution to a specific BLAS, SIMD, tanh, CPU or precision mode.',
                  'No model, codec scoring, DP, LP, exp/log, residual inverse or new candidate.']}
(OUT/'REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'checks':len(CHECKS),'all_passed':report['all_checks_passed'],
                 'global_joint_TV':rec(global_tv),'context_TV':[(r['video_id'],r['leaf_total_variation']) for r in contexts],
                 'new_original_floors_holds':report['original_floor_holds'],
                 'violations':[{'context':r['context'],'video_id':r['video_id'],'modality':r['modality'],
                                'margin':r['new_margin'],'display':r['decimal_display']}
                               for r in report['new_baseline_original_floor_violations']]},ensure_ascii=False))
