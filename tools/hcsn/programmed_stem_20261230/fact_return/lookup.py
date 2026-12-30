"""Direct dictionaries. Same event vocabulary, independent nonmatrix operations."""
from program import P,Reject,inventory,answer


class Lookup:
    def __init__(self):
        self.loc={}
        self.prior={}
        self.carry={}
        self.denied=set()
        self.gifts=[]
        self.times={}

    def move(self,item,room):
        current=self.loc.get(item)
        if room is not None and room!=current:
            if current is not None:
                self.prior[item,room]=current
            self.loc[item]=room

    def update(self,event):
        op,people,k,o=event
        p=people[0]
        if op=='move':
            for j in people:
                self.move(j,k)
                self.denied={pair for pair in self.denied if pair[0]!=j}
                for thing,holder in self.carry.items():
                    if holder==j:
                        self.move(thing+P,k)
        elif op=='dated':
            self.times[p,o]=k
        elif op=='deny':
            self.denied.add((p,k))
            if self.loc.get(p)==k:
                del self.loc[p]
        elif op in ('take','drop','give'):
            recipient=o if op=='give' else p
            if op=='drop':
                self.carry.pop(k,None)
            else:
                self.carry[k]=recipient
            self.move(k+P,self.loc.get(recipient))
            if op=='give':
                self.gifts.append((p,k,o))
        else:
            raise Reject('syntax')

    def query(self,item):
        op,a=item
        i,j=a[0],a[-1]
        if op=='locp':
            return answer('l',self.loc.get(i))
        if op=='loco':
            return answer('l',self.loc.get(i+P))
        if op=='beforeo':
            return answer('l',self.prior.get((i+P,j)))
        if op=='beforep':
            history=[self.times[p,t] for p,t in sorted(self.times) if p==i]
            for t in reversed(range(1,len(history))):
                if history[t]==j:
                    return answer('l',history[t-1])
            raise Reject('missing')
        if op=='yes':
            if (i,j) in self.denied:
                return 'no'
            if i not in self.loc:
                raise Reject('missing')
            return 'yes' if self.loc[i]==j else 'no'
        if op in ('count','list'):
            return inventory(op,[k for k,p in self.carry.items() if p==i])
        for sender,obj,receiver in reversed(self.gifts):
            if op=='giver' and obj==i:
                return answer('p',sender)
            if op=='receiver' and obj==i:
                return answer('p',receiver)
            if op=='to' and (sender,obj)==a:
                return answer('p',receiver)
            if op=='from' and (obj,receiver)==a:
                return answer('p',sender)
            if op=='gift' and (sender,receiver)==a:
                return answer('o',obj)
        raise Reject('missing')
