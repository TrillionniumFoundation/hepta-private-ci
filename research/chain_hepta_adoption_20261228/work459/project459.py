"""Read just prior numerical receipts and reconstruct the four fixed controls."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import base64
import json
import struct
import zlib

ROOT=Path(__file__).resolve().parent.parent
PINS={'work453/control442.b64':'138f02068c6a4f8b3237fd6f1b0b4b06984bf3a2a03a60b0d150b6e404bb0b9a',
      'work454/gru454.b64':'4b2b0fae0acbc43ccd6990edbde0da51a6552c28fd65dc1485d94331ac30242a',
      'work456/matrix456.b64':'c36abd0880f3669f61df46d15c0d905b40814af977fbab00df18c9545e5bed67'}

def need(condition,label):
    if not condition:
        raise ValueError(label)

def read(path):
    raw=(ROOT/path).read_bytes()
    need(sha256(raw).hexdigest()==PINS[path],path)
    result=json.loads(zlib.decompress(base64.b64decode(raw.strip(),validate=True)))
    need(result['stage']=='complete',path)
    return result

def project():
    h,g,m=map(read,PINS)
    need(h['book']==m['book']==g['source'],'same source')
    need(h['chapters']==m['chapters']==sha256(b''.join(bytes.fromhex(x) for x in g['chapters'])).hexdigest(),'same cuts')
    need(h['seed']==2931 and m['runs'][0]['seed']==2931 and m['runs'][0]['milli']==10,'grid')
    need([v['spec'] for v in g['runs']]==[[2931,32,400,100,i] for i in [3,10]],'GRU grid')
    windows=h['windows']
    need(m['runs'][0]['windows']==windows and all(q['visits']==windows['exposure'] for q in g['runs']),'accesses')
    need(sum(windows['exposure'])==104061 and sum(j*n for j,n in enumerate(windows['exposure']))==204800,'training visits')
    prior=[]
    for row,ref in [(h,453),(g['runs'][0],454),(m['runs'][0],456),(g['runs'][1],454)]:
        if ref==454:
            name='gru'
            initial,final=row['prefix'],row['fingerprint']
            val=row['validation']
            starts=row['starts']
            milli=row['spec'][-1]
            groups=row['test']['groups']
            test=row['test']['nll']
            need(row['test']['n']==23638,'test count')
        else:
            name='hcsn'
            initial,final=row['initial'],row['final']
            need(all(r[1:3]==[26149,410] for r in row['validation']),'validation targets')
            val=[[j,v] for j,_,_,v in row['validation']]
            starts=row['windows']['starts']
            milli=3 if ref==453 else 10
            groups=row['test_groups'] if ref==453 else struct.unpack('>48f',base64.b64decode(row['sums_f32be'],validate=True))
            test=row['test'][-1]
            need(row['test'][1:3]==[23638,370],'test count')
        need(len(groups)==48 and float(sum(map(F,groups))/23638)==test,'test from 48 stored sums')
        need(starts==windows['starts'] and min(val,key=lambda r:(r[1],r[0]))[0]==row['selected'],'validation and order')
        prior.append(dict(name=name,milli=milli,seed=2931,initial=initial,final=final,validation=val,starts=starts,
            parameters=row['parameters'],selected=row['selected'],test=test,ref=ref))
    return dict(files=PINS,book=h['book'],samples_per_arm=windows['n'],distinct_starts_per_arm=windows['distinct'],
        distinct_targets_per_arm=sum(windows['exposure'][1:]),ordered_location_sha256=windows['locations'],prior=prior)

if __name__=='__main__':
    print(json.dumps(project(),sort_keys=True,indent=2))
