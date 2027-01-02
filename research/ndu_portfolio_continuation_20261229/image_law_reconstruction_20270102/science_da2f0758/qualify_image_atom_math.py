"""Finite synthetic checks only; never loads model or private image bytes."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import signal
import struct
import sys
import time

import image_atom_math as m


def main():
    if len(sys.argv)!=2:raise ValueError("one fresh control output directory")
    out=Path(sys.argv[1]);out.mkdir(mode=0o700,parents=False,exist_ok=False)
    def alarm(_s,_f):raise TimeoutError("45-second synthetic qualification")
    signal.signal(signal.SIGALRM,alarm);signal.alarm(45);start=time.monotonic()
    checks=[]; runs=[]
    def check(name,ok):
        if not ok:raise AssertionError(name)
        checks.append(name)
    def word(value):return struct.unpack("<Q",struct.pack("<d",value))[0]
    def fraction(value):return Fraction(int(value["numerator"]),int(value["denominator"]))
    sentinels=[(0,0),(1<<63,0),(1,1),((1<<63)|1,-1),
        (0x0010000000000000,1<<52),(0x3ff0000000000000,m.UNIT),
        (0xbff0000000000000,-m.UNIT)]
    for bits,expected in sentinels:check("scaled word "+hex(bits),m._scaled(bits,m.fresh_work())==expected)
    for value in (True,-1,1<<64,1.0,0x7ff0000000000000,0x7ff8000000000000):
        try:m._scaled(value,m.fresh_work())
        except ValueError:checks.append("invalid scalar rejected "+repr(value))
        else:raise AssertionError("invalid scalar accepted")
    for bits in (word(-1.0),word(1.0000000000000002)):
        try:m._positive(bits,m.fresh_work())
        except ValueError:checks.append("square support rejected "+hex(bits))
        else:raise AssertionError("square support accepted")
    for value,atom in ((0.0,-.25),(1.0,-1.25)):
        w=m.fresh_work();pixels=(word(value),)*(64*784);loss=(word(value),)*64
        a=m.analyze(pixels,pixels,loss,loss,(word(atom),)*64,loss,w)
        check("exact atom mean "+str(value),fraction(a["image_atom_mean"])==Fraction(atom))
        check("zero exact variance "+str(value),fraction(a["image_atom_variance"])==0)
        check("exact two row reductions "+str(value),all(fraction(x)==0 for x in a["maximum_absolute_reduction_errors"].values()))
        check("zero historical difference "+str(value),fraction(a["maximum_absolute_historical_torch_loss_difference"])==0)
        check("complete counted words "+str(value),w["binary64_word_decodes_completed"]==100608)
        check("complete counted sums "+str(value),w["pixel_integer_additions"]==100352 and w["exact_pixel_row_sums_completed"]==128)
        check("complete atom costs "+str(value),w["atom_integer_square_terms"]==64 and w["atom_integer_additions"]==128)
        check("local accumulator bounds "+str(value),w["maximum_observed_row_accumulator_bits"]<=1084 and w["maximum_observed_atom_accumulator_bits"]<=2155)
        runs.append(dict(synthetic_square=value,work=w))
    source=Path(m.__file__).read_bytes();control=Path(__file__).read_bytes()
    result=dict(schema="hepta.image-atom-synthetic-qualification.v1",python=sys.version,
        math_source=dict(bytes=len(source),sha256=hashlib.sha256(source).hexdigest()),
        control_source=dict(bytes=len(control),sha256=hashlib.sha256(control).hexdigest()),
        checks=checks,passed=len(checks),failed=0,synthetic_runs=runs,
        real_image_input_reads=0,model_imports=0,model_forwards=0,ndu_roots=0,
        elapsed_seconds=time.monotonic()-start)
    (out/"RESULT.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    signal.alarm(0);print(json.dumps(dict(passed=len(checks),failed=0,elapsed_seconds=result["elapsed_seconds"])))


if __name__=="__main__":main()
