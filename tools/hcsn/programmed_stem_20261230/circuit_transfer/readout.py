"""Programmed location candidate service, with a conservative default."""
from compact import load
from wires import visible,read
class LocationCell:
    def __init__(self,lang,policy='frozen'):
        self.lang=lang
        self.weights=load()[lang]['weights']
        self.select(policy)
    def select(self,policy):
        if policy not in self.weights:raise ValueError('unknown policy')
        self.policy=policy
    def rollback(self):
        self.select('frozen')
    def predict(self,tokens):
        if not isinstance(tokens,(list,tuple)) or not all(isinstance(w,str) for w in tokens):
            raise TypeError('expected segmented words')
        view=visible(self.lang,tokens)
        return [(a,b,r) for _,a,b,r in read(self.lang,[view],self.policy,self.weights)]
