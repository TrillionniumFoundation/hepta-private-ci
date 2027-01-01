"""Budgeted rational arithmetic for stored-law scientific calculations."""
from fractions import Fraction as F
import re
import time


def need(condition,message):
    if not condition:
        raise ValueError(message)


class Arithmetic:
    def __init__(self,*,max_operations=60000000,cpu_seconds=170,wall_seconds=195):
        self.operations=0;self.maximum_bits=0;self.maximum_pre_bits=0
        self.max_operations=max_operations;self.cpu_seconds=cpu_seconds;self.wall_seconds=wall_seconds
        self.start_cpu=time.process_time();self.start_wall=time.monotonic()
        self.counts={'parse':0,'add':0,'multiply':0,'divide':0,'compare':0}

    def budget(self):
        need(time.process_time()-self.start_cpu<self.cpu_seconds,'scientific CPU reserve')
        need(time.monotonic()-self.start_wall<self.wall_seconds,'scientific wall reserve')

    def tick(self,kind):
        self.operations+=1;self.counts[kind]+=1
        need(self.operations<=self.max_operations,'bounded exact operations')
        if self.operations%256==0:
            self.budget()

    def check(self,value):
        need(type(value) is F,'exact rational scalar')
        size=max(abs(value.numerator).bit_length(),value.denominator.bit_length())
        self.maximum_bits=max(self.maximum_bits,size)
        need(size<=16384,'rational scalar size')
        return value

    def pre(self,a,b,addition=False):
        self.check(a);self.check(b)
        if addition:
            size=max(abs(a.numerator).bit_length()+b.denominator.bit_length(),
                     abs(b.numerator).bit_length()+a.denominator.bit_length())+1
        else:
            size=abs(a.numerator).bit_length()+abs(b.numerator).bit_length()
        size=max(size,a.denominator.bit_length()+b.denominator.bit_length())
        self.maximum_pre_bits=max(self.maximum_pre_bits,size)
        need(size<=32770,'preoperation integer size')

    def parse(self,text):
        self.tick('parse')
        need(type(text) is str and len(text)<=10000 and
             re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?',text),'canonical rational text')
        need(all(len(x.lstrip('-'))<=4933 for x in text.split('/')),'integer lexical cap')
        value=self.check(F(text));need(str(value)==text,'reduced rational text')
        return value

    def add(self,a,b):
        self.tick('add');self.pre(a,b,True);return self.check(a+b)

    def sub(self,a,b):
        return self.add(a,-b)

    def mul(self,a,b):
        self.tick('multiply');self.pre(a,b);return self.check(a*b)

    def div(self,a,b):
        self.tick('divide');self.check(b);need(b!=0,'nonzero divisor')
        inverse=F(b.denominator,b.numerator);self.pre(a,inverse);return self.check(a*inverse)

    def cmp(self,a,b):
        self.tick('compare');self.pre(a,b,True)
        return (a>b)-(a<b)

    def total(self,values):
        result=F(0)
        for value in values:
            result=self.add(result,value)
        return result

    def summary(self):
        return dict(operations=self.operations,counts=self.counts.copy(),maximum_bits=self.maximum_bits,
            maximum_pre_bits=self.maximum_pre_bits,operation_cap=self.max_operations,
            elapsed_CPU=time.process_time()-self.start_cpu,elapsed_wall=time.monotonic()-self.start_wall)
