"""Check non-overlapping historical coverage, per-batch membership and encoded receipts."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from base64 import b64encode,b64decode
import argparse,struct,zlib,json
ROOT=Path(__file__).resolve().parent
LEDGER='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a'
FIELDS=['affirmative_bool','negative_bool','nonzero_exit','metric_key','zero_step_field','positive_step_field','parameter_digest','failure_bool','prior_or_derivative_true']
KIND=['scalar','object','array','json_lines','parse_error_or_empty','non_utf8']
CELL=struct.Struct('<HIBIH')
def need(ok,msg):
    if not ok:raise ValueError(msg)
def compressed(b):return b64encode(zlib.compress(b,9)).decode()
def unpack(t,limit):
    z=zlib.decompressobj()
    b=z.decompress(b64decode(t,validate=True),limit+1)
    need(z.eof and not z.unused_data and not z.unconsumed_tail and len(b)<=limit,'compressed evidence')
    return b
def sha(b):return sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def put(name,b):
    with name.open('xb') as f:f.write(b)
def bits(v):return sum(1<<(i-1) for i in v)
def report(rows):
    flags=Counter()
    for n,key in enumerate(FIELDS):
        flags[key]=sum(bool(r[4]&(1<<n))for r in rows)
    return dict(total=len(rows),bytes=sum(r[1] for r in rows),formats=dict(Counter(KIND[r[2]]for r in rows)),lines=sum(r[3]for r in rows if r[2]==3),markers=dict(flags))
def read_ledger(path):
    need(sha(path.read_bytes())==LEDGER,'ledger identity')
    table={}
    all_ids=set()
    known=set()
    for line in path.open('rb'):
        b,c,g,i,s,p,t=json.loads(line)
        need(b not in all_ids,'duplicate id')
        all_ids.add(b)
        if s!='unverified':known.add(b)
        if g in ('P','R'):
            need((g,i) not in table,'duplicate rank')
            table[g,i]=(b,p,s,c)
    need(len(all_ids)==44762 and len(known)==22184,'anchor')
    return table,known
def rowcheck(i,n,k,num,flag):
    need(1<=i<=18137 and 0<=n<=2625000 and 0<=k<len(KIND) and 0<=num<=max(1,n) and 0<=flag<512,'invalid row')
def reconstruct(batches,ledger,root):
    db,known=read_ledger(ledger)
    num=json.loads((root/'history_numeric109.json').read_bytes())
    payloads={int(i):(b,n) for i,(b,n) in num['payload_rank_to_git_oid_and_bytes'].items()}
    ids=set()
    for i,(b,n) in payloads.items():
        need(db['P',i][0]==b and db['P',i][2]=='unverified' and b not in ids,'payload overlap')
        ids.add(b)
    need(len(ids)==109 and sum(n for b,n in payloads.values())==23922561,'payload total')
    earlier_machine=sum(g=='R' and r[2]!='unverified' for (g,i),r in db.items())
    prior_bins=sum(g=='P' and r[2]!='unverified' for (g,i),r in db.items())
    need(earlier_machine==7962 and prior_bins==657,'prior coverage')
    seen=set()
    audit=[]
    whole=[]
    replay=[]
    for name,rows in batches:
        need(1<=len(rows)<=200,'batch length')
        records=bytearray()
        rankset=set()
        binding=sha256()
        for r in rows:
            rowcheck(*r)
            i=r[0]
            b,p,state,kind=db['R',i]
            need(i not in seen and state=='unverified' and b not in ids and kind=='machine_records','membership')
            seen.add(i);rankset.add(i);ids.add(b)
            records.extend(CELL.pack(*r))
            binding.update(bytes.fromhex(b)+CELL.pack(*r))
            replay.append([i,b,p.endswith('.jsonl')])
        # Per-batch dual commitment. Rank 1 is the low bit of byte zero.
        bitmap=bits(rankset).to_bytes((18137+7)//8,'little')
        audit.append(dict(batch=name,summary=report(rows),rank_bits=compressed(bitmap),records=compressed(records),git_binding=binding.hexdigest()))
        whole.extend(rows)
    need(not ids&known and len(ids)==len(seen)+109,'overlap')
    need(len(batches[0][1])==71 and len(num['priority_objects'])==9,'initial spread')
    remain=Counter()
    for (g,i),(b,p,state,c) in db.items():
        if state=='unverified' and b not in ids:remain[c]+=1
    return dict(version=1,ledger=LEDGER,scan=sha((root/'history_receipt.mjs').read_bytes()),audit=sha((root/'history_batches.py').read_bytes()),payload_manifest=sha((root/'history_numeric109.json').read_bytes()),
        method='Content identities, UTF-8, native JSON.parse, top-level flags. Duplicate JSON keys not rejected by this parser. No training or execution of inspected code.',
        packed_cell='little endian uint16 rank, uint32 bytes, uint8 kind, uint32 parsed units, uint16 marker bits',
        kinds=KIND,markers=FIELDS,baseline=22184,priority_count=80,machine=report(whole),new_payloads=len(payloads),new_payload_bytes=sum(n for b,n in payloads.values()),covered=len(known|ids),remaining=44762-len(known|ids),machine_remaining=18137-earlier_machine-len(seen),payload_remaining=10603-prior_bins-len(payloads),
        remaining_ranked_categories=dict(remain),new_machine_bits=hex(bits(seen))[2:],new_payload_bits=hex(bits(payloads))[2:],batches=audit),replay,whole
def expand(doc):
    rows=[]
    for rec in doc['batches']:
        raw=unpack(rec['records'],CELL.size*200)
        vals=[list(r)for r in CELL.iter_unpack(raw)]
        need(int.from_bytes(unpack(rec['rank_bits'],(18137+7)//8),'little')==bits(r[0] for r in vals),'batch bitmap')
        rows.append([rec['batch'],vals])
    return rows
def main(args):
    src=json.loads(args.source.read_bytes())
    schedule=src if args.build else expand(src)
    doc,replay,whole=reconstruct(schedule,args.ledger,args.root)
    if args.build:
        need(args.output is not None,'output')
        put(args.output,canon(doc)+b'\n')
    else:
        # Compression-library versions may choose different representations.
        for target in (src,doc):
            for rec in target['batches']:
                rec.pop('records');rec.pop('rank_bits')
        need(doc==src,'replay discrepancy')
    if args.map:put(args.map,canon(replay))
    if args.fresh:
        records=json.loads(args.fresh.read_bytes())
        need(records==whole,'raw replay mismatch')
    print(json.dumps({k:v for k,v in doc.items() if k in ('machine','new_payloads','covered','remaining','machine_remaining','payload_remaining')},sort_keys=True))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path)
    p.add_argument('source',type=Path)
    p.add_argument('--root',type=Path,default=ROOT)
    p.add_argument('--build',action='store_true')
    for key in ('output','map','fresh'):p.add_argument('--'+key,type=Path)
    main(p.parse_args())
