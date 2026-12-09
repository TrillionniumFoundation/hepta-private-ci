"""Post-hoc finite-data observability audit; no model, provider or random draws."""
import collections as co
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

SOURCE_CATALOG_SHA = '663f2e2ceebb9b2493684cc4a121f103bbc38c980f8ce7e8f062489f30052295'
HEADER = b'HEPTA-CATALOG-TYPED-v1\x00'
CASE_FIELDS = {'tokens','image','image_mask','audio','audio_mask','video','video_mask'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def typed(b):
    require(b.startswith(HEADER), 'typed bytes header')
    ptr = len(HEADER)

    def take(n):
        nonlocal ptr
        require(0 <= n <= len(b)-ptr, 'typed field overrun')
        pos, ptr = ptr, ptr+n
        return b[pos:ptr]

    def length():
        return struct.unpack('>Q', take(8))[0]

    fields = {}
    for _ in range(length()):
        meta = take(length())
        name, dtype, shape = json.loads(meta)
        value = take(length())
        require(name not in fields and dtype in ('<i8','<f8')
                and len(value) == 8 * math.prod(shape), 'unexpected or duplicate typed field')
        fields[name] = meta, value
    require(ptr == len(b) and set(fields) == CASE_FIELDS, 'typed trailing data or schema change')
    return fields


def metrics(groups, n):
    """Uniform complete-case prior, independent targets conditional on the representation."""
    collision = F(0); modal_mass = 0; ambiguous_mass = 0; mixture_classes = 0; entropy = 0.0
    hist = co.Counter()
    for counts in groups.values():
        m = sum(counts.values())
        hist[len(counts)] += 1
        collision += F(sum(k*k for k in counts.values()),m*n)
        modal_mass += max(counts.values())
        if len(counts)>1:
            mixture_classes += 1
            ambiguous_mass += m
        entropy += sum(-k/n * math.log2(k/m) for k in counts.values())
    accuracy = F(modal_mass,n)
    # For the supplemental exact-equality kernel only: ||delta_mode - p||^2.
    gap = 1-2*accuracy+collision
    require(0 <= gap and accuracy >= collision, 'impossible probability / proper score')
    return {'classes':len(groups),'ambiguous_classes':mixture_classes,
            'case_mass_in_ambiguous_classes':str(F(ambiguous_mass,n)),
            'distinct_targets_per_class_histogram':dict(sorted(hist.items())),
            'bayes_exact_match':str(accuracy),'independent_posterior_exact_match':str(collision),
            'conditional_entropy_bits':entropy,
            'delta_kernel_expected_MMD2_mode_vs_true':str(gap),
            'supplemental_delta_kernel_global_proper_q_excess':str(gap/6)}


def run(catalogfile):
    p=Path(catalogfile); catalog_raw=p.read_bytes(); require(sha(catalog_raw)==SOURCE_CATALOG_SHA,'source catalog mismatch')
    c=json.loads(catalog_raw); rows=c['cases']; n=len(rows)
    require([(row['source_id'],row['subset']) for row in rows] ==
            [(sid,mask) for sid in range(16) for mask in range(1,16)], 'original 240-case population')
    views=co.defaultdict(lambda: co.defaultdict(co.Counter)); full=co.defaultdict(list)
    targets={}; publics={}; bytes_read=0
    for i,row in enumerate(rows):
        require(row['case_index']==i and row['prior']=={'numerator':1,'denominator':240},'case mass')
        dirname=f'CASE-{i:04d}'
        def orig(name):
            rel=dirname+'/'+name; b=(p.parent/rel).read_bytes(); tag=c['files'][rel]
            require(tag['bytes']==len(b) and tag['sha256']==sha(b),'original file digest')
            return b
        b=orig('PUBLIC.typed.bin'); target=orig('TARGET.typed.bin'); bytes_read+=len(b)+len(target)
        public_id=sha(b); t=sha(target)
        require(row['public_id']==public_id and t==row['target_typed_sha256']
                and len(b)==row['public_typed_bytes'] and len(target)==row['target_typed_bytes'],'case identity')
        require(publics.setdefault(public_id,b)==b and targets.setdefault(t,target)==target,'ambiguous hash identity')
        full[public_id].append(i)
        fields=typed(b)
        def pick(names):
            return tuple(fields[name] for name in sorted(names))
        tok_meta,tok=fields['tokens']; require(json.loads(tok_meta)==['tokens','<i8',[1,3]],'token shape')
        bag=tuple(sorted(struct.unpack('<3q',tok)))
        obs={'no_input':(), 'three_sensor_masks_only':pick({'image_mask','audio_mask','video_mask'}),
             'ordered_text_only':pick({'tokens'}),'bag_of_tokens_only':bag,
             'image_plus_its_mask':pick({'image','image_mask'}),
             'audio_plus_its_mask':pick({'audio','audio_mask'}),
             'video_plus_its_mask':pick({'video','video_mask'}),
             'all_nontext':pick(CASE_FIELDS-{'tokens'}),
             'all_with_bag_of_tokens':(bag,pick(CASE_FIELDS-{'tokens'})), 'full_typed_public':b}
        for name,key in obs.items():
            views[name][key][t]+=1
    require(len(full)==len(c['classes']), 'public class population')
    for group in c['classes']:
        members=full[group['public_id']]
        require(group['case_indices']==members,'class membership')
        bytarget=co.defaultdict(list)
        for idx in members: bytarget[rows[idx]['target_typed_sha256']].append(idx)
        law={x['target_typed_sha256']:x for x in group['distinct_target_law']}
        require(set(bytarget)==set(law),'target support')
        for tid,inds in bytarget.items():
            r=law[tid]['posterior_mass']
            require(law[tid]['case_indices']==inds and F(r['numerator'],r['denominator'])==F(len(inds),len(members)),
                    'posterior mass')
    summaries={name:metrics(group,n) for name,group in views.items()}
    for coarse in summaries.values():
        require(F(coarse['bayes_exact_match'])<=F(summaries['full_typed_public']['bayes_exact_match']),
                'loss of information increased population MAP ceiling')
    return {'schema':'hepta.finite-catalog.original-public-observability.posthoc.v1',
            'input_catalog_sha256':SOURCE_CATALOG_SHA,'analysis_source_sha256':sha(Path(__file__).read_bytes()),
            'population':'original task 00 QUALIFICATION only, uniform 16 sources x 15 subsets; post hoc',
            'complete_cases':n,'original_typed_files_verified':2*n,'original_typed_bytes_verified':bytes_read,
            'unique_exact_target_identities':len(targets),'views':summaries,
            'notes':['Exact match is on the complete original target byte identity, not media quality.',
            'Views are explicit data representations, not outputs of the learned encoder.',
            'Delta kernel is a supplemental algebraic diagnostic, not the registered multimedia kernel.',
            'Conditional entropy is float64 descriptive; all probability and excess terms are exact fractions.',
            'All views depend only on public fields; target identities are only used for post-hoc scoring.'],
            'neural_calls':0,'random_draws':0,'optimizer_updates':0,'provider_submissions':0}


if __name__=='__main__':
    result=run(sys.argv[1]); data=json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n'
    with Path(sys.argv[2]).open('x',encoding='utf-8') as out:
        out.write(data)
    print(json.dumps({'result_sha256':sha(data.encode()),'result_bytes':len(data.encode()),
                      'complete_cases':result['complete_cases'],'views':len(result['views'])}))
