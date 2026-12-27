"""Training outputs fixed before generating the new public schedules."""
from ENV import *
import gc,gzip,platform
import scipy
from hashlib import sha256
from collections import defaultdict

SCRIPTS=('PROTOCOL.md','ENV.py','gradient.py','choose.py','panel.py','measure.py')
OUT=('proposals.json','selected.json')


def freeze(public):
    root=Path(sys.argv[3])
    upstream={file:digest((root/'e6_schedule'/file).read_bytes())
              for file in ('task.py','planner.py','native.py','schedule_scoring.py')}
    return dict(seed=SEED,pairs=N,bootstrap=999,bootstrap_seed=826451731,
                scripts={k:digest((HERE/k).read_bytes())for k in (*SCRIPTS,*OUT)},
                prior={file.name:digest(file.read_bytes())for file in
                       sorted(PRIOR.glob('choices_*.json'))},
                old={name:digest((OLD/name).read_bytes())for name in ('foundation.py','paired.py')},
                modules=upstream,depend=public.PINS,
                software=[platform.python_version(),np.__version__,scipy.__version__])


def signature(t,p):return digest(pack({k:p[k]for k in t.worlds.DOMAIN}))


def panels(t,old,dev):
    size=8 if dev else N
    ordinary=t.worlds.sample(DEV if dev else SEED,size,'static')
    result={}
    for tag,stress in [('ordinary',False),('pressure',True)]:
        items=[next(t.orbit(p,stress))for p in ordinary]
        assert len(items)==size
        keys={signature(t,m)for m in items}
        assert len(keys)==len(items)
        assert not keys&old
        result[tag]=items
    return result


def registry(t,f):
    catalog=read('selected.json')
    actors={}
    aliases={}
    for name,src in sources(f).items():
        # The archived training loader carries a separate evaluation object.
        # Construct the actor from the same public fields as t.MODEL.
        published={k:src[k]for k in t.MODEL}
        assert all(pack(published[k])==pack(t.MODEL[k])for k in t.MODEL if k!='network')
        assert 'nominal_raw'not in published
        clean=gzip.compress(t.codec.canonical(published),mtime=0)
        for arm,entry in catalog[name]['arms'].items():
            buf=bytearray(clean)
            try:
                new=moved(published,entry['delta'])
                uid=digest(pack(new['network']))
                assert uid==entry['network']
                buf[:]=gzip.compress(t.codec.canonical(new),mtime=0)
                reread=t.codec.decode(bytes(buf))
                assert 'nominal_raw'not in reread and t.codec.canonical(new)==t.codec.canonical(reread)
                actor=t.CTX.deploy['NumpyPolicy'](reread)
                for key in new['network']:
                    assert np.array_equal(np.asarray(actor.network[key]),new['network'][key])
                actors.setdefault(uid,actor)
                aliases[name+'.'+arm]=uid
            finally:
                buf[:]=clean
                assert bytes(buf)==gzip.compress(t.codec.canonical(published),mtime=0)
    assert len(aliases)==24
    return aliases,actors


def execute(t,worlds,aliases,actors,dev):
    checksum=sha256()
    specs=Counter()
    folders=[]
    keylist=sorted(actors)
    for public in worlds:
        checksum.update(signature(t,public).encode())
        index={}
        library={}
        for uid in keylist:
            # Full actor at every node, even when this plan later deduplicates.
            trace=t.present(public,actors[uid])
            if trace not in library:
                states,actions,leaves=t.check(public,trace)
                assert all(q in (0,1)for q in leaves.values())
                assert set(states)==set(actions)|set(leaves)
                checksum.update(pack(t.trace_dump(trace)))
                library[trace]=len(library)
                specs['unique_nodes']+=len(states)
                specs['leaf_count']+=len(trace)
            index[uid]=library[trace]
            specs['actor_trees']+=1
        checksum.update(pack(sorted(index.items())))
        specs['unique_trees']+=len(library)
        folders.append((tuple(library),index))
    return folders,dict(signatures=checksum.hexdigest(),totals=dict(specs))


def run(mode):
    t,sc=public()
    lock=freeze(t)
    if mode=='freeze':
        write('lock.json',lock)
        return
    assert mode in ('dev','run','verify')
    dev=mode=='dev'
    if not dev:assert read('lock.json')==lock
    f,w=open_train()
    old={signature(t,o['public'])for g,o,a in w.entries.values()}
    aliases,actors=registry(t,f)
    del f,w
    gc.collect()
    panel=panels(t,old,dev)
    report=dict(lock=digest(pack(lock)),actors=len(actors),versions=len(aliases),
                restored=True,worlds=len(panel['ordinary']),domains={})
    pairs=list(zip(panel['ordinary'],panel['pressure'],strict=True))
    report['changed_schedules']={field:sum(pack(p[field])!=pack(q[field])for p,q in pairs)
                                 for field in t.worlds.DOMAIN}
    report['same_pair']=sum(signature(t,p)==signature(t,q)for p,q in pairs)
    report['old_unique']=len(old)
    print('paired fields',report['changed_schedules'],flush=True)
    result={}
    for key,worlds in panel.items():
        result[key],info=execute(t,worlds,aliases,actors,dev)
        report['domains'][key]=info
        print(key,info,flush=True)
    if not dev:
        if mode=='verify':assert (HERE/'sealed.json').is_file()
        write('sealed.json',report)
    # The auditing law is only instantiated here, after both path manifests.
    import measure
    measure.compare(t,sc,panel,result,aliases,dev,mode)


if __name__=='__main__':run(sys.argv[4])
