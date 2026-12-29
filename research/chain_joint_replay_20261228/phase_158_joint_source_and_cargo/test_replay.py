"""Independent checks in a disposable local Git object directory. No source or original index writes."""
import sys,tempfile,os,unittest,subprocess
from pathlib import Path,PurePosixPath as P
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trees import data,direction,rewrite,front,BASE,PRIVATE,MAIN,JOINT,LIB,RESOLVED,verify as verify_tree
from tests import verify as verify_cases
class Replay(unittest.TestCase):
    def test_native_git_mktree(self):
        nodes=front();main=direction(0);private=direction(1);prior=data('precursor')
        _,base=rewrite(nodes,{k:prior.get(k)for k in main|private})
        _,a=rewrite(base,main);_,b=rewrite(base,private)
        env=dict(PATH=os.environ['PATH'],LANG='C',GIT_NO_LAZY_FETCH='1',GIT_CONFIG_NOSYSTEM='1',
                 GIT_CONFIG_GLOBAL=os.devnull,GIT_ALLOW_PROTOCOL='file',GIT_TERMINAL_PROMPT='0')
        with tempfile.TemporaryDirectory()as folder:
            def git(*args,payload=b''):
                return subprocess.run(['git',*args],env=env,cwd=folder,input=payload,capture_output=True,check=True,timeout=15).stdout.decode().strip()
            git('init','--bare','--quiet','--template=','--object-format=sha1')
            for material,ref in [(base,BASE),(a,MAIN),(b,PRIVATE),(nodes,JOINT)]:
                computed={}
                for dirname in sorted(material,key=lambda k:-len(P(k).parts)):
                    d=material[dirname]
                    if not d:continue
                    body=b''
                    for k in reversed(sorted(d)):
                        mode,h=d[k];kind='tree'if mode=='40000'else'blob'
                        sub=str(P(dirname)/k)
                        if sub in material:
                            self.assertEqual(kind,'tree');self.assertEqual(computed[sub],h)
                        body+=f'{mode} {kind} {h}\t{k}\0'.encode()
                    computed[dirname]=git('mktree','-z','--missing',payload=body)
                self.assertEqual(computed['.'],ref[1])
    def test_overlay_permutations(self):
        nodes=front();prior=data('precursor');a=direction(0);b=direction(1)
        _,base=rewrite(nodes,{k:prior.get(k)for k in a|b})
        for first,second in [(a,b),(b,a)]:
            _,intermediate=rewrite(base,dict(reversed(list(first.items()))))
            delta=second|{LIB:list(RESOLVED)}
            actual=rewrite(intermediate,dict(reversed(list(delta.items()))))
            self.assertEqual(actual,(JOINT[1],nodes))
    def test_ledger_reconciliation(self):
        t=verify_tree();cases=verify_cases()
        self.assertEqual((t['target'],t['roots']['joint']),(cases['commit'],cases['joint']))
        self.assertEqual(cases['passed'],39)
        self.assertEqual(len(t['exports']),13)
        self.assertFalse(t['production_activation']or cases['production_activation'])
    def test_test_rosters_and_filters(self):
        records=data('cases158');obs=data('native');case_set=set()
        for row in records:
            for name in row['cases']:
                self.assertIn(name,obs['cases'])
                self.assertNotIn(name,case_set)
                self.assertIn(row['record']['argv'][10],name)
                case_set.add(name)
        self.assertEqual(case_set,set(obs['cases']))
        self.assertEqual(len([k for k in case_set if k.startswith('dataset_bound::')]),1)
        self.assertEqual(len([k for k in case_set if k.startswith('joint_')]),21)
if __name__=='__main__':unittest.main(verbosity=2)
