"""Consume only the numerical weight and lower/upper certificates, not a target table."""
from task import *
from predict import decode,forecast,Physical
class Survey:
    def __init__(self,year,phase='degree3'):
        verify()
        for p,h in json.loads(Path('FREEZE.json').read_bytes()).items():
            if digest(Path(p).read_bytes())!=h:raise ValueError('changed artifact')
        self.year=year
        self.lane=YEARS.index(year)
        source=json.loads(Path('DECISIONS.json').read_bytes())['years'][str(year)]
        self.n=source['n']
        self.field=Physical()
        self._counter=0
        self._old=[]
        self._attach(source['arms'][phase])
    def _attach(self,item):
        if item['order'] is None:raise ValueError('incompatible aggregate measurements')
        self._w=decode(item['weights'],'<f4',(3,M))
        self._row=item
    def run(self,q):
        if type(q)!=int or q not in HOLD:raise ValueError('outside the declared target set')
        lo,hi=self._row['limits'][HOLD.index(q)]
        y=round(float(self.field.score(self._w)[self.lane,q]))
        if lo==hi and y!=lo:raise ArithmeticError('weight readback differs from certificate')
        return dict(interval=(lo,hi),answer=y if lo==hi else None,provisional=y)
    def observe(self,q,count):
        if type(q)!=int or q not in PROBES+WINDOWS or q in self._row['queries']:
            raise ValueError('ineligible or repeated probe')
        if type(count)!=int or not 0<=count<=self.n:raise ValueError('out of range')
        old=self._row
        fresh=forecast(self.year,self.n,old['queries']+[q],old['values']+[count],old['eta'],self.field)
        if fresh['order'] is None:raise ValueError('data incompatible with the uncertainty budget')
        for a,b in zip(old['limits'],fresh['limits']):
            if a[0]==a[1] and a!=b:raise ValueError('old answer not preserved')
        self._attach(fresh)
        self._counter+=1
        self._old.append((self._counter,old))
        return self._counter
    def undo(self,ticket):
        if not self._old or type(ticket)!=int or ticket!=self._old[-1][0]:
            raise ValueError('only last update can be undone')
        self._attach(self._old.pop()[1])
