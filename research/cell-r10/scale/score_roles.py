from analyze import *
def compute(path):
    groups=read(path,'roles')
    cfg=json.loads((path/'build.json').read_text())
    assert len(groups)==128
    out=[]
    for key in ('wiki','ins'):
        profile=cfg['tasks'][key]
        budget=profile['paid']
        for n in COPIES:
            a=sequence(groups,task=key,workers=n,central=0)
            b=sequence(groups,task=key,workers=n,central=1)
            for arm in (a,b):
                expect(arm,8)
                assert all(x['response_sha']==profile['response_sha']and x['n']==profile['n'] for x in arm)
                assert len(set(x['message_bytes']for x in arm))==1
            assert all(x['sent']==profile['n']and y['sent']==budget for x,y in zip(a,b))
            assert a[0]['message_bytes']==cfg['files'][key+'.rows']['bytes']+3*profile['n']
            row=dict(task=key,n=n,messages_before=profile['n'],messages_after=budget,
                     bytes_before=a[0]['message_bytes'],bytes_after=b[0]['message_bytes'],
                     saved_fraction=round(1-b[0]['message_bytes']/a[0]['message_bytes'],5))
            for m in ('span','cpu','parent_cpu','end_95'):
                field=m+'_ns';diff=[x[field]-y[field]for x,y in zip(a,b)]
                row[m+'_before_ms']=ms(mid(a,field))
                row[m+'_after_ms']=ms(mid(b,field))
                row[m+'_gain_ms']=ms(median(diff));row[m+'_faster']=sum(k>0 for k in diff)
            out.append(row)
    return csv_text(out)
if __name__=='__main__':
    folder=Path(sys.argv[1])
    results=compute(folder)
    path=folder/'roles_summary.csv'
    if '--write'in sys.argv and not path.exists():path.write_text(results)
    else:assert path.read_text()==results
