"""Finite arithmetic and complete-model checks for the independent enclosure."""
import json, random, sys, time, hashlib
from decimal import Decimal, Context, ROUND_HALF_EVEN, getcontext
from fractions import Fraction
from pathlib import Path
from interval_forward import Interval as I, phi, objective, Q, PARAMETERS, D, HEADS
from interval_forward import PHI_TAIL, PRECISION

checks = 0
def require(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)

def encloses(interval, exact, label):
    exact = Fraction(exact)
    require(Fraction(interval.lo) <= exact <= Fraction(interval.hi), label)

def main():
    started = time.perf_counter_ns()
    rng = random.Random(2026122780)
    # Extreme magnitudes, near-zero cancellation, and both signs; exact Fraction
    # arithmetic is separate from the directed-decimal implementation.
    values = [Fraction(0), Fraction(1,3), Fraction(-1,7), Fraction(2**63-1,2**40),
              Fraction(-2**63,2**40),Fraction(1,10**80),Fraction(10**80,3)]
    values += [Fraction(rng.randint(-10**12,10**12),rng.randint(1,10**12)) for _ in range(36)]
    for a in values:
        x = I.ratio(a.numerator,a.denominator)
        encloses(x,a,"ratio")
        encloses(-x,-a,"negation")
        encloses(x.square(),a*a,"square")
        for b in values:
            y = I.ratio(b.numerator,b.denominator)
            encloses(x+y,a+b,"sum")
            encloses(x-y,a-b,"difference")
            encloses(x*y,a*b,"product")
            if b:
                encloses(x/y,a/b,"division")
    cross = I(Decimal("-2.125"),Decimal("3.75"))
    encloses(cross.square(),0,"crossing-zero square minimum")
    encloses(cross.square(),Fraction(15,4)**2,"crossing-zero square maximum")
    # An unrelated application's default Decimal precision cannot narrow bounds.
    old_precision = getcontext().prec
    getcontext().prec = 6
    try:
        x = I.ratio(10**60+1,7)
        encloses(-x,-Fraction(10**60+1,7),"context-independent negation")
    finally:
        getcontext().prec = old_precision
    for a in [Fraction(0),Fraction(1,10**20),Fraction(1,3),Fraction(2),Fraction(10000)]:
        root = I.ratio(a.numerator,a.denominator).sqrt()
        require(Fraction(root.lo)**2 <= a <= Fraction(root.hi)**2,"sqrt rational sandwich")
    high = Context(prec=260,rounding=ROUND_HALF_EVEN)
    for raw in ("-100","-2","-0.75","-0.000000000000000000000000000001","0","0.0001","0.75","2","10"):
        x = Decimal(raw)
        out = I(x).exp()
        estimate = high.exp(x)
        require(out.lo <= high.next_minus(estimate) and out.hi >= high.next_plus(estimate),
                "exp 260-digit inner enclosure")
    phi_points = ("-0.75","-0.25","-1e-30","0","1e-30","0.25","0.75")
    for raw in phi_points:
        x = Decimal(raw)
        out = phi(I(x))
        if not x:
            encloses(out,1,"phi at zero")
        else:
            numerator = high.subtract(Decimal(1),high.exp(x.copy_negate()))
            estimate = high.divide(numerator,x)
            require(out.lo <= high.next_minus(estimate) and out.hi >= high.next_plus(estimate),
                    "phi against independent quotient at 260 digits")
    rejected = False
    try:
        phi(I(Decimal("0.75000000001")))
    except ValueError:
        rejected = True
    require(rejected,"phi tail-domain refusal")
    require(PHI_TAIL < Decimal("1e-99"),"fixed series remainder")

    # Full seven-head constant model: the continuous objective is exactly 7/2.
    parameters = [0]*PARAMETERS
    head_start = D*32+D+2*4*(D*D+D)
    for family in range(7):
        begin = head_start+family*(4*D+4)+4*D
        parameters[begin:begin+4] = [Q//2]*4
    first = objective(parameters,[(0,[0]*32)],[Q//2]*256,[[0]*HEADS])
    bound = first["loss"]
    encloses(I(bound["lower"],bound["upper"]),Fraction(7,2),"complete constant seven-head loss")

    # Input/readout identity paths; all recurrent output weights are exactly zero.
    # The exact nonconstant loss is derived directly from the 32 event inputs.
    parameters = [0]*PARAMETERS
    for row in range(D):
        parameters[row*32+(row%32)] = Q
    for family in range(7):
        begin = head_start+family*(4*D+4)
        for head in range(4):
            parameters[begin+head*D+(family*4+head)] = Q
    rows, targets, expected = [], [], Fraction(0)
    for event in range(3):
        features = [((column+2*event)%13-6)*Q//16 for column in range(32)]
        target = [((h+event)%5-2)*Q//32 for h in range(HEADS)]
        rows.append((int(event==1),features));targets.append(target)
        expected += sum((Fraction(features[h]-target[h],Q)**2 for h in range(HEADS)),Fraction(0))
    expected /= 2*len(rows)
    second = objective(parameters,rows,[Q//2]*256,targets)
    bound = second["loss"]
    encloses(I(bound["lower"],bound["upper"]),expected,"complete identity seven-head loss")
    for row,(_,features) in zip(second["heads"],rows):
        for at,bound in enumerate(row):
            encloses(I(bound["lower"],bound["upper"]),Fraction(features[at],Q),"identity head")
    result = {"schema":"hepta.interval-forward-preflight.v1","passed":True,
        "assertions":checks,"precision_decimal_digits":PRECISION,"phi_tail_upper":str(PHI_TAIL),
        "constant_model_loss":first["loss"],"identity_model_exact_loss":str(expected),
        "identity_model_loss":second["loss"],"full_model_evaluations":2,
        "events_evaluated":4,"elapsed_ns":time.perf_counter_ns()-started,
        "python":sys.version,"source_sha256":hashlib.sha256(Path(__file__).with_name("interval_forward.py").read_bytes()).hexdigest(),
        "scope":"Arithmetic and closed-form full-model verification; no training or held-out task measurement."}
    return result

if __name__=="__main__":
    result=main()
    text=json.dumps(result,indent=2,sort_keys=True)+"\n"
    if len(sys.argv)>1:
        Path(sys.argv[1]).write_text(text)
    print(text,end="")
