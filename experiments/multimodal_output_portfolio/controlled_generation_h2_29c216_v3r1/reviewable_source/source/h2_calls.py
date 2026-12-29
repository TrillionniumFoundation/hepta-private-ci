"""Complete request/return retention with primary error preservation."""
import re


def keep(retain,label,value):
    if not callable(retain):raise TypeError('Durable caller retention required')
    receipt=retain(label,value)
    if (type(receipt) is not dict or receipt.get('durable') is not True
        or type(receipt.get('sequence')) is not int or receipt['sequence']<1
        or re.fullmatch(r'[0-9a-f]{64}',receipt.get('sha256','')) is None):
        raise ValueError('No compute after missing complete durable ACK')
    return receipt


def call(retain,label,fn,*args,**kwargs):
    keep(retain,label+'.request',{'args':args,'kwargs':kwargs})
    try:value=fn(*args,**kwargs)
    except BaseException as error:
        try:keep(retain,label+'.failure',{'type':type(error).__name__,'message':str(error)})
        except BaseException as secondary:error.add_note('Retention also failed: '+repr(secondary))
        raise
    keep(retain,label+'.return',value)
    return value
