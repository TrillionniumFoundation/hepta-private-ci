"""Diagnostic gate: literal support within a short suffix of the visible prefix.
Lookback k admits current and k previous sentences; candidate is still
full-paragraph and the output does not claim causality.
"""
import re
from process_place import clean
from process_place_bounded import predict as proposed

def predict(row,mode='bounded',lookback=1):
    if mode not in ('bounded','own','swapped','shift','local'):
        raise ValueError('short mode')
    if type(lookback) is not int or lookback not in range(4):
        raise ValueError('lookback')
    base=proposed(row,'local')
    if mode=='local':return base
    delta=proposed(row,mode)
    text=list(map(clean,row['sentence_texts']))
    for x,y in zip(base,delta):
        for t,candidate in enumerate(y[1:],1):
            if x[t]!='?' or candidate in ('?','-'):continue
            pat=r'(?<!\w)'+re.escape(candidate)+r'(?!\w)'
            if any(re.search(pat,s) for s in text[max(0,t-1-lookback):t]):
                x[t]=candidate
    return base
