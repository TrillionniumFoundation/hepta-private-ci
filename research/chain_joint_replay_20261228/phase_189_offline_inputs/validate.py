"""Offline validation of three read-only observations. No network or remote writes."""
from pathlib import Path
import sys,re,hashlib,base64,zlib,json,collections
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from capacity import check,sha,summarize
import compare
compare.check=check
def read(k):return (D/k).read_bytes()
def load(k):return json.loads(read(k+'.json'))
def shape(q):
    return type(q['count'])is int and q['count']>=0 and re.fullmatch('[0-9a-f]{64}',q['digest'])is not None
def bare(row):return {k:row[k]for k in ('count','digest')}
def envelope(letter,stage,host,previous=None):
    name=host+'-s159scope883cache'+letter
    body=load(name+'-succeeded')
    check(body['host']==host and body['tag']=='s159scope883cache'+letter and body['exit']==0 and body['state']=='succeeded','successful receipt')
    label,digest,token=body['output'].split()
    raw=read(letter+'.json')
    check(label==stage and sha(raw)==digest and zlib.decompress(base64.b64decode(token,validate=True))==raw,'native record')
    source=read('harness.txt')+read('capacity.py')
    if letter=='A':source+=b"\nemit('CAPACITY',old(base))\n"
    else:
        h,encoded=previous
        source+=read('compare.py')+("\nraw=zlib.decompress(base64.b64decode('"+encoded+"'))\ncheck(sha(raw)=='"+h+"','transport')\nrecord=json.loads(raw)\n").encode()
        source+=b"emit('REQUIREMENTS',compare(base,record))\n" if letter=='B' else read('confirm.py')
    check(sha(source)==load('directed')[name],'observed program')
    return digest,token
def group(g):
    check(all(shape(g[k])for k in ['matched','missing','wanted']),'result shape')
    nwant=g['wanted']['count'];hits=g['matched']['count'];gaps=g['missing']['count']
    check(hits+gaps==nwant and g['wanted_bytes']>=g['missing_bytes']>=0,'disjoint totals')
    if not gaps:check(g['wanted']==g['matched']and not g['missing_bytes'],'full')
    if not hits:check(g['wanted']==g['missing']and g['wanted_bytes']==g['missing_bytes'],'empty')
    return dict(wanted=nwant,matched=hits,missing=gaps,missing_bytes=g['missing_bytes'],wanted_bytes=g['wanted_bytes'])
def validate():
    check(sha(read('ready.json'))=='70febdf06a522c59dcaae426eab993a419bec1f281207bd07bc91e97b4815ab3','stage binding')
    check(sha(read('common.py'))=='89a72f149c100e5adf44470f2b73d76922eea05023422a25812fd458d275cf74','staging utilities')
    x=envelope('A','CAPACITY','desktop')
    y=envelope('B','REQUIREMENTS','rog',x)
    envelope('C','CONFIRM','desktop',y)
    a,b,c=(load(k)for k in 'ABC')
    seed=load('ready')['inputs']
    check(a['index']==b['old_index']==c['old_index'],'prior source')
    check(a['entries']==22106 and b['snapshot']['rows']==seed['source_files']==22708,'index count')
    check(b['snapshot']['root']==c['candidate']==seed['source_tree']=='15075b208bc4e39fe034aced83775f62954987c5','staged tree')
    check(b['candidate_artifacts_proven']is False and b['no_git_mirror_or_install_count'],'scope')
    check(a['utc'][0]<=a['utc'][1]<=b['snapshot']['start']<=b['snapshot']['end']<=c['start']<=c['end'],'observation clock order')
    total={}
    for old,new,full,confirmed in [('identities','source','desktop_source','confirmed_ids'),('archive','archives','desktop_media','confirmed_media')]:
        record=a[old];all_prefixes=compare.decode(record);match=b[new];skip=match['skip_desktop'];excluded=compare.decode(skip)
        check(shape(record) and bare(record)==b[full]and excluded<=all_prefixes,'observed desktop inventory')
        check(summarize(excluded)==bare(skip)and len(all_prefixes-excluded)==match['matched']['count'],'same prefix counts')
        check(c[confirmed]==match['matched'],'full ID set digest')
        total[new]=group(match)
    coverage={k:group(v)for k,v in b['by_kind'].items()}
    check(coverage['cargo_lock']['wanted']==seed['cargo_registry_crates']==1310,'lock coverage')
    check(coverage['fixed_dist']['wanted']==len(seed['dist98'])and coverage['bazel']['wanted']==1,'tool and media')
    check(sum(v['missing']for v in coverage.values())>=total['archives']['missing']>=max(v['missing']for v in coverage.values()),'overlap')
    check(sum(v['missing_bytes']for v in coverage.values())>=total['archives']['missing_bytes']>=max(v['missing_bytes']for v in coverage.values()),'overlapping bytes')
    return dict(utc=[a['utc'][0],c['end']],old_entries=a['entries'],wanted_entries=seed['source_files'],tree=c['candidate'],
        old_sha256_cache_count=a['verified_cache'],old_dist_file_count=a['verified_dist'],old_physical_media_bytes=a['total'],
        scoped_observations=total,category_counts_may_overlap=coverage,joint_distinct_within_categories_missing_bytes=sum(x['missing_bytes'] for x in total.values()),
        historical_index_only=True,candidate_tracked_copy_bytes_verified=True,all_mirrors_verified=False,raw_media_transfer_attempted=False,secondary_build=False,production_activation=False)
if __name__=='__main__':
    report=validate()
    if (D/'report.json').exists():check(report==load('report'),'saved result')
    print(json.dumps(report,sort_keys=True,indent=1))
