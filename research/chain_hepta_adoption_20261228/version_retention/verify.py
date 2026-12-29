"""Reconcile P323 against independent pre-run P316/P318/P319 identities. Python 3.12."""
from pathlib import Path
from hashlib import sha256
from argparse import ArgumentParser
import json

HASHES={
    'driver':'22d79c3d2721c01d655f09430cf82b74ef2c8cb0dbc6b34c7c075f52564c1f79',
    'plan':'8e057cfe71c0430e2b1e1f435ae74a74436302d1c329a54152708b1879d0f7bf',
    'handoff':'3fa1b1b506010e0d6aa17f529981f627cd5db7ecd44b3fcefe050dd2e5151cdb',
    'swap':'bece3dc8054864b1a1061d39fa77368734751cf8306bd79f91f58129595a1055',
}
# Small fingerprints only. Re-derive these from the prior receipts with --refs.
REFERENCE = {
  "new": {
    "expanded": "5ddc5c4b90f03ca25e173fe5d10bb4fccaf03b49944d72cef8858efe4622ad84",
    "first": 2,
    "hits": 1503,
    "ready": 174696917345450,
    "receipt": "c9a09c25637f2e4153c8715f5025aef5e066367288155277573524f4e9819efc",
    "stats": {
      "first_score": "918d6d8be541b956c62eed6a45ee1e0e960086744c7fecf4ba9ba507c0820938",
      "n": 2280,
      "norm": "7e0e92e6bb296a2741d57f156dac6c5fea1ab90d0786e1e42fc67f317434ad9b",
      "pred": "46066935ce0667495422aca588e0eaaa30f3580dd0152ec28b66436d442b40f2",
      "scores": "288a00bd5050d5523004b4fe258525dda9980b1deb5bfdf46ded0c7b951f5c96"
    }
  },
  "old": {
    "expanded": "c9b4de5bb25e4977ff1de1e9a593468a6185a90af26d10a3acc07482e47bbacd",
    "first": 1,
    "hits": 1688,
    "ready": 174686406337958,
    "receipt": "f129c4546698f4df90015b39c6c97483b8b3aa5334e238d610835bb88c05451c",
    "stats": {
      "first_score": "d9ba72c7d8b066b736e6512ecae69e5f2d024048db6b9ec6e911dccce7244472",
      "n": 2280,
      "norm": "5cb7907c664dff79e716bb65df76da29fbea5da710214ee6d33c33f4012b4978",
      "pred": "147735417b78db50458575038a5a08b4451a9717d650a6383c1af5bd1fe6bd37",
      "scores": "e82823043985042c2ee6fbbac92a99243b7d35f5aa115bf3b6625eff6cc9ccde"
    }
  }
}


def require(b,why):
    if not b:
        raise ValueError(why)


def pinned(base, name, expected):
    data=(base/name).read_bytes()
    require(sha256(data).hexdigest()==expected,name)
    return json.loads(data)


def reference(base):
    plan=pinned(base,'recap318/plan.json',HASHES['plan'])
    a=pinned(base,'recap316/results.json','147d6e185f2742a7da5cf2a0f7e28016db73db4d965bfc9ac42ddb1c791caedd')
    b=pinned(base,'recap318/observed.json','cc334869163d98799df6190b95b803ebe1bcd1450635a1e0a953636256a4f83d')
    c=pinned(base,'recap319/measurements.json','8b563b863e7dbcd016621f089a0dbfe7cd24239403f9ad63383f4833a6857e32')
    ref={}
    for key in ('old','new'):
        item=plan['versions'][key]
        received=a['versions'][key]
        require(received['receipt_sha256']==item['receipt'] and
                received['members']==[['2',11164,item['sha256'],item['expanded']]],'P316 binding')
        rows=[r for r in b['records'] if r['version']==key]
        target={k:rows[0]['stats'][k] for k in ['first_score','norm','scores','pred','n']}
        require(all(all(r['stats'][k]==v for k,v in target.items()) for r in rows),'P318 scoring')
        require(item['pred']==target['pred'] and item['norm']==target['norm'],'plan')
        if key=='new':
            one,=c['score319']
            require(one['packed']==item['sha256'] and one['expanded']==item['expanded'] and
                    one['hits']==item['hits'] and one['raw']==item['raw'] and
                    all(one['trial'][k]==v for k,v in target.items()),'P319 independent output')
        else:
            require(item['scores']==target['scores'],'old scores')
        ref[key]=dict(stats=target,hits=item['hits'],first=rows[0]['first'],expanded=item['expanded'],
                      receipt=item['receipt'],ready=received['ready'])
    return ref


