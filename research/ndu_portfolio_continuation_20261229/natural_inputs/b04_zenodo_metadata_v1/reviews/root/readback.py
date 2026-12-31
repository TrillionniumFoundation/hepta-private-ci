"""Independent literal metadata readback; no auditor import, media or model."""
import io,json,hashlib,zipfile,zlib
from collections import Counter,defaultdict
from pathlib import Path
from itertools import combinations
B=Path('/workspace/scratch/ca8ebade3ce1/natural_persistent/b04_zenodo_metadata_audit_v1')
Z=Path('/workspace/shared/b04_zenodo_metadata_acquisition_v1/lombardgrid_json.zip')
S={'train':('s2','s3','s6','s7'),'dev':('s4','s8'),'test':('s5','s10')}
checks=[]
def test(n,c):
 checks.append({'name':n,'passed':bool(c)})
 assert c,n
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(n):return json.loads((B/n).read_bytes())
manifest=load('MANIFEST_V1.json')
test('manifest',ident((B/'MANIFEST_V1.json').read_bytes())=={'bytes':4541,'sha256':'84151f6bbd198ed7389c27616fe24c929bf0d4df983957a1b12526b909c1435c'})
for f in manifest['files']:test('file:'+f['relative_path'],ident((B/f['relative_path']).read_bytes())=={k:f[k] for k in ('bytes','sha256')})
raw=Z.read_bytes()
test('archive',ident(raw)=={'bytes':64938,'sha256':'1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6'})
byref={};members={}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 for s in sum(S.values(),()):
  name='lombardgrid/json/'+s+'.json';body=z.read(name);info=z.getinfo(name)
  test('crc:'+s,zlib.crc32(body)&0xffffffff==info.CRC)
  rows=json.loads(body);test('rows:'+s,len(rows)==100 and all(r['SPKR']==s for r in rows))
  members[name]=ident(body)
  for i,r in enumerate(rows):byref[(name,i)]=r
stats=load('results/METADATA_STATISTICS_V1.json');pairs=load('results/PAIR_INDEX_V1.json')['pairs']
for row in load('results/SOURCE_IDENTITIES_V1.json')['selected_members']:
 test('member:'+row['speaker'],members[row['name']]=={k:row[k] for k in ('bytes','sha256')})
allrows=list(byref.values())
groups=[('all',allrows,stats['field_statistics'])]
for s,v in stats['by_speaker'].items():groups.append((s,[r for r in allrows if r['SPKR']==s],v['field_statistics']))
for n,ss in S.items():groups.append((n,[r for r in allrows if r['SPKR'] in ss],stats['by_split'][n]['field_statistics']))
for name,rows,fs in groups:
 for k,x in fs.items():
  actual=Counter(r[k] for r in rows)
  test('frequency:'+name+':'+k,dict(actual)=={v['raw_value']:v['count'] for v in x['literal_frequencies']} and len(actual)==len(x['literal_frequencies']))
seen=set()
for p in pairs:
 actual=[]
 for ref in p['rows']:
  key=(ref['speaker_file'],ref['row_index_zero_based']);test('unique_ref:'+str(key),key not in seen);seen.add(key)
  r=byref[key];actual.append(r)
  test('pair_ref:'+str(key),all(r[k]==v for k,v in p['key'].items()) and all(r[k]==v for k,v in ref['take_key'].items()) and all(r[k]==ref[k] for k in ('COND','STATUS','TRANSCRIPTION')))
 counts=dict(Counter(r['COND'] for r in actual));exact=counts=={'p':1,'l':1}
 test('pair_condition:'+str(p['key']),p['condition_counts']==counts and p['exact_one_plain_one_lombard']==exact)
 if exact:
  test('pair_flags:'+str(p['key']),p['both_CORRECT']==all(r['STATUS']=='CORRECT' for r in actual) and p['raw_transcription_equal']==(len({r['TRANSCRIPTION'] for r in actual})==1) and p['both_transcriptions_literal_dash']==all(r['TRANSCRIPTION']=='-' for r in actual))
test('all800refs',seen==set(byref))

