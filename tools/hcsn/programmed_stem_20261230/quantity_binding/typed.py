"""Typed nodes: quantities have no host-side numeric implementation."""
from dataclasses import dataclass
from observe import need
Z=(0,)*6
@dataclass
class Node:
    i:int
    a:str

class Graph:
    def __init__(self,f):
        self.values={}
        self.dims={}
        self.facts=[]
        self.axes={}
        self.f=f
        self.last=0
        self.steps=0
    def dim(self,a):
        if a=="R":return Z
        if a=="E":return tuple(x+y for x,y in zip(self.dim("W"),self.dim("T")))
        if a not in self.axes:self.axes[a]=len(self.axes)
        need(len(self.axes)<=6,"dimensions")
        return tuple(int(i==self.axes[a]) for i in range(6))
    def new(self,a=None):
        self.last+=1
        if a:self.dims[self.last]=self.dim(a)
        return Node(self.last,a)
    def put(self,x,a="R"):
        y=self.new(a)
        self.values[y.i]=(x,self.dim(a))
        return y
    def bind(self,r,a,b,c):
        self.facts.append((r,a.i,b.i,c.i))
    def op(self,r,a,b,axis):
        v=self.new(axis)
        self.bind(r,a,b,v)
        return v
    def measured(self,x,a,scale):
        p=self.put(x,a)
        scale=self.f.scale(scale)
        if scale!="1":p=self.op(14,p,self.put(scale),a)
        return p
    def value(self,t):
        return self.measured(t.text,t.axis,t.scale)
    def equal(self,a,b):
        self.bind(0,a,self.put("0",a.a),b)
    def move(self,a,b,direction=1):
        need(a.a==b.a,"dimension")
        self.steps+=1
        return self.op(4 if direction==1 else 5,a,b,a.a)
    def scale(self,x,k):
        need(k.a=="R","scalar")
        self.steps+=1
        return self.op(10,x,k,x.a)
    def strip(self,x,scale="1"):
        return self.op(7,x,self.put(scale,x.a),"R")
    def times(self,x,n,scale="1"):
        rate=self.op(7,x,self.put(scale,n.a),None)
        self.steps+=1
        return self.op(6,rate,n,x.a)
    def share(self,x,n,scale="1"):
        factor=self.strip(n,scale)
        per=self.new(x.a)
        self.bind(6,per,factor,x)
        self.steps+=1
        return per
    def count(self,amount,one):
        need(amount.a==one.a,"count_unit")
        scalar=self.op(3,amount,one,"R")
        self.steps+=1
        return self.op(2,scalar,self.put("1","N"),"N")
    def finish(self,x,goal):
        if goal:
            axis,f=goal
            need(x.a==axis,"target")
            factor=self.f.scale(f)
            if factor!="1":x=self.op(3,x,self.put(factor),axis)
        return self.values,self.facts,x.i,self.dims
