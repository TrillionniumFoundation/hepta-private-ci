"""Counted bounded exact rational operations; no call on import."""
from fractions import Fraction as Q
import re
import shared as S

INPUT_BITS=4096
WORK_BITS=131072

def qwire(value):
    S.need(type(value) is Q,"EXACT_OUTPUT_RATIONAL")
    return {"numerator_hex":hex(value.numerator),"denominator_hex":hex(value.denominator)}

class Arithmetic:
    def __init__(self,due):
        self.due=due;self.counts={};self.peak=0
    def mark(self,name,amount=1):
        self.counts[name]=self.counts.get(name,0)+amount
        return self.counts[name]
    def check(self,value,input_value=False):
        self.due();S.need(type(value) is Q,"EXACT_RATIONAL")
        bits=max(abs(value.numerator).bit_length(),value.denominator.bit_length())
        self.peak=max(self.peak,bits)
        S.need(bits<=(INPUT_BITS if input_value else WORK_BITS),"RATIONAL_SIZE_LIMIT")
        return value
    def parse(self,obj):
        self.mark("rational_input_attempted")
        self.due()
        S.need(type(obj) is dict and set(obj)=={"numerator","denominator"},"RATIONAL_WIRE")
        n,d=obj["numerator"],obj["denominator"]
        S.need(type(n) is str and type(d) is str and len(n)<=1234 and len(d)<=1234 and
               re.fullmatch(r"-?(?:0|[1-9][0-9]*)",n) and n!="-0" and
               re.fullmatch(r"[1-9][0-9]*",d),"CANONICAL_DECIMAL_WIRE")
        nn,dd=int(n),int(d)
        S.need(max(abs(nn).bit_length(),dd.bit_length())<=INPUT_BITS,"INPUT_BIT_CAP")
        x=Q(nn,dd);S.need(x.numerator==nn and x.denominator==dd,"REDUCED_ORIGINAL_INPUT")
        self.check(x,True);S.need(self.mark("rational_input_completed")<=5017,"INPUT_PARSE_CAP")
        return x
    def vector(self,obj):
        S.need(type(obj) is list and len(obj)==12,"TWELVE_COORDINATES")
        return tuple(self.parse(x) for x in obj)
    def op(self,name,x,y,stage="aux"):
        self.mark(stage+"_"+name+"_attempted");self.due()
        if name=="add":z=x+y
        elif name=="sub":z=x-y
        elif name=="mul":z=x*y
        elif name=="div":S.need(y!=0,"NONZERO_DENOMINATOR");z=x/y
        else:raise ValueError("UNKNOWN_EXACT_OPERATION")
        self.check(z);self.mark(stage+"_"+name+"_completed");return z
    def add(self,x,y,stage="aux"):return self.op("add",x,y,stage)
    def sub(self,x,y,stage="aux"):return self.op("sub",x,y,stage)
    def mul(self,x,y,stage="aux"):return self.op("mul",x,y,stage)
    def div(self,x,y,stage="aux"):return self.op("div",x,y,stage)
    def row(self,row,point,stage):
        self.mark("rows_attempted");self.mark(stage+"_rows_attempted");self.due()
        S.need(len(point)==12 and len(row[2])==12,"ROW_DIMENSION")
        value=Q(0)
        for x,y in zip(row[2],point):value=self.add(value,self.mul(x,y,"row"),"row")
        value=self.add(row[1],value,"row")
        S.need(self.mark("rows_completed")<=50407,"ROW_COUNT_CAP")
        self.mark(stage+"_rows_completed");return value
    def independent_row(self,row,point):
        self.mark("rows_attempted");self.mark("final_rows_attempted");self.due()
        S.need(len(point)==12 and len(row[2])==12,"FINAL_ROW_DIMENSION")
        value=Q(0)
        for j in range(11,-1,-1):value=self.add(value,self.mul(row[2][j],point[j],"row"),"row")
        value=self.add(value,row[1],"row")
        S.need(self.mark("rows_completed")<=50407,"ROW_COUNT_CAP")
        self.mark("final_rows_completed");return value
    def snapshot(self):
        return {"counts":dict(self.counts),"observed_rational_bit_peak":self.peak,
                "input_bits_cap":INPUT_BITS,"working_bits_cap":WORK_BITS,
                "count_scope":"explicit logical attempts/completions; not Fraction internals, gcd, interpreter or all auxiliary expressions",
                "unreturned_operation_after_abrupt_exit":"UNKNOWN"}
