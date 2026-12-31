"""Manufactured inputs only. No examination content or grading keys required."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from protocol import *
from rules import smoke,convert
from predict import run
from judge import counts,reference


def test(work):
    for task in PHASES:lock(work,task)
    a=["2","3",None]
    b=["2","4","5"]
    assert counts(a,b,range(3))["net"]==-3
    assert reference("primary",dict(A="1",B="2",C="3",D="4",answer="B"))=="2"
    assert reference("challenge",dict(final_answer=[r"\frac{6}{2}"],error=None,is_multiple_answer=False))=="3"
    assert reference("challenge",dict(final_answer=["5","6"])) is None
    q=["等差數列中,a_1=13,d=4,求a_5", "等比数列中,a_1=3,a_2=6,求S_4",
       "集合A=\\{1,2,4,7\\},B=\\{2,5,7,8\\},则A\\cap B中元素的个数为",
       "一个工人记录了12次，问这些观测的误差分布。"]
    out,receipt=run(work,"primary",q)
    assert out["symbolic"]==out["formula"] and out["symbolic"][1:]==["45","2",None]
    assert out["converted_symbolic"][0]=="29"
    assert out[PRIMARY]==out["baseline_formula"]
    return dict(arithmetic_test=True,source_rows_read=0,arms=len(ARMS),manufactured_inputs=len(q),status="ok")


if __name__=="__main__":
    print(display(test(Path(sys.argv[1]).resolve())).decode(),end="")
