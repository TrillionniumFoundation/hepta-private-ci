from pathlib import Path
import json
from unittest import TestCase

from .variants import detect,OWNER,MARKERS,PKG,audit,read_packages


class Variants(TestCase):
    def test_lexical(self):
        s=b"""pub struct HeadLearningContractV1;
pub(crate) fn prepare_dataset_revocation() {}
pub trait ExternalSessionObservationOwner: Send + Sync {}
impl<F> ExternalSessionObservationOwner for FixtureOwner<F> {}
// struct CellHeadV1
pub struct HeadStatisticsV10;"""
        defs,mentions=detect(s)
        self.assertEqual(OWNER.findall(s),[b'FixtureOwner'])
        self.assertEqual(defs,{'contract','observation','revocation'})
        self.assertEqual(mentions,defs|{'head'})

    def test_never_union_incompatible_versions(self):
        a,b,c,d,e,f,g,h,i,j,k=[bytes([n])*20 for n in range(11)]
        roots={'main':a,'other':b}
        rec=lambda path,key:b'40000 '+path+b'\0'+key
        package=PKG[0].encode()
        objs={a:rec(b'codex-rs',c),b:rec(b'codex-rs',d),
              c:rec(package,e),d:rec(package,f),e:b'100644 x.rs\0'+g+b'120000 y.rs\0'+j,
              f:b'100755 a.rs\0'+h+b'100644 z.md\0'+k}
        index,body=read_packages(roots,objs)
        self.assertEqual(set().union(*body.values()),{g,h})
        rows={g:(2,set(MARKERS)-{'edit'},set(),[]),h:(2,{'edit'},set(),[])}
        r=audit({'main':'0'*40,'other':'1'*40},roots,index,body,rows)
        self.assertEqual(r['joint']['heads'],0)
        rows[g][1].add('edit')
        r=audit({'main':'0'*40,'other':'1'*40},roots,index,body,rows)
        self.assertEqual(r['joint']['heads'],1)

    def test_materials(self):
        def load(k):
            return json.loads(Path(__file__).with_name(k+'.json').read_bytes())
        a,b,c=map(load,('variants','hepta_trees_25','fresh'))
        self.assertEqual(a['snapshot'],b['snapshot'])
        self.assertEqual(sum(x['heads'] for x in a['combinations']),b['snapshot']['count'])
        self.assertEqual(c['roots']['hepta-private-ci']['tree'],b['main']['tree'])
        self.assertEqual(set(a['main_definitions']),set(MARKERS))
        self.assertEqual(a['joint']['heads'],sum(x['heads'] for x in a['combinations']
                                                 if set(x['defined'])==set(MARKERS)))
        self.assertEqual(set(a['packages']),set(PKG))
        for name,record in a['packages'].items():
            if 'codex-rs/'+name in b['scope']:
                self.assertEqual(record['versions'],b['scope']['codex-rs/'+name]['distinct'])
