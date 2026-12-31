"""Certified stationary moments for one fixed, centered saturated field."""
from fractions import Fraction as F
import hashlib
import json
import math
import time
from types import MappingProxyType

D = F(8, 25)
EPSILON = F(1, 10)
LENGTH = F(16)
RESET = F(17, 20)
REFRACTORY = F(1, 5)
DEGREE = 32
GRID = 1 << 192
MAX_WIDTH = F(1, 4)
C_BOX = (F(-7, 10), F(-1, 4))
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
LIMITS = {"solves": 10, "steps": 1477, "field_transform_terms": 51051,
          "coefficient_rounds": 94528, "recurrence_products": 1364748,
          "residual_products": 2047122, "queries": 13}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def real(value):
    if isinstance(value, (bool, complex)):
        raise ValueError("A finite real scalar is required")
    return F(value)


def nearest(value):
    value = F(value)
    q, r = divmod(value.numerator * GRID, value.denominator)
    if 2*r > value.denominator or (2*r == value.denominator and q % 2):
        q += 1
    return F(q, GRID)


def upward(value):
    value = F(value)
    return F(-((-value.numerator * GRID) // value.denominator), GRID)


def evaluate(coefficients, x):
    result = F(0)
    for coefficient in reversed(coefficients):
        result = result*x + coefficient
    return result


def antiderivative(coefficients, x):
    result = F(0)
    for k in reversed(range(len(coefficients))):
        result = result*x + coefficients[k]/(k+1)
    return result*x


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, (dict, MappingProxyType)):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


class Budget:
    def __init__(self, seconds=180, hook=None):
        self.started = time.perf_counter()
        self.seconds = seconds
        self.hook = hook
        self.counts = {key: 0 for key in LIMITS}
        self.runs = []
        self.progress = {}
        self.rejections = []

    def tick(self, key, amount=1):
        elapsed = time.perf_counter()-self.started
        if elapsed > self.seconds or self.counts[key]+amount > LIMITS[key]:
            self.rejections.append(dict(operation=key, amount=amount,
                previous=self.counts[key], elapsed=elapsed))
            if elapsed > self.seconds:
                raise TimeoutError("Fixed stationary-rate scientific budget")
            raise RuntimeError("Fixed operation budget: "+key)
        self.counts[key] += amount

    def emit(self, kind, record):
        if self.hook is not None:
            self.hook(kind, wire(record))


def transform(coefficients, origin, slope, budget):
    output = []
    for k in range(21):
        budget.tick("field_transform_terms", 21-k)
        output.append((-slope)**k*sum((coefficients[j]*math.comb(j, k)
            *origin**(j-k) for j in range(k, 21)), F(0)))
        budget.progress["transformed_prefix"] = tuple(output)
    return tuple(output)


def prepare(pieces, field_error, budget, label):
    """Caller supplies a proof of |g_ideal|<=1 and the uniform field error."""
    field_error = real(field_error)
    require(0 <= field_error <= F(1, 10**12), "Field error outside contract")
    require(1 <= len(pieces) <= 157, "Fixed field piece count")
    owned = []
    previous, previous_value = F(0), None
    for piece in pieces:
        left, right = real(piece["left"]), real(piece["right"])
        coefficients = tuple(real(v) for v in piece["coefficients"])
        width = right-left
        require(len(coefficients) == 21 and left == previous
                and 0 < width <= LENGTH, "Invalid complete field coverage")
        require(width.denominator & (width.denominator-1) == 0
                and width.numerator & (width.numerator-1) == 0,
                "Field widths must be dyadic powers")
        require(width >= F(1, 128) and (left/width).denominator == 1,
                "Field cell geometry outside fixed source")
        if previous_value is not None:
            require(coefficients[0] == previous_value, "Field is not continuous")
        previous, previous_value = right, sum(coefficients, F(0))
        owned.append((left, right, coefficients))
    require(previous == LENGTH, "Field must end at 16")
    terminal = previous_value
    records = []
    for left, right, coefficients in reversed(owned):
        count = 1
        while (right-left)/count > MAX_WIDTH:
            count *= 2
        width = (right-left)/count
        for j in range(count):
            x_right = right-j*width
            budget.progress = dict(phase="prepare", label=label, left=x_right-width,
                right=x_right, transformed_prefix=())
            local = list(transform(coefficients, (x_right-left)/(right-left),
                                   width/(right-left), budget))
            local[0] -= terminal
            centered = tuple(EPSILON*v/D for v in local)
            record = MappingProxyType(dict(left=x_right-width, right=x_right,
                centered_over_D=centered))
            records.append(record)
            budget.emit("prepared_cell", dict(label=label, index=len(records)-1,
                record=dict(record)))
    require(len(records) == (64 if label == "constant" else 157),
            "Unregistered prepared field step count")
    result = MappingProxyType(dict(label=label, cells=tuple(records),
        field_error=field_error, terminal=terminal,
        kappa=2*EPSILON*field_error*LENGTH/D))
    budget.emit("field_prepared", dict(label=label, cells=len(records),
        field_error=field_error, terminal=terminal))
    return result


def constant_field(budget):
    return prepare([dict(left=0, right=16, coefficients=[F(0)]*21)],
                   F(0), budget, "constant")


def financial_field(raw, budget):
    require(hashlib.sha256(raw).hexdigest() == FIELD_SHA, "Frozen FIELD identity")
    data = json.loads(raw)
    require(data["status"] == "accepted" and data["degree"] == 20
            and len(data["patches"]) == 157, "Frozen FIELD structure")
    pieces = []
    for patch in data["patches"]:
        q = tuple(real(v) for v in patch["q_coefficients"])
        require(len(q) == 19 and patch["status"] == "accepted", "Field patch shape")
        left_value = real(patch["left_node"]["value"])
        right_value = real(patch["right_node"]["value"])
        coefficients = [F(0)]*21
        coefficients[0] = left_value
        coefficients[1] = right_value-left_value
        for j, v in enumerate(q):
            coefficients[j+1] += v
            coefficients[j+2] -= v
        require(sum(coefficients, F(0)) == right_value, "Endpoint representation")
        pieces.append(dict(left=patch["left"], right=patch["right"],
                           coefficients=coefficients))
    require(max(real(row["error_terms"]["total"]) for row in data["patches"])
            == real(data["maximum_error"]), "Saved field maximum")
    return prepare(pieces, real(data["maximum_error"]), budget, "financial")


def solve(field, c, budget):
    c = real(c)
    require(C_BOX[0] <= c <= C_BOX[1], "Tail drift outside declared negative box")
    require(c + 2*EPSILON*(1+field["field_error"]) < 0,
            "Nonpositive-flow proof not available")
    budget.tick("solves")
    run = dict(index=len(budget.runs), field=field["label"], c=c, status="started",
               start_counts=dict(budget.counts), completed_steps=0)
    budget.runs.append(run)
    budget.emit("solve_started", run)
    r0, z0 = -1/c, 1/c**2
    er, ez = F(0), F(0)
    steps = []
    try:
        for index, cell in enumerate(field["cells"]):
            budget.tick("steps")
            width = cell["right"]-cell["left"]
            h = list(cell["centered_over_D"])
            h[0] += c/D
            r, z = [r0], [z0]
            progress = dict(phase="recurrence", run=run["index"], step=index,
                left=cell["left"], right=cell["right"], h=tuple(h),
                r_prefix=tuple(r), z_prefix=tuple(z), incoming_r_error=er,
                incoming_z_error=ez, residual_r_prefix=(), residual_z_prefix=())
            budget.progress = progress
            for n in range(DEGREE):
                count = min(n, 20)+1
                budget.tick("recurrence_products", 2*count)
                pr = sum((h[k]*r[n-k] for k in range(count)), F(0))
                pz = sum((h[k]*z[n-k] for k in range(count)), F(0))
                budget.tick("coefficient_rounds", 2)
                r.append(nearest(width*(pr+(1/D if n == 0 else 0))/(n+1)))
                z.append(nearest(width*(pz+r[n]/D)/(n+1)))
                progress.update(r_prefix=tuple(r), z_prefix=tuple(z))
            rr, rz = [], []
            progress["phase"] = "residual"
            for n in range(DEGREE+21):
                first, last = max(0, n-DEGREE), min(n, 20)
                count = max(0, last-first+1)
                budget.tick("residual_products", 2*count)
                pr = sum((h[k]*r[n-k] for k in range(first, last+1)), F(0))
                pz = sum((h[k]*z[n-k] for k in range(first, last+1)), F(0))
                dr = (n+1)*r[n+1] if n < DEGREE else F(0)
                dz = (n+1)*z[n+1] if n < DEGREE else F(0)
                rr.append(dr-width*(pr+(1/D if n == 0 else 0)))
                rz.append(dz-width*(pz+(r[n]/D if n <= DEGREE else 0)))
                progress.update(residual_r_prefix=tuple(rr), residual_z_prefix=tuple(rz))
            rho_r, rho_z = sum(map(abs, rr), F(0)), sum(map(abs, rz), F(0))
            er_new = upward(er+rho_r)
            ez_new = upward(ez+width*er_new/D+rho_z)
            record = MappingProxyType(dict(left=cell["left"], right=cell["right"],
                r=tuple(r), z=tuple(z), residual_r=tuple(rr), residual_z=tuple(rz),
                residual_r_l1=rho_r, residual_z_l1=rho_z,
                incoming_r_error=er, incoming_z_error=ez,
                r_error=er_new, z_error=ez_new))
            steps.append(record)
            r0, z0 = sum(r, F(0)), sum(z, F(0))
            er, ez = er_new, ez_new
            run["completed_steps"] = index+1
            budget.progress = dict(phase="step_complete", run=run["index"], step=index)
            budget.emit("step_completed", dict(run=run["index"], step=index,
                record=dict(record), counts=dict(budget.counts)))
        run.update(status="constructed", end_counts=dict(budget.counts))
        budget.emit("solve_completed", run)
    except BaseException as exc:
        run.update(status="failed", error=dict(type=type(exc).__name__, message=str(exc)),
                   end_counts=dict(budget.counts))
        try:
            budget.emit("solve_failed", dict(run=run, partial=budget.progress))
        except BaseException as record_error:
            run["failure_recording_error"] = str(record_error)
        raise
    return MappingProxyType(dict(c=c, field=field, steps=tuple(steps), budget=budget,
        run_index=run["index"]))


def positive_enclosure(value, error, kappa):
    require(error >= 0 and 0 <= kappa < 1, "Invalid positive enclosure")
    lower = max(F(0), (value-error)*(1-kappa))
    upper = (value+error)/(1-kappa)
    require(upper >= lower, "Empty positive interval")
    return (lower, upper)


def query(solution, x):
    x = real(x)
    require(0 <= x <= LENGTH, "State outside declared interval")
    budget = solution["budget"]
    budget.tick("queries")
    mean, sensitivity, mean_error, sensitivity_error = [F(0)]*4
    for step in solution["steps"]:
        left, right = step["left"], step["right"]
        lo, hi = max(F(0), left), min(x, right)
        if hi <= lo:
            continue
        width = right-left
        start, end = (right-hi)/width, (right-lo)/width
        mean += width*(antiderivative(step["r"], end)-antiderivative(step["r"], start))
        sensitivity += width*(antiderivative(step["z"], end)-antiderivative(step["z"], start))
        mean_error += (hi-lo)*step["r_error"]
        sensitivity_error += (hi-lo)*step["z_error"]
    step = next(row for row in solution["steps"] if row["left"] <= x <= row["right"])
    s = (step["right"]-x)/(step["right"]-step["left"])
    state = evaluate(step["r"], s)
    state_sensitivity = evaluate(step["z"], s)
    kappa = solution["field"]["kappa"]
    mbox = positive_enclosure(mean, mean_error, kappa)
    dbox = positive_enclosure(sensitivity, sensitivity_error, kappa)
    rbox = positive_enclosure(state, step["r_error"], kappa)
    zbox = positive_enclosure(state_sensitivity, step["z_error"], kappa)
    rate = 1/(REFRACTORY+mean)
    rate_box = (1/(REFRACTORY+mbox[1]), 1/(REFRACTORY+mbox[0]))
    result = dict(x=x, c=solution["c"], mean=mean, derivative_c=sensitivity,
        derivative_x=state, derivative_xc=state_sensitivity,
        numerical_mean_error=mean_error, numerical_derivative_c_error=sensitivity_error,
        numerical_derivative_x_error=step["r_error"],
        numerical_derivative_xc_error=step["z_error"],
        ideal_mean_interval=mbox, ideal_derivative_c_interval=dbox,
        ideal_derivative_x_interval=rbox, ideal_derivative_xc_interval=zbox,
        real_rate=rate, ideal_rate_interval=rate_box,
        float_mean=float(mean), float_derivative_c=float(sensitivity), float_rate=float(rate),
        rate_return_rounding=abs(F(float(rate))-rate),
        rate_total_return_error=max(abs(F(float(rate))-rate_box[0]),
                                    abs(F(float(rate))-rate_box[1])))
    budget.emit("query", dict(run=solution["run_index"], result=result,
        counts=dict(budget.counts)))
    return result
