"""Bounded returned-value arithmetic for saved evidence; no exp/log or model imports."""
from fractions import Fraction as F

BITS=16384
GRID=1<<160
CAPS={"fraction_operations":8000000,"integer_operations":32000000,
      "input_integer_checks":64000000}


def need(value,code):
    if not value:
        raise ValueError(code)


def record(value):
    need(type(value) is F,"fraction_record_type")
    return {"numerator_hex":hex(value.numerator),"denominator_hex":hex(value.denominator)}


def pair_record(value):
    return {"lo":record(value[0]),"hi":record(value[1])}


class Work:
    def __init__(self,checkpoint,caps=None):
        need(callable(checkpoint),"saved_error_checkpoint")
        self.checkpoint=checkpoint
        self.caps=dict(CAPS if caps is None else caps)
        need(set(self.caps)==set(CAPS) and all(type(v) is int and 0<v<=CAPS[k]
             for k,v in self.caps.items()),"no_implicit_arithmetic_cap_increase")
        self.attempted=dict.fromkeys(CAPS,0);self.returned=dict.fromkeys(CAPS,0)
        self.maximum_fraction_bits=self.maximum_integer_bits=0
        self.first_failure=None
        checkpoint()

    def start(self,key):
        if sum(self.attempted.values())%4096==0:self.checkpoint()
        self.attempted[key]+=1
        if self.attempted[key]>self.caps[key]:
            self.reject("arithmetic_operation_cap",key)

    def reject(self,code,detail):
        if self.first_failure is None:
            self.first_failure={"code":code,"detail":detail}
        raise ValueError(code+":"+str(detail))

    def integer(self,value,bits=BITS):
        self.start("input_integer_checks")
        need(type(value) is int and type(bits) is int and 0<bits<=BITS,"exact_integer_type_and_cap")
        length=abs(value).bit_length()
        self.maximum_integer_bits=max(self.maximum_integer_bits,length)
        if length>bits:self.reject("checked_integer_bit_cap",{"bits":length,"cap":bits})
        self.returned["input_integer_checks"]+=1
        return value

    def operation(self,kind,a,b=None):
        self.start("fraction_operations")
        need(type(a) in (int,F) and (b is None or type(b) in (int,F)),"fraction_operands")
        if kind=="ratio":
            need(type(a) is type(b) is int and b>0,"positive_fraction_denominator")
            value=F(a,b)
        elif kind=="add":value=a+b
        elif kind=="sub":value=a-b
        elif kind=="mul":value=a*b
        elif kind=="div":
            need(b!=0,"nonzero_fraction_divisor");value=a/b
        else:raise ValueError("registered_fraction_operation")
        need(type(value) is F,"Fraction_return_not_float_or_int")
        length=max(abs(value.numerator).bit_length(),value.denominator.bit_length())
        self.maximum_fraction_bits=max(self.maximum_fraction_bits,length)
        if length>BITS:self.reject("fraction_bit_cap",{"bits":length,"cap":BITS})
        self.returned["fraction_operations"]+=1
        return value

    def ratio(self,n,d=1):
        self.integer(n);self.integer(d)
        return self.operation("ratio",n,d)

    def add(self,a,b):return self.operation("add",a,b)
    def sub(self,a,b):return self.operation("sub",a,b)
    def mul(self,a,b):return self.operation("mul",a,b)
    def div(self,a,b):return self.operation("div",a,b)
    def absolute(self,a):return self.mul(a,-1) if a<0 else a

    def iop(self,kind,a,b):
        self.start("integer_operations")
        need(type(a) is type(b) is int,"integer_operation_operands")
        if kind=="add":result=a+b
        elif kind=="sub":result=a-b
        elif kind=="mul":result=a*b
        elif kind=="shl":
            need(0<=b<=BITS,"bounded_integer_shift");result=a<<b
        elif kind=="divmod":
            need(b>0,"positive_integer_divisor");result=divmod(a,b)
        else:raise ValueError("registered_integer_operation")
        for value in result if type(result) is tuple else (result,):
            self.integer(value)
        self.returned["integer_operations"]+=1
        return result

    def isum(self,values):
        result=0
        for value in values:result=self.iop("add",result,value)
        return result

    def saved(self,value,bits=8192,dyadic=False):
        need(type(value) is dict and set(value)=={"numerator_hex","denominator_hex"},
             "canonical_saved_fraction_fields")
        parts=[]
        for key in ("numerator_hex","denominator_hex"):
            text=value[key]
            need(type(text) is str and 0<len(text)<=bits//4+4,"bounded_saved_fraction_text")
            number=int(text,16)
            need(hex(number)==text,"canonical_saved_hex_integer")
            parts.append(self.integer(number,bits))
        n,d=parts
        need(d>0 and (not dyadic or d&(d-1)==0),"saved_positive_dyadic_denominator")
        result=self.ratio(n,d)
        need(result.numerator==n and result.denominator==d,"saved_fraction_is_reduced")
        return result

    def grid(self,value,positive=False):
        need(type(value) is dict and set(value)=={"lo","hi","denominator_power"}
             and type(value["denominator_power"]) is int and value["denominator_power"]==160,
             "original_160_bit_interval_record")
        out=[]
        for key in ("lo","hi"):
            text=value[key]
            need(type(text) is str and 0<len(text)<=1235,"bounded_saved_interval_decimal")
            integer=int(text)
            need(str(integer)==text,"canonical_saved_decimal_integer")
            out.append(self.integer(integer,4096))
        need(out[0]<=out[1] and (not positive or out[0]>0),"ordered_saved_interval_positive_lower")
        return tuple(out)

    def pair(self,value):
        need(type(value) is dict and set(value)=={"lo","hi"},"saved_fraction_interval")
        lo,hi=(self.saved(value[k],4096,True) for k in ("lo","hi"))
        need(lo<=hi and GRID%lo.denominator==GRID%hi.denominator==0,"saved_160_grid_fraction_bounds")
        return lo,hi

    def project(self,value):
        need(type(value) is F and max(abs(value.numerator).bit_length(),
             value.denominator.bit_length())<=4096,"bounded_MAC_projection_operand")
        scaled=self.iop("mul",value.numerator,GRID)
        low,remainder=self.iop("divmod",scaled,value.denominator)
        high=self.iop("add",low,int(remainder!=0))
        return low,high

    def report(self):
        return {"caps":dict(self.caps),"attempted":dict(self.attempted),"returned":dict(self.returned),
            "maximum_checked_fraction_bits":self.maximum_fraction_bits,
            "maximum_checked_integer_bits":self.maximum_integer_bits,
            "returned_value_bit_cap":BITS,"first_failure":self.first_failure,
            "scope":"Registered Fraction-returning and integer arithmetic operations plus explicit integer checks. Python comparisons, parsing, gcd internals, hashing and codec work are process costs, not these counters."}
