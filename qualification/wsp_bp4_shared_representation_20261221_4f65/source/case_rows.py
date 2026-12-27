"""Decode saved same-call BP4 hidden rows and saved reference Q targets."""
from fractions import Fraction as F
import gzip,json,math,struct
from value_io import need,checked_file
from ranges import LAWS,ACTIONS
HROW=struct.Struct('<48d')
def consume(rec,raw,pair,out,counts,budget):
 n=rec['states'];ordinal=rec['ordinal']
 need(len(raw['states'])==len(raw['masks'])==n and raw['root']==rec['root'],'same original states')
 h=gzip.decompress(checked_file(rec['H48']))
 need(len(h)==n*384,'whole same-call H48 rows');counts['uncompressed_hidden_bytes']+=len(h)
 tables=[]
 for law in LAWS:
  q=json.loads(gzip.decompress(checked_file(rec['reference_Q'][law])))
  counts['saved_Q_table_JSON_parses']+=1
  need(q['case_id']==rec['case_id'] and q['law']==law and q['reference']=='saved BP4 fixed policy'
   and len(q['Q'])==n,'same-law saved reference targets')
  counts['saved_Q_table_rows']+=n;tables.append(q['Q'])
 hids=[];tids=[]
 for i in range(n):
  if i%128==0:budget()
  row=h[i*384:(i+1)*384];words=HROW.unpack(row)
  need(all(math.isfinite(x) and -1<=x<=1 for x in words),'bounded finite saved tanh inputs')
  counts['saved_H48_rows']+=1;counts['hidden_F64_values_checked']+=48
  tick=raw['states'][i]['tick'];mask=raw['masks'][i]
  need(len(mask)==6 and all(type(x) is bool for x in mask),'original legal mask')
  gid,tid=pair.assign(row,tick);hids.append(gid);tids.append(tid);counts['state_partition_assignments']+=2
  for li,law in enumerate(LAWS):
   need(len(tables[li][i])==6,'six saved target entries')
   for ai,a in enumerate(ACTIONS):
    value=tables[li][i][a];need((value is None)==(not mask[a]),'target legal-mask correspondence')
    counts['mask_Q_None_checks']+=1
    if value is None:continue
    need(type(value) is str,'canonical saved Fraction string');v=F(value)
    counts['legal_nonSTOP_Q_Fraction_decodes']+=1;where=[ordinal,i,tick,law]
    pair.h_groups[gid].add_target(li*5+ai,v,where)
    pair.tick_groups[tid].add_target(li*5+ai,v,where);counts['interval_updates']+=2
 prefix='members/%03d_%s/'%(ordinal,rec['case_id'])
 for name,ids in [('H48_exact_words',hids),('H48_exact_words_and_tick',tids)]:
  out.save(prefix+name+'.u32le',struct.pack('<%dI'%n,*ids));counts['mapping_files']+=1
