"""Admit only the 26 manifest bytes for this V9 experiment. Use from a clean -I -B process."""
from hashlib import sha256
import importlib.abc
import importlib.util
import os,sys
from pathlib import Path
MANIFEST='36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48'

def need(b,reason):
    if not b:
        raise ValueError(reason)

def local(name):
    return name=='hepta' or name.startswith('hepta.')

class SourceSet(importlib.abc.MetaPathFinder,importlib.abc.Loader):
    def __init__(self,root):
        root=Path(root).resolve()
        self.root=root
        need(sys.flags.isolated and sys.dont_write_bytecode,'use -IB')
        need(not any(local(n) for n in sys.modules),'preloaded')
        need(not any(n.startswith('HEPTA_HIA_') for n in os.environ),'environment')
        raw=(root/'hia-vm-sources.sha256').read_bytes()
        need(sha256(raw).hexdigest()==MANIFEST,'vm manifest')
        self.sources={}
        self.seen={}
        for line in raw.decode().splitlines():
            digest,path=line.split('  ')
            p=root/path
            need(p.parent==root/'hepta' and p==p.resolve() and p.suffix=='.py','vm path')
            name='hepta' if p.stem=='__init__' else 'hepta.'+p.stem
            b=p.read_bytes()
            need(name not in self.sources and sha256(b).hexdigest()==digest,'vm bytes')
            self.sources[name]=(str(p),b)
        need(len(self.sources)==26,'vm count')

    def find_spec(self,fullname,path=None,target=None):
        if not local(fullname):
            return None
        need(target is None and fullname in self.sources,'vm membership')
        p,_=self.sources[fullname]
        return importlib.util.spec_from_file_location(fullname,p,loader=self,
            submodule_search_locations=[str(self.root/'hepta')] if fullname=='hepta' else None)

    def create_module(self,spec):
        return None

    def exec_module(self,module):
        name=module.__name__
        need(name not in self.seen,'repeated load')
        p,b=self.sources[name]
        self.seen[name]=module
        exec(compile(b,p,'exec',dont_inherit=True),module.__dict__)

    def bind(self):
        need(not any(local(n) for n in sys.modules),'preloaded')
        sys.meta_path.insert(0,self)
        from hepta import hia_program,hia_program_runtime
        self.check()
        return hia_program

    def check(self):
        need(sys.meta_path[0] is self and set(self.seen)=={n for n in sys.modules if local(n)},'loader')
        need({'hepta','hepta.hia_program','hepta.hia_program_runtime'}<=self.seen.keys(),'core')
        base=sys.modules['hepta']
        need(list(base.__path__)==[str(self.root/'hepta')],'vm path')
        for n,m in self.seen.items():
            spec=m.__spec__
            need(sys.modules[n] is m and spec.origin==m.__file__==self.sources[n][0]
                 and spec.name==n and spec.loader is self and m.__loader__ is self,'identity')
            if n!='hepta':
                need(getattr(base,n.split('.')[1]) is m,'binding')
        return sorted(self.seen)