def pointer(seq):
    label=('old','new','old')[seq-1]
    m=REFERENCE[label]
    body=dict(seq=seq,version=label,expanded=m['expanded'],receipt=m['receipt'])
    return label, sha256(json.dumps(body,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def ordered(items):
    require(all(isinstance(i,int) and i>0 for i in items) and
            all(a<b for a,b in zip(items,items[1:])),'monotonic order')


def verify(doc):
    require(all(doc[k]==val for k,val in HASHES.items()),'programs')
    require(doc['arrival']=={k:['checked_exports',v['ready']]for k,v in REFERENCE.items()},'P316 arrivals')
    ordered([REFERENCE['old']['ready'],REFERENCE['new']['ready'],doc['start'],doc['end']])
    writers=doc['writers']
    reads=doc['readers']
    require(len(writers)==7 and len(reads)==6,'trace size')
    schedule=[('old',1),('new',2),('collect',2),('old',3),('collect',3),('collect',3),('reopen',3)]
    prior=0
    file_set=['new','old']
    main=[]
    for i,(w,(op,seq)) in enumerate(zip(writers,schedule,strict=True)):
        label,ptr=pointer(seq)
        require((w['action'],w['previous'],w['seq'],w['ptr'])==(op,prior,seq,ptr),'writer restart')
        require(w['prior_files']==file_set and w['retained']==['old'],'inventory')
        require(w['busy']==(['new'] if i==4 else []) and
                w['removed']==(['new'] if i==5 else []),'collection')
        if i==5:
            file_set=['old']
        require(w['remaining']==file_set and label in file_set,'active and rollback retained')
        event=w['change']
        times=[w['spawn'],w['start']]
        if seq!=prior:
            require(seq==prior+1 and label==op==event['version'] and event['seq']==seq and
                    event['ptr']==ptr,'canonical publication')
            times.extend(event[k]for k in ('start','before','renamed','synced'))
        else:
            require(event is None,'clean reopen without publication')
        ordered(times+[w['end'],w['exited']])
        main.append(dict(operation=op,seq=seq,writer_process_ns=w['exited']-w['spawn'],
                         operation_ns=w['end']-w['start'],busy=w['busy'],removed=w['removed'],
                         retained_payload_B=len(file_set)*22184))
        prior=seq
    timeline=[doc['start']]
    readers=[]
    for i,(r,seq) in enumerate(zip(reads,[1,2,1,3,2,3],strict=True)):
        x=r['result']
        st=x['stats']
        label,ptr=pointer(seq)
        ref=REFERENCE[label]
        pending=i in (2,4)
        require(x['seq']==seq and x['ptr']==ptr and x['version']==label and x['sha']==ref['expanded'],'version handle')
        require(x['mode']==('pending' if pending else 'fresh'),'mode')
        require(x['first']==ref['first'] and x['hits']==ref['hits'] and
                all(st[k]==v for k,v in ref['stats'].items()),'independent readout')
        require(0<st['kernel']<=st['stop']-st['start']<60*10**9,'kernel envelope')
        times=[r['spawn'],x['pinned']]
        if pending:
            times.extend([r['acknowledged'],r['resume']])
        ordered(times+[x['began'],st['start'],st['stop'],x['end'],r['exited']])
        readers.append(dict(mode=x['mode'],seq=seq,hits=x['hits'],first=x['first'],
                       held_ns=x['began']-x['pinned'],process_ns=r['exited']-r['spawn']))
    # Exact parent process boundaries. A late descriptor lives across full writer exits.
    for k,i in [('W',0),('R',0),('P',2),('W',1),('R',1),('D',2),('W',2),
                ('P',4),('W',3),('W',4),('R',3),('D',4),('W',5),('W',6),('R',5)]:
        a=writers[i] if k=='W' else reads[i]
        begin='resume' if k=='D' else 'spawn'
        end='acknowledged' if k=='P' else 'exited'
        timeline.extend([a[begin],a[end]])
    ordered(timeline+[doc['end']])
    return dict(writers=main,readers=readers,old_hits=REFERENCE['old']['hits'],new_hits=REFERENCE['new']['hits'],
                distinct_rows=2280,initial_payload_B=44368,reclaimed_payload_B=22184,
                final_payload_B=22184,elapsed_ns=doc['end']-doc['start'],final_generation=prior)


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('receipt',type=Path,nargs='?',default=Path('observed.json'))
    parser.add_argument('--refs',type=Path)
    args=parser.parse_args()
    if args.refs:
        require(REFERENCE==reference(args.refs),'earlier receipts')
    raw=args.receipt.read_bytes()
    result=verify(json.loads(raw))
    result['receipt_sha256']=sha256(raw).hexdigest()
    print(json.dumps(result,sort_keys=True,indent=1))
