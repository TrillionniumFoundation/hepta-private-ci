"""Exact gate, measurement and data-split tests."""
import unittest
from front import (F,np,read,tag,digest,OUT,Constraints,incidents,encoded,CLEAN,MODEL,
                  hypotheses,auditor,M,serial,Ordered)
from choose import choose,blend,SCALE,BUDGETS,best_grid
from panels import versions,challenge
from pareto import anchor
from clean import Clean
from sharp import surviving,bound
from evaluate import ARMS

def panels(group):
    result={}
    for j in range(3):
        result.update(read('menu_'+group+'_'+str(j)+'.json'))
    return result

class Frontier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved={}
        for code,i,p,old,batch,goal,item in incidents():
            if i not in (63,450,6):
                continue
            s=Constraints(p,old,batch)
            index=anchor(s,item)
            cls.saved[i]=(s,index,goal,F(item['before']))
            if i==6:
                break

    def test_source(self):
        self.assertEqual(versions(),read('lock.json'))
        other=challenge()
        self.assertEqual(len(other),12)
        self.assertEqual(tag(other),read('choices_new.json')['ids'])
        self.assertEqual(encoded(MODEL),CLEAN)

    def test_averaging(self):
        a=[1,0,3,M-4]
        b=[0,M-1,0,1]
        self.assertEqual(blend(a,b,0),a)
        self.assertEqual(blend(a,b,8),b)
        for j in range(9):
            z=blend(a,b,j)
            self.assertEqual(sum(z),M)
            self.assertGreaterEqual(min(z),0)
            for q,x,y in zip(z,a,b,strict=True):
                self.assertLess(abs(8*q-(8-j)*x-j*y),8)

    def test_hard(self):
        menu=[dict(grid=1,writes=0,parts=1),dict(grid=4,writes=2,parts=4),
              dict(grid=4,writes=1,parts=5)]
        losses=[F(0),F(1,100000),F(2,100000)]
        self.assertEqual(choose(menu,losses,0),0)
        self.assertEqual(choose(menu,losses,1),1)
        self.assertEqual(choose(menu,losses,2),2)
        self.assertEqual(choose(menu,losses,None),2)

    def test_own_oracle(self):
        from schedule_scoring import worldscores
        import addition
        s,j,g,b=self.saved[450]
        for law in (hypotheses(),auditor()):
            h=Clean(s,law,j)
            self.assertTrue(all(v>=0 for v in h.mass.flat))
            self.assertEqual(4*s.unit*sum(h.mass.flat),h.den)
            pieces=[]
            for i in (j,0,s.n-1):
                pieces.append([M*int(k==i) for k in range(s.n)])
            pieces.append(blend(pieces[1],pieces[2],3))
            actual=worldscores(s.p,law,{i:s.pack(a) for i,a in enumerate(pieces)})
            ref=addition.local(actual[0])
            self.assertLess(abs(float(h.base)-ref),1.e-10)
            for i,x in enumerate(pieces):
                delta,safe=h.metrics(x)
                self.assertLess(abs(float(delta)-addition.local(actual[i])+ref),1.e-10)
                self.assertLessEqual(safe,delta)
            self.assertEqual(h.prices(pieces[0]),(F(0),F(0)))

    def test_full_without_update(self):
        s,j,g,b=self.saved[63]
        x=[M*int(i==j) for i in range(s.n)]
        self.assertLess(s.direct(x),g)
        self.assertEqual(best_grid(s,x,b,g)[0],SCALE)
        h=[Clean(s,a,j) for a in (hypotheses(),auditor())]
        self.assertEqual(bound(s,h,j,g),0)

    def test_positive_lower(self):
        s,j,g,b=self.saved[6]
        h=[Clean(s,a,j) for a in (hypotheses(),auditor())]
        for t in h:
            self.assertIn(int(np.argmax(t.values[:,j])),surviving(t))
        lower=bound(s,h,j,g)
        self.assertGreater(lower,F(1,100000))
        self.assertEqual(float(lower),panels('old')['near6']['dual']['lower'])

    def test_binding(self):
        for group in ('old','new'):
            book=read('choices_'+group+'.json')
            self.assertEqual(book['env'],digest(OUT/'lock.json'))
            result=read('scores_'+group+'.json')
            self.assertEqual(result['timing'],digest(OUT/('time_'+group+'.json')))
            self.assertEqual(result['lock'],tag(book))
            for i,key in enumerate(result['frontier']):
                self.assertEqual(key,digest(OUT/('menu_'+group+'_'+str(i)+'.json')))
            for name,z in book['decisions']:
                if not z.get('choices'):
                    continue
                profile=panels(group)[name]
                self.assertEqual(z['choices'],{k:profile['choices'][k] for k in z['choices']})
                self.assertLessEqual(profile['dual']['lower'],profile['dual']['achieved'])
                for e in BUDGETS:
                    val=profile['menu'][profile['choices']['both'+str(e)]]
                    self.assertLessEqual(val['shared'],e/100000+1.e-15)

    def test_selection(self):
        for group in ('old','new'):
            details=read('scores_'+group+'.json')
            for name,table in details['results'].items():
                self.assertEqual(set(table)-{'e6'},set(ARMS))
                for prefix in ('both','veto'):
                    for eps in BUDGETS:
                        entry=table[prefix+str(eps)]
                        self.assertGreaterEqual(entry['worst'],-eps/100000.-1.e-10)
                        self.assertGreaterEqual(entry['change'],-eps/100000.-1.e-10)
                self.assertEqual(table['both0']['losses'],0)
            for k in ('both','point'):
                achieved=[details['totals'][k+str(e)]['target'] for e in BUDGETS]
                self.assertEqual(achieved,sorted(achieved))

if __name__=='__main__':
    unittest.main()
