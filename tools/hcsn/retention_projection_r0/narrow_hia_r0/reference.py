"""Exact u64-domain reference for the 40/96/0-byte retention profile."""
MIN_BITS=0x3F80000000000000
MAX_BITS=0x3FEFC00000000000
ONE_BITS=0x3FF0000000000000
D=1<<59
BAD_INPUT=0xFFFFFFFF
BUDGET_ERROR=0xFFFFFFFC

def numerator(bits):
    if type(bits) is not int or not MIN_BITS<=bits<=MAX_BITS:
        raise ValueError("normal narrowed probability word")
    return ((1<<52)+(bits%(1<<52))) << ((bits>>52)-1016)

def evaluate(source,output,workspace):
    if not all(type(x) is bytes for x in (source,output,workspace)):
        raise ValueError("exact immutable buffer snapshots")
    if (len(source),len(output),len(workspace))!=(40,96,0):
        return BAD_INPUT,output,workspace
    magic,version,parent,candidate,denominator=[
        int.from_bytes(source[i:i+8],"little") for i in range(0,40,8)]
    if (magic!=int.from_bytes(b"RETAIN01","little") or version!=1
            or not MIN_BITS<=parent<=MAX_BITS or not 0<=candidate<=ONE_BITS
            or not 2<=denominator<=(1<<32)-1):
        return BAD_INPUT,output,workspace
    p=numerator(parent)
    lower=p-p//denominator
    upper=p+(D-p)//denominator
    lo,hi,count=MIN_BITS,parent,0
    while lo<hi:
        if count>=55:return BUDGET_ERROR,output,workspace
        middle=lo+(hi-lo)//2
        if numerator(middle)>=lower:hi=middle
        else:lo=middle+1
        count+=1
    minimum=lo
    lo,hi=parent,MAX_BITS
    while lo<hi:
        if count>=110:return BUDGET_ERROR,output,workspace
        middle=lo+(hi-lo+1)//2
        if numerator(middle)<=upper:lo=middle
        else:hi=middle-1
        count+=1
    maximum=lo
    selected=max(minimum,min(candidate,maximum))
    result=[int.from_bytes(b"RETOUT01","little"),1,parent,candidate,selected,minimum,maximum,
            denominator-1,denominator,lower,upper,count]
    return 96,b"".join(x.to_bytes(8,"little") for x in result),workspace
