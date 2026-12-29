"""Archived four-cell counts, provenance overlap and paired transitions. Not a forecasting tool."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256,sha1
import json
from pathlib import Path
import runpy

HERE=Path(__file__).resolve().parent
PIN='defde32284afb2afe6a71020270ce76fcb480b8fbfb062ef7ace476ff841534e'
ORDER=['11','10','01','00']


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def read():
    b=(HERE/'sample.json').read_bytes()
    need(sha256(b).hexdigest()==PIN,'sample')
    return json.loads(b)


def bounds(sizes):
    """All integer possibilities for the count both-correct when only within-group marginals survive."""
    n=a=b=low=high=0
    for count,x,y in sizes:
        need(0<=x<=count and 0<=y<=count,'marginals')
        low+=max(0,x+y-count)
        high+=min(x,y)
        n+=count
        a+=x
        b+=y
    return dict(both=[low,high],left_only=[a-high,a-low],right_only=[b-high,b-low],
                neither=[n-a-b+low,n-a-b+high],discordant=[a+b-2*high,a+b-2*low])


def tab(bits):
    counts=Counter(bits)
    need(not set(counts)-set(ORDER),'bits')
    four=[counts[k] for k in ORDER]
    return dict(n=sum(four),left=four[0]+four[1],right=four[0]+four[2],cells=four)


def pairs(p,left,right):
    i,j=[p['arms'].index(key) for key in (left,right)]
    return [row[1][i]+row[1][j] for row in p['rows']]


def grouped(bit_pairs,groups):
    parts=defaultdict(list)
    for x,g in zip(bit_pairs,groups,strict=True):
        parts[g].append(x)
    sizes=[]
    for lst in parts.values():
        h=tab(lst)
        sizes.append((h['n'],h['left'],h['right']))
    spec=tab(bit_pairs)
    limits=bounds(sizes)
    need(limits['both'][0]<=spec['cells'][0]<=limits['both'][1],'paired boundary')
    return dict(groups=len(sizes),singletons=sum(n==1 for n,x,y in sizes),
                rows_in_non_singleton_groups=sum(n for n,x,y in sizes if n>1),
                order_sensitive_groups=sum(max(0,x+y-n)<min(x,y) for n,x,y in sizes),
                if_only_group_totals_known=limits)


def flow(a,b):
    observed=Counter(zip(a,b,strict=True))
    transitions=[[observed[x,y] for y in ORDER] for x in ORDER]
    need(list(map(sum,transitions))==tab(a)['cells'] and list(map(sum,zip(*transitions)))==tab(b)['cells'],'flow')
    out={}
    for j,k in enumerate(('quadratic','lexical')):
        states=tab([x[j]+y[j] for x,y in zip(a,b,strict=True)])
        out[k]=dict(retained_right=states['cells'][0],lost=states['cells'][1],
                    gained=states['cells'][2],still_wrong=states['cells'][3])
    return dict(by_arm=out,from_rows_to_columns=transitions)


def verify_later(p,folder):
    """Optional for custodians of the two pinned originals. No queries are reconstructed."""
    def original(name):
        spec=p['original_pins']['phase_63_test_sources/'+name]
        b=(folder/name).read_bytes()
        need(len(b)==spec['bytes'] and sha256(b).hexdigest()==spec['sha256']
             and sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==spec['blob'],'origin '+name)
        return json.loads(b)
    truth=original('truth.json')
    forecast=original('forecast.json')
    need(forecast['queries']==p['query_set_digest'] and forecast['metadata']==p['filters_reported']
         and (forecast['primary'],forecast['reference'])==('quadratic3','lexical3'),'forecast identity')
    pred=forecast['predictions']
    need(len(truth)==546 and len(pred)==20 and all(len(x)==546 and set(x)<=set(range(3)) for x in pred.values()),
         'original predictions')
    files={key:k for k,key in enumerate(sorted(set(h for h,y in truth)))}
    need(len(files)==85,'files')
    rows=[[files[h],''.join(str(int(pred[arm][i]==label)) for arm in p['arms'])]
          for i,(h,label) in enumerate(truth)]
    need(rows==p['rows'],'all six columns')
    return len(rows)


def summarize(d):
    need(d['eligibility']=='HISTORICAL_ONLY' and not d['latest_independent_streams_observed'],'scope')
    early=d['first']
    data=early['rows']
    first=pairs(early,'original','expert1')
    need(len(set(r[2] for r in data))==190 and tab(first)['cells']==[118,1,7,64],'earlier')
    hits={}
    for j,key in enumerate(early['window_order']):
        hit={}
        for b,name in enumerate(early['bits']):
            if name not in early['common_unique'][key]:
                hit[name]=None
                continue
            rows=[i for i,r in enumerate(data) if r[3][j] & (1<<b)]
            hit[name]=dict(distinct=early['common_unique'][key][name],rows=len(rows))
        hits[key]=hit
    select=lambda flags:tab([pair for row,pair in zip(data,first,strict=True) if flags(row)])
    diagnostic=dict(
        file_reappears_in_edited_or_archive=select(lambda row:any(row[3][j]&1 for j in [4,6])),
        vector_or_count_match_training=select(lambda row:row[3][0]&24),
        vector_or_count_match_training_or_calibration=select(lambda row:any(v&24 for v in row[3][:2])),
        any_known_lexical_bag_or_vector_match_another_panel_or_internal=select(lambda row:
            any(v&24 for v in row[3]) or row[4]>1),
        repeated_count_bag_within_consumer=select(lambda row:row[4]>1))
    histogram=Counter(row[4] for row in data)
    need(all(v%k==0 for k,v in histogram.items()),'bag multiplicities')
    need(early['window_order']==['train','calibration','evaluation_a','evaluation_b','changed_file','new_file','archive81']
         and early['bits']==['path_sha256','blob','text_sha256','legacy_sha256','bag'],'overlap order')
    late=d['later']
    series=[pairs(late,'quadratic'+str(i),'lexical'+str(i)) for i in (1,2,3)]
    last=series[-1]
    groups=[r[0] for r in late['rows']]
    need(tab(last)['cells']==[406,16,23,101] and len(set(groups))==85,'later')
    need(late['filters_reported']['distinct']-late['filters_reported']['previous']
       -late['filters_reported']['cross_file']==len(last),'reported filters')
    return dict(review='HOLD',action='NO_UPDATE',production=False,model_execution=False,cell_order=ORDER,
        previous_commit_floor=len(d['already_observed_commits']),
        consumer=dict(comparison='original/expert1',recorded=tab(first),unique=early['unique_by_key'],
            calibrated_expert2=tab(pairs(early,'original','expert2')),count_bag_sizes={k:v//k for k,v in histogram.items()},
            overlap=hits,overlapping_subsets_not_exclusions=diagnostic,
            file=grouped(first,[r[0] for r in data])),
        code_test=dict(comparison='quadratic/lexical',alignment='archived_positions_only',
            raw_truth_forecast_rehashed_here=False,matched_identity_across_panels_unknown=True,
            filters_reported=late['filters_reported'],by_generation=list(map(tab,series)),
            file=grouped(last,groups),crate=grouped(last,[late['groups'][g][0] for g in groups]),
            by_position_1_to_2=flow(*series[:2]),by_position_2_to_3=flow(*series[1:]),
            by_position_1_to_3=flow(series[0],series[2]),
            all_three_both_wrong_at_same_position=sum(x==('00',)*3 for x in zip(*series))),
        independent_new_batches=0)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,help='also read original archived stage2 and stage4 files and phase 127 projection')
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--phase63',type=Path,help='custodian copy with forecast.json and truth.json')
    args=ap.parse_args()
    d=read()
    if args.root:
        need(runpy.run_path(str(HERE/'project.py'))['get'](args.root)==d,'local source projection')
    if args.phase63:
        import sys
        print('frozen phase63 original rows verified:',verify_later(d['later'],args.phase63),file=sys.stderr)
    out=json.dumps(summarize(d),sort_keys=True,indent=2)+'\n'
    if args.check:
        need((HERE/'results.json').read_text()==out,'result')
        print('OK historical only / HOLD / NO_UPDATE')
    else:
        print(out,end='')
