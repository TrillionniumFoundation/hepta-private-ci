"""Four moment/sensitivity flows for a fixed centered field; no implicit execution."""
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
LIMITS = {"solves": 4, "steps": 349, "field_transform_terms": 51051,
          "coefficient_rounds": 44672, "recurrence_products": 1013496,
          "residual_products": 1727550, "queries": 13, "observations": 4}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def real(value):
    if type(value) not in (F, int, float, str):
        raise ValueError("Only native finite reals or exact rational text are admitted")
    if type(value) is float and not math.isfinite(value):
        raise ValueError("A finite real scalar is required")
    try:
        return F(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError("A finite rational scalar is required") from error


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
                raise TimeoutError("Fixed rate-variability scientific budget")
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
    require(type(raw) is bytes, "Independent immutable FIELD bytes required")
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
    require(0 <= 3*field["kappa"] < 1, "Three-kernel field bound unavailable")
    budget.tick("solves")
    run = dict(index=len(budget.runs), field=field["label"], c=c, status="started",
               start_counts=dict(budget.counts), completed_steps=0)
    budget.runs.append(run)
    budget.emit("solve_started", run)
    names = ("r", "z", "w", "t")
    initials = (-1/c, 1/c**2, -2*D/c**3, 6*D/c**4)
    errors = (F(0),)*4
    steps = []
    try:
        for index, cell in enumerate(field["cells"]):
            budget.tick("steps")
            width = cell["right"]-cell["left"]
            h = list(cell["centered_over_D"])
            h[0] += c/D
            vectors = [[initial] for initial in initials]
            r, z, w, t = vectors
            progress = dict(phase="recurrence", run=run["index"], step=index,
                left=cell["left"], right=cell["right"], h=tuple(h),
                coefficient_prefixes={name: tuple(v) for name, v in zip(names, vectors)},
                incoming_errors=dict(zip(names, errors)), residual_prefixes={name: () for name in names})
            budget.progress = progress
            for n in range(DEGREE):
                count = min(n, 20)+1
                budget.tick("recurrence_products", 4*count+2*(n+1))
                hp = [sum((h[k]*v[n-k] for k in range(count)), F(0)) for v in vectors]
                rr = sum((r[k]*r[n-k] for k in range(n+1)), F(0))
                rz = sum((r[k]*z[n-k] for k in range(n+1)), F(0))
                rhs = (hp[0]+(1/D if n == 0 else 0), hp[1]+r[n]/D,
                       hp[2]+2*rr, hp[3]+w[n]/D+4*rz)
                budget.tick("coefficient_rounds", 4)
                for v, value in zip(vectors, rhs):
                    v.append(nearest(width*value/(n+1)))
                progress["coefficient_prefixes"] = {name: tuple(v) for name, v in zip(names, vectors)}
            residuals = [[] for _ in names]
            progress["phase"] = "residual"
            for n in range(2*DEGREE+1):
                first, last = max(0, n-DEGREE), min(n, 20)
                hc = max(0, last-first+1)
                low, high = max(0, n-DEGREE), min(n, DEGREE)
                qc = max(0, high-low+1)
                budget.tick("residual_products", 4*hc+2*qc)
                hp = [sum((h[k]*v[n-k] for k in range(first, last+1)), F(0)) for v in vectors]
                rr = sum((r[k]*r[n-k] for k in range(low, high+1)), F(0))
                rz = sum((r[k]*z[n-k] for k in range(low, high+1)), F(0))
                rhs = (hp[0]+(1/D if n == 0 else 0),
                       hp[1]+(r[n]/D if n <= DEGREE else 0),
                       hp[2]+2*rr,
                       hp[3]+(w[n]/D if n <= DEGREE else 0)+4*rz)
                for v, value, residual in zip(vectors, rhs, residuals):
                    derivative = (n+1)*v[n+1] if n < DEGREE else F(0)
                    residual.append(derivative-width*value)
                progress["residual_prefixes"] = {name: tuple(v) for name, v in zip(names, residuals)}
            rho = tuple(sum(map(abs, v), F(0)) for v in residuals)
            norm_r, norm_z = (sum(map(abs, v), F(0)) for v in (r, z))
            er = upward(errors[0]+rho[0])
            ez = upward(errors[1]+width*er/D+rho[1])
            ew = upward(errors[2]+rho[2]+2*width*er*(2*norm_r+er))
            et = upward(errors[3]+rho[3]+width*(ew/D+4*(norm_r*ez+norm_z*er+er*ez)))
            new_errors = (er, ez, ew, et)
            body = dict(left=cell["left"], right=cell["right"],
                        norm_r_l1=norm_r, norm_z_l1=norm_z)
            for name, vector, residual, bound, incoming, new in zip(
                    names, vectors, residuals, rho, errors, new_errors):
                body.update({name: tuple(vector), "residual_"+name: tuple(residual),
                             "residual_"+name+"_l1": bound,
                             "incoming_"+name+"_error": incoming, name+"_error": new})
            record = MappingProxyType(body)
            steps.append(record)
            initials = tuple(sum(v, F(0)) for v in vectors)
            errors = new_errors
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


def interval(value):
    require(type(value) in (tuple, list) and len(value) == 2, "Two interval endpoints required")
    lo, hi = map(real, value)
    require(lo <= hi, "Ordered interval required")
    return lo, hi


def add(a, b):
    a, b = interval(a), interval(b)
    return a[0]+b[0], a[1]+b[1]


def sub(a, b):
    a, b = interval(a), interval(b)
    return a[0]-b[1], a[1]-b[0]


def mul(a, b):
    a, b = interval(a), interval(b)
    values = tuple(x*y for x in a for y in b)
    return min(values), max(values)


def positive_inverse(a):
    lo, hi = interval(a)
    require(lo > 0, "Strictly positive denominator required")
    return 1/hi, 1/lo


def square_positive(a):
    lo, hi = interval(a)
    require(lo >= 0, "Nonnegative square interval required")
    return lo**2, hi**2


def separation(mean, variance, mean_c, variance_c):
    result = sub(mul(mean, variance_c), mul((F(2), F(2)), mul(variance, mean_c)))
    return dict(J_interval=result, isolated_from_zero=(result[0] > 0 or result[1] < 0),
                sign=(1 if result[0] > 0 else -1 if result[1] < 0 else 0))


def query(solution, x):
    x = real(x)
    require(0 <= x <= LENGTH, "State outside declared interval")
    budget = solution["budget"]
    budget.tick("queries")
    names = ("r", "z", "w", "t")
    integral = {name: F(0) for name in names}
    error = {name: F(0) for name in names}
    for step in solution["steps"]:
        left, right = step["left"], step["right"]
        lo, hi = max(F(0), left), min(x, right)
        if hi <= lo:
            continue
        width = right-left
        start, end = (right-hi)/width, (right-lo)/width
        for name in names:
            integral[name] += width*(antiderivative(step[name], end)-antiderivative(step[name], start))
            error[name] += (hi-lo)*step[name+"_error"]
    step = next(row for row in solution["steps"] if row["left"] <= x <= row["right"])
    local = (step["right"]-x)/(step["right"]-step["left"])
    kappa = solution["field"]["kappa"]
    field_kappas = dict(r=kappa, z=kappa, w=3*kappa, t=3*kappa)
    states = {name: evaluate(step[name], local) for name in names}
    boxes = {name: positive_enclosure(integral[name], error[name], field_kappas[name]) for name in names}
    state_boxes = {name: positive_enclosure(states[name], step[name+"_error"],
                                           field_kappas[name]) for name in names}
    result = dict(x=x, c=solution["c"], field=solution["field"]["label"],
        run_index=solution["run_index"], mean=integral["r"], mean_c=integral["z"],
        variance=integral["w"], variance_c=integral["t"],
        numerical_errors=error, ideal_intervals=boxes, states=states,
        numerical_state_errors={name: step[name+"_error"] for name in names},
        ideal_state_intervals=state_boxes, field_kappas=field_kappas,
        numerical_J=integral["r"]*integral["t"]-2*integral["w"]*integral["z"])
    result.update(separation(boxes["r"], boxes["w"], boxes["z"], boxes["t"]))
    result["binary64"] = {name: float(value) for name, value in integral.items()}
    result["return_rounding"] = {name: abs(F(result["binary64"][name])-value)
                               for name, value in integral.items()}
    result["total_return_errors"] = {name: max(abs(F(result["binary64"][name])-v)
                                              for v in boxes[name]) for name in names}
    budget.emit("query", dict(run=solution["run_index"], result=result,
                             counts=dict(budget.counts)))
    return result


def observables(solution, row, clock):
    """Only consume the recorded query from this solve; caller retains its provenance."""
    clock = real(clock)
    require(F(1) <= clock <= F(3, 2), "Clock outside the frozen positive box")
    require(row["run_index"] == solution["run_index"] and row["c"] == solution["c"]
            and row["field"] == solution["field"]["label"] and row["x"] == RESET,
            "Observation requires this solve's reset-distance query")
    m, mc, v, vc = (real(row[key]) for key in ("mean", "mean_c", "variance", "variance_c"))
    boxes = {key: interval(row["ideal_intervals"][key]) for key in ("r", "z", "w", "t")}
    require(all(box[0] > 0 for box in boxes.values()), "Positive ideal moments and derivatives required")
    require(m > 0 and v > 0, "Positive stored moment centers required")
    budget = solution["budget"]
    budget.tick("observations")
    S, H = (clock, clock), (REFRACTORY, REFRACTORY)
    physical_mean = mul(S, boxes["r"])
    physical_variance = mul(square_positive(S), boxes["w"])
    denominator = add(H, physical_mean)
    rate = positive_inverse(denominator)
    rate2 = square_positive(rate)
    fano = mul(physical_variance, rate2)
    rate3 = mul(rate2, rate)
    rate4 = square_positive(rate2)
    rate_c = mul((-clock, -clock), mul(boxes["z"], rate2))
    rate_s = mul((F(-1), F(-1)), mul(boxes["r"], rate2))
    fano_c = sub(mul((clock**2, clock**2), mul(boxes["t"], rate2)),
                 mul((2*clock**3, 2*clock**3), mul(mul(boxes["w"], boxes["z"]), rate3)))
    fano_s = mul((2*clock*REFRACTORY, 2*clock*REFRACTORY), mul(boxes["w"], rate3))
    identified = separation(boxes["r"], boxes["w"], boxes["z"], boxes["t"])
    determinant = mul((clock**2, clock**2), mul(rate4, identified["J_interval"]))
    cv2 = mul(boxes["w"], positive_inverse(square_positive(boxes["r"])))
    cycle = REFRACTORY+clock*m
    numeric_rate, numeric_fano = 1/cycle, clock**2*v/cycle**2
    numeric = dict(rate=numeric_rate, fano=numeric_fano,
        rate_c=-clock*mc/cycle**2, rate_s=-m/cycle**2,
        fano_c=clock**2*vc/cycle**2-2*clock**3*v*mc/cycle**3,
        fano_s=2*clock*REFRACTORY*v/cycle**3,
        determinant=clock**2*(m*vc-2*v*mc)/cycle**4, cv2=v/m**2)
    ideal = dict(rate=rate, fano=fano, rate_c=rate_c, rate_s=rate_s,
                 fano_c=fano_c, fano_s=fano_s, determinant=determinant, cv2=cv2)
    binary = {name: float(value) for name, value in numeric.items()}
    output = dict(c=solution["c"], x=RESET, clock=clock, physical_refractory=REFRACTORY,
        numerical=numeric, ideal_intervals=ideal, binary64=binary,
        return_rounding={name: abs(F(binary[name])-numeric[name]) for name in numeric},
        total_return_errors={name: max(abs(F(binary[name])-v) for v in box)
                             for name, box in ideal.items()},
        physical_mean_interval=physical_mean, physical_variance_interval=physical_variance,
        cycle_mean_interval=denominator, J_interval=identified["J_interval"],
        local_inverse_nondegeneracy=identified["isolated_from_zero"],
        single_rate_null_direction=(m, -clock*mc),
        single_rate_null_product=numeric["rate_c"]*m+numeric["rate_s"]*(-clock*mc),
        scope="Pointwise local inverse condition only; no finite-radius injectivity or joint root")
    budget.emit("observation", dict(run=solution["run_index"], result=output,
                                   counts=dict(budget.counts)))
    return output
