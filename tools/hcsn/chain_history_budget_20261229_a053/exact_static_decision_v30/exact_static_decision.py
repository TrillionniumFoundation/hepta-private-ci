"""Exact K=1, h=0, uniform-prior decision reference; no production binding."""
from dataclasses import dataclass
import struct
Q=65536
MAX_CURSOR=2**32-1
@dataclass(frozen=True)
class State:
    p:int
    cursor:int
    delta:int
def validate(s):
    if not isinstance(s,State):raise ValueError("state type")
    if any(type(x) is not int for x in (s.p,s.cursor,s.delta)):raise ValueError("exact integer fields")
    if not 0<s.p<Q:raise ValueError("p range")
    if not 0<=s.cursor<=MAX_CURSOR:raise ValueError("cursor range")
    if abs(s.delta)>s.cursor or (s.cursor-s.delta)%2:raise ValueError("unreachable count state")
    return s
def initial(p):return validate(State(p,0,0))
def advance(s,observed):
    validate(s)
    if type(observed) is not int or observed not in (-1,1):raise ValueError("signed observation")
    if s.cursor==MAX_CURSOR:raise ValueError("cursor exhausted")
    return validate(State(s.p,s.cursor+1,s.delta+observed))
def decision(s):
    validate(s);product=(2*s.p-Q)*s.delta
    if not -(2**63)<=product<2**63:raise ValueError("i64 overflow")
    return 1 if product>0 else -1
def encode(s):
    validate(s)
    return struct.pack("<4sIIq",b"BSC1",s.p,s.cursor,s.delta)
def decode(raw,expected_p):
    if type(raw) is not bytes or len(raw)!=20:raise ValueError("exact state extent")
    magic,p,cursor,delta=struct.unpack("<4sIIq",raw)
    if magic!=b"BSC1":raise ValueError("state version")
    if type(expected_p) is not int or p!=expected_p:raise ValueError("fixed parameter binding")
    return validate(State(p,cursor,delta))
