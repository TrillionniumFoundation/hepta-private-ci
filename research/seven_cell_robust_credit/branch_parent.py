"""Allow a pruned node to preserve the incumbent mapping, or take an existing fixed specialist."""
from collections import defaultdict
from branching import Tree,LOSS
from branch_menu import Policy
from sense_prepare import check


class Alternatives(Tree):
    def __init__(self,api,depth,charge,switch,full):
        super().__init__(api,depth,charge)
        self.width = 8 if full else 2
        self.switch = switch
        self.s = defaultdict(lambda:[0]*(self.width+1))

    def add(self,path,gain):
        keys,mask,parent = path
        check(len(keys)==self.depth and -LOSS<=gain<=LOSS and 0<=mask<256 and mask&3==2 and parent in (0,1),
              "feedback")
        change = 0
        for d in range(self.depth,-1,-1):
            key = keys[:d]
            row = self.s[key]
            row[0] += gain*parent
            for j in range(self.width):
                row[j+1] += gain*(mask>>j&1)
            value = max(row[0],max(row[1:])-self.switch)
            if d!=self.depth:
                self.children[key] += change
                value = self.api.merge(value,self.children[key],0,self.charge)
            # Unseen entries use the zero-cost parent. A seen leaf can have a negative
            # value (all non-parent specialists pay a fixed fee).
            change = value-self.v[key]
            self.v[key] = value

    def scores(self,path):
        keys,mask,parent = path
        out = None
        for d in range(self.depth,-1,-1):
            key = keys[:d]
            row = self.s[key]
            pair = [-self.switch,row[2]-self.switch]
            pair[parent] = max(pair[parent],row[0])
            for j in range(2,self.width):
                a = mask>>j&1
                pair[a] = max(pair[a],row[j+1]-self.switch)
            if out is not None:
                other = self.children[key]-self.v[keys[:d+1]]
                pair = [self.api.merge(f,c+other,0,self.charge) for f,c in zip(pair,out,strict=True)]
            out = pair
        check(max(out)==self.v[()],"best specialist or split")
        return tuple(out)


class Preserving(Policy):
    def __init__(self,api,indices,price,switch,full):
        super().__init__(api,indices,price)
        self.t = Alternatives(api,len(indices),price,switch,full)

    def path(self,f):
        context,mask,parent = f
        return tuple(context[j] for j in self.keys),mask,parent
