"""Small independent checks including adversarial projection prices and bad patches."""
from joint_verify import *
from checker import compress,kernel,pack,flatten
from rounding import masks as menus
from itertools import product
import random,subprocess,tempfile,unittest


class Joint(unittest.TestCase):
    def test_cut_ordering_with_sanitizers(self):
        # Exercise the integer cost in isolation, including ties, no above-fee
        # words, and many above-fee words. The checker itself never needs randomness.
        harness=kernel().split('// Bound |sum c(t)')[0]+r"""
int main(){
    int cases=int(get());
    for(auto& row:basis)for(auto& v:row)v=bounded(-U,U);
    while(cases--){
        k0=bounded(1,6);penalty=bounded(1,U);
        I p[L],m[L]={},d[L]={},direction[L];
        for(auto& v:p)v=bounded(-2*U,2*U);
        Z q=projected(p,m,d,0,direction);
        insist(q>=0);
        cout<<down(q)<<" "<<I(q%U)<<"\n";
    }
}
"""
        rng=random.Random(1729428)
        rows=[([a]*8,fee,k)for a in (0,1,-U//4,2*U)for fee in (1,U//200,U)for k in (1,3,6)]
        rows.extend(([rng.randrange(-2*U,2*U+1)for _ in range(8)],rng.randrange(1,U+1),
                     rng.randrange(1,7))for i in range(64))
        with tempfile.TemporaryDirectory(dir=ROOT)as d:
            src=Path(d)/'projection.cpp'
            src.write_text(harness)
            binary=Path(d)/'projection'
            subprocess.run(['g++','-std=c++17','-O1','-fsanitize=undefined',
                            '-fno-sanitize-recover=all',str(src),'-o',str(binary)],check=True)
            for key in ('627','10'):
                L,B=compress(key)
                data=[len(rows)]+pack(flatten(B))
                for p,fee,k in rows:data.extend([k,fee,*p])
                out=subprocess.run([str(binary)],input=' '.join(map(str,data)),text=True,
                                   stdout=subprocess.PIPE,check=True).stdout
                for line,(p,fee,k)in zip(out.splitlines(),rows,strict=True):
                    s=sorted((sum(b*j for b,j in zip(col,p,strict=True))**2
                             for col in zip(*B,strict=True)),reverse=True)
                    exact=sum(s[:k])+sum(max(0,t-fee*U) for t in s[k:])
                    a,b=map(int,line.split())
                    self.assertGreaterEqual(a*U+b,exact)

    def test_bad_patches(self):
        doc=read('final10.json')
        code=doc['patch']
        for malformed in (code[1:],code[:8]+code,'ffff0000',code[:4]+'7c00'):
            with self.assertRaises(AssertionError):decode(malformed)
        x=decode(code)
        x[doc['positions'][0]]=0
        self.assertFalse(verify('10',x)['accepted'])

    def test_inclusion_counterexample(self):
        prior=set(read('upper.json')['results']['10']['positions'])
        new=set(read('final10.json')['positions'])
        self.assertEqual((len(prior-new),len(new-prior)),(7,6))
        proof=read('masks.json')['results']['10']
        for side in ('0','1'):
            deletions={j for name,v in proof.items() if name.startswith(side)
                       for j,slack in v['slack_nano'] if slack>0}
            self.assertEqual(deletions,prior)

    def test_menu(self):
        doc=read('final10.json')
        menu=menus(read('menu.json')['donors'])
        masks=set()
        for group in product(*menu):
            slots=sorted(j for selection in group for j in selection)
            if len(slots)==36:masks.add(tag(slots))
        self.assertEqual(masks,{r[0]for r in doc['paired']})
        direct=[row[0]for row in doc['paired'] if row[1]<=R and row[2]>=LIMIT]
        gradient=[row[0]for row in doc['paired'] if row[3]and row[4]<=R and row[5]>=LIMIT]
        self.assertEqual(len(direct),1)
        self.assertEqual(direct,gradient)


if __name__=='__main__':unittest.main()
