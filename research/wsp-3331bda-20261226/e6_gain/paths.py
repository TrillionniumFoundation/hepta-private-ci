"""Primary target support is implied by the requested policy, not by head similarities."""
from frozen import *
from collections import Counter,defaultdict
class WorldBank:
    def __init__(self,f):
        e=f.e
        s=f.r['source_root']
        bind(s/'actor_loader.py',e.LOADER_PIN[1])
        bind(s/'reference/source_graph.py',e.GRAPH_PIN[1])
        loader=module(s/'actor_loader.py')
        counts=self.counts=Counter()
        raw={name:(s/'reference'/name).read_bytes() for name in loader.PINS}
        self.Policy,self.legal,self.argmax,_=loader.load(np,raw,counts)
        m=module(s/'reference'/'source_graph.py')
        with zipfile.ZipFile(io.BytesIO(f.arc)) as z:
            name,=[n for n in z.namelist() if n.endswith('reference/ORIGINAL_INPUT_INDEX.private.json')]
            index=json.loads(z.read(name))['train_members']
        self.entries={}
        group=set()
        self.retain=set()
        self.f=f
        def pooled():return defaultdict(F)
        self.orig=pooled()
        self.goal=pooled()
        self.ideal={}
        for i in range(128):
            k=f'{i:04d}'
            def read(ext):
                short='worlds/'+k+'.'+ext
                b=(f.r['train_root']/short).read_bytes()
                assert e.pin(b)==index['phases/train/'+short]
                return b
            o=m.strict_json(gzip.decompress(read('json.gz')))
            a=m.read_actions(read('npz'),len(o['states']),counts)
            g=m.parse_world(o,a,counts)
            self.entries[k]=(g,o,a)
            p0,r0=f.verify.forward(g,a,counts)
            assert all(p0==e.decode_pmf(f.refs[arm][k]['parent']) for arm in ('Q46','B17'))
            def key(j):return f'{k}:physical:{j}'
            group.update(key(j) for j in r0)
            assert all(a[j]==f.bank[key(j)]['original'] for j in r0)
            lookup={j:f.targets[key(j)] for j in r0}
            pt,rt=f.verify.forward(g,lookup,counts)
            assert rt<=r0
            self.ideal[k]=pt
            self.retain.update(key(j) for j in rt)
            for dest,pmf in [(self.orig,p0),(self.goal,pt)]:
                for x,mass in pmf.items():dest[x]+=mass/128
        assert group==set(f.keys)
        self.kept=np.array([k in self.retain for k in f.keys])
        self.info=dict(parent=len(group),required=len(self.retain),removed=len(group-self.retain),
                       retained_edits=len(self.retain&set(f.edits)),expected_edits=len(f.edits),
                       ideal_delta=e.display_dict(e.improvement(f.verify.metrics(dict(self.orig)),f.verify.metrics(dict(self.goal)))))
if __name__=='__main__':print(WorldBank(Frozen(Path(sys.argv[1]))).info)
