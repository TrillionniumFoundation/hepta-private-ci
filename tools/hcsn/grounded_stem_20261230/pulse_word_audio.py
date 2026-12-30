"""Closed alphabet on the frozen isolated-word PCM recognizer. No authorization or playback."""
from math import isfinite
if __package__:
    from . import pulse_word as p
else:
    import pulse_word as p
from tools.hcsn.grounded_stem_20261230 import receipt_audio as base


def decision(label,margin):
    """Use integer millionths of the existing recognizer's absolute geometric margin."""
    if type(label) is not int or label not in (1,4) or type(margin) not in (int,float) or not isfinite(margin) or not 0<=margin<=1:
        return "?"
    numerator,denominator=float(margin).as_integer_ratio()
    m=(p.SCALE*numerator)//denominator
    y=p.run(p.core(1,False),"symbol",[label,m])["values"][0]
    return str(y) if y in (1,4) else "?"


def _recognize(pcm):
    if type(pcm) is not bytes or not pcm or len(pcm)%2:
        return None,0.
    return base.recognize(pcm)


def plain(pcm):
    label,_=_recognize(pcm)
    return str(label) if label in (1,4) else "?"


def symbol(pcm):
    """Raw mono 16 kHz s16le bytes for ONE isolated, externally segmented input."""
    return decision(*_recognize(pcm))


def packet(segments,count=21,check=True):
    """In-memory only. No retiming, segmentation, playback, authorization or correction."""
    p.need(type(count) is int and 1<=count<=p.MAX_DIGITS and type(check) is bool,"count or check")
    if not isinstance(segments,(list,tuple)) or len(segments)!=5*(count+int(check)):
        return None
    return p.read("".join(symbol(x) for x in segments),count,check)