g=defaultdict(list)
for r in allrows:g[(r['SPKR'],r['UTTERANCE'])].append(r)
test('401_complete_groups',len(pairs)==len(g)==401 and {(p['key']['SPKR'],p['key']['UTTERANCE']) for p in pairs}==set(g))
test('399_pairs',sum(p['exact_one_plain_one_lombard'] for p in pairs)==stats['pair_summary']['exact_p_l_pairs']==399)
test('382_correct_pairs',sum(p.get('both_CORRECT',False) for p in pairs)==stats['pair_summary']['both_CORRECT_pairs']==382)
test('781_19',Counter(r['STATUS'] for r in allrows)==Counter({'CORRECT':781,'WRONG':19}))
test('400_400',Counter(r['COND'] for r in allrows)==Counter({'p':400,'l':400}))
test('exceptional_originals',{(r['speaker_file'],r['row_index_zero_based']):r['raw'] for r in stats['exceptional_records_unchanged']}=={k:r for k,r in byref.items() if r['STATUS']!='CORRECT' or r['TRANSCRIPTION']!='-'})
def sets(rows):
 u={r['UTTERANCE'] for r in rows};t={r['TRANSCRIPTION'] for r in rows};n=t-{'-'}
 return {'UTTERANCE':u,'TRANSCRIPTION_raw':t,'TRANSCRIPTION_literal_not_dash':n,'all_annotated_literal_strings_without_dash':u|n}
for kind,mapping in [('split',{n:[r for r in allrows if r['SPKR'] in ss] for n,ss in S.items()}),('speaker',{s:[r for r in allrows if r['SPKR']==s] for s in sum(S.values(),())})]:
 comparisons=stats[kind+'_intersections']
 test(kind+'_complete_comparisons',len(comparisons)==len(list(combinations(mapping,2))) and {frozenset((x['left'],x['right'])) for x in comparisons}=={frozenset(p) for p in combinations(mapping,2)})
 for x in comparisons:
  a,b=sets(mapping[x['left']]),sets(mapping[x['right']])
  test(kind+':same:'+x['left']+':'+x['right'],x['same_field_intersections']=={k:sorted(a[k]&b[k]) for k in a})
  test(kind+':cross:'+x['left']+':'+x['right'],x['cross_field_intersections']=={'left_UTTERANCE_right_TRANSCRIPTION_literal_not_dash':sorted(a['UTTERANCE']&b['TRANSCRIPTION_literal_not_dash']),'left_TRANSCRIPTION_literal_not_dash_right_UTTERANCE':sorted(a['TRANSCRIPTION_literal_not_dash']&b['UTTERANCE'])})
for x in stats['key_audits']:
 actual=len({tuple(r[k] for k in x['fields']) for r in allrows})
 test('unique_key:'+str(x['fields']),actual==x['distinct_keys']==800 and x['duplicate_groups']==x['duplicate_extra_rows']==0 and x['duplicates']==[])
test('archive_after',Z.read_bytes()==raw)
report={'schema':'hepta.b04.root-independent-literal-metadata-review.v1','status':'PASS_SELECTED_METADATA_ONLY','reviewer':'root',
 'original_archive':ident(raw),'author_manifest':ident((B/'MANIFEST_V1.json').read_bytes()),
 'source_full_read':{'path':'audit_metadata.py','bytes':14552,'sha256':'f4a75351d7dd4b9fa8e9309e07133f6cbad31ce7be2b8cd02e5ead1b2c98c529','lines':296},
 'report_full_read':{'path':'REPORT_V1_ZH.md','bytes':14251,'sha256':'54053037c84ecd7311cc1f2f3f750adbfac86a88a90b7d179c444c43025f350b','lines':193},
 'checks':checks,'checks_count':len(checks),'selected_members_read':8,'records':800,'prompt_groups':401,'exact_pairs':399,
 'source_provenance':'Earlier ROOT full ZIP parse of all 54 members is separate; this independent peer read the selected 8 again.',
 'metadata_only':True,'auditor_imports':0,'media_reads':0,'model_calls':0,'scientific_calls':0,
 'limitations':['Literal annotation counts and links only; no sentence expansion or substitution.','No media filename, timestamps, alignment unit, sync, learned encoder, calibration or NDU improvement established.','Source code and original frozen report reviewed; author source not rerun.']}
out=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
p=Path(__file__).with_name('ROOT_METADATA_REVIEW_V1.json')
with p.open('xb') as f:f.write(out)
test('own_report_readback',p.read_bytes()==out)
print(json.dumps({'path':str(p),**ident(out),'checks':report['checks_count'],'status':report['status']}))
