"""Incremental rational simplex. The slack block stores a scaled inverse."""
from fractions import Fraction as F
from ..direct_flight.simulator import check
from ..direct_flight_obscured.matrix import dot


class Matrix:
    def __init__(self,d,denominator):
        self.d,self.denom = d,denominator
        self.table = [[int(i==j) for i in range(d)]+[1] for j in range(d)]
        self.obj = [0]*(d+1)
        self.basis = list(range(d))
        self.unit = 1
        self.rows = []
        self.turns = 0

    def rank(self,index):
        return (index<self.d,index)

    def offer(self,row):
        check(len(row)==self.d and min(row)>=0,"matrix column")
        self.rows.append(row)
        column = [(1+x)*self.denom for x in row]
        check(all(x.denominator==1 for x in column),"common denominator")
        a = list(map(int,column))
        for line in self.table:
            line.insert(-1,dot(a,line[:self.d]))
        self.obj.insert(-1,dot(a,self.obj[:self.d])-self.unit)
        while True:
            entering = min((j for j,v in enumerate(self.obj[:-1]) if v<0),key=self.rank,default=None)
            if entering is None:
                break
            r = min((i for i,line in enumerate(self.table) if line[entering]>0),
                    key=lambda i:(F(self.table[i][-1],self.table[i][entering]),self.rank(self.basis[i])))
            self.pivot(r,entering)
        total = self.obj[-1]
        law = tuple(F(z,total) for z in self.obj[:self.d])
        actions = [F(0)]*len(self.rows)
        for i,id_ in enumerate(self.basis):
            if id_>=self.d:
                actions[id_-self.d] = F(self.table[i][-1],total)
        top = F(self.unit,total*self.denom)-1
        check(min(actions)>=0 and min(law)>=0 and sum(actions)==sum(law)==1,"mixtures")
        check(max(dot(col,actions) for col in zip(*self.rows,strict=True))==top,"matrix upper")
        check(min(dot(r,law) for r in self.rows)==top,"matrix restricted lower")
        return top,tuple(actions),law

    def pivot(self,index,entering):
        pivot = self.table[index]
        amount = pivot[entering]
        def reduce(line):
            cells = [divmod(amount*x-line[entering]*y,self.unit) for x,y in zip(line,pivot,strict=True)]
            check(not any(r for _,r in cells),"integral pivot")
            return [v for v,_ in cells]
        self.table = [reduce(line) if j!=index else line for j,line in enumerate(self.table)]
        self.obj = reduce(self.obj)
        self.basis[index] = entering
        self.unit = amount
        self.turns += 1
