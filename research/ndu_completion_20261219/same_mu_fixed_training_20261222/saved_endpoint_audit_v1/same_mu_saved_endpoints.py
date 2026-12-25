"""Exact audit of the saved continuous-F64 endpoint table, not a q+ certificate.
Inputs are little-endian decoded array bytes authenticated by the outer caller.
No file I/O, model, AD, exp, log, optimizer, or selection is performed.
"""
from fractions import Fraction
import struct

N, C, BUDGET = 1078, 512, 18000
CAP = dict(input_bytes=128064, id_decodes=3180, word_decodes=10780,
           fraction_attempted=65536, integer_attempted=16384,
           comparisons=8192, encoded_values=6000)
MAX_FRACTION_BITS, MAX_INTEGER_BITS = 4096, 8192
FIELDS = ("train_ids_before", "train_ids_after", "constraint_ids", "baseline_ids",
          "metrics_before", "metrics_after", "baseline_metrics",
          "macs_before", "macs_after")


def need(ok, label):
    if not ok:
        raise ValueError(label)


def new_work():
    return dict(schema="hepta.same-mu.saved-endpoint-work.v1",
        **{k: 0 for k in CAP}, fraction_returned=0, integer_returned=0,
        max_fraction_bits=0, max_integer_bits=0, completed=False, first_error=None)


class Book:
    def __init__(self, work, checkpoint):
        self.work, self.checkpoint = work, checkpoint

    def tick(self, name, count=1):
        need(type(count) is int and 0 <= count <= CAP[name] - self.work[name],
             "endpoint_budget:" + name)
        self.work[name] += count
        self.checkpoint()

    def checked(self, value):
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.work["max_fraction_bits"] = max(self.work["max_fraction_bits"], bits)
        need(bits <= MAX_FRACTION_BITS, "endpoint_fraction_bits")
        self.work["fraction_returned"] += 1
        return value

    def frac(self, numerator, denominator=1):
        self.tick("fraction_attempted")
        return self.checked(Fraction(numerator, denominator))

    def op(self, name, left, right):
        self.tick("fraction_attempted")
        if name == "add": value = left + right
        elif name == "sub": value = left - right
        elif name == "mul": value = left * right
        elif name == "div":
            need(right.numerator != 0, "endpoint_nonzero_denominator")
            value = left / right
        else: raise ValueError("endpoint_operation")
        return self.checked(value)

    def imul(self, a, b):
        self.tick("integer_attempted")
        value = a * b
        bits = abs(value).bit_length()
        self.work["max_integer_bits"] = max(self.work["max_integer_bits"], bits)
        need(bits <= MAX_INTEGER_BITS, "endpoint_integer_bits")
        self.work["integer_returned"] += 1
        return value

    def compare(self, a, b):
        self.tick("comparisons")
        left = self.imul(a.numerator, b.denominator)
        right = self.imul(b.numerator, a.denominator)
        return (left > right) - (left < right)

    def encode(self, value):
        self.tick("encoded_values")
        return [hex(value.numerator), hex(value.denominator)]


def _ids(raw, count, book):
    result = []
    for (value,) in struct.iter_unpack("<q", raw):
        book.tick("id_decodes")
        need(0 <= value < 1797, "endpoint_id_domain")
        result.append(value)
    need(len(result) == count and len(set(result)) == count, "endpoint_unique_ids")
    return result


def _word(word, column, book):
    book.tick("word_decodes")
    sign, exponent, mantissa = word >> 63, (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent != 2047, "endpoint_finite_word")
    magnitude = word & ((1 << 63) - 1)
    maximum = 0x40d1940000000000 if column == 4 else 0x4000000000000000
    need(magnitude <= maximum, "endpoint_saved_metric_envelope")
    need(magnitude == 0 or sign == (1 if column == 1 else 0),
         "endpoint_canonical_metric_sign")
    if column == 0:
        need(magnitude != 0, "endpoint_positive_moment")
    numerator = mantissa if exponent == 0 else (1 << 52) + mantissa
    shift = -1074 if exponent == 0 else exponent - 1075
    if sign: numerator = -numerator
    return book.frac(numerator << max(shift, 0), 1 << max(-shift, 0))


def _table(raw, count, width, book):
    words = [x[0] for x in struct.iter_unpack("<Q", raw)]
    need(len(words) == count * width, "endpoint_table_extent")
    values = [_word(word, i % width if width == 4 else 4, book)
              for i, word in enumerate(words)]
    return [values[i * width:(i + 1) * width] for i in range(count)]


def audit_saved_endpoints(payload, *, work, synthetic=False, checkpoint=lambda: None):
    need(type(work) is dict and work == new_work(), "endpoint_fresh_work")
    book = Book(work, checkpoint)
    try:
        need(type(payload) is dict and set(payload) == set(FIELDS)
             and type(synthetic) is bool, "endpoint_exact_input_fields")
        need(all(type(payload[name]) is bytes for name in FIELDS), "endpoint_raw_bytes")
        n, c = len(payload["train_ids_before"]) // 8, len(payload["constraint_ids"]) // 8
        need((1 <= c <= n <= 8) if synthetic else (n == N and c == C),
             "endpoint_fixed_population")
        sizes = (n*8, n*8, c*8, c*8, n*32, n*32, c*32, n*8, n*8)
        for name, size in zip(FIELDS, sizes):
            need(len(payload[name]) == size, "endpoint_exact_extent:" + name)
            book.tick("input_bytes", size)
        ids0 = _ids(payload["train_ids_before"], n, book)
        ids1 = _ids(payload["train_ids_after"], n, book)
        ids = _ids(payload["constraint_ids"], c, book)
        copied_ids = _ids(payload["baseline_ids"], c, book)
        need(ids0 == ids1 and ids == copied_ids, "endpoint_same_id_order")
        lookup = {value: i for i, value in enumerate(ids0)}
        need(all(value in lookup for value in ids), "endpoint_constraint_subset")
        indices = [lookup[value] for value in ids]
        for j, i in enumerate(indices):
            need(payload["baseline_metrics"][32*j:32*(j+1)] ==
                 payload["metrics_before"][32*i:32*(i+1)], "endpoint_exact_baseline_copy")
        before = _table(payload["metrics_before"], n, 4, book)
        after = _table(payload["metrics_after"], n, 4, book)
        costs0 = _table(payload["macs_before"], n, 1, book)
        costs1 = _table(payload["macs_after"], n, 1, book)
        zero, one, five, price = (book.frac(x) for x in (0, 1, 5, BUDGET))
        epsilon = book.frac(1, 512)
        common = book.frac(511, 512 * c)

        def add_all(values):
            result = zero
            for value in values:
                result = book.op("add", result, value)
            return result

        def ce_bounds(ratio):
            low = book.op("div", book.op("sub", one, ratio), five)
            high = book.op("div", book.op("sub", book.op("div", one, ratio), one), five)
            return [book.encode(low), book.encode(high)]

        root0 = book.op("div", add_all(row[0] for row in before), book.frac(n))
        root1 = book.op("div", add_all(row[0] for row in after), book.frac(n))
        root_delta = book.op("sub", root1, root0)
        root_ratio = book.op("div", root1, root0)
        differences, initial_m, final_m = [], [], []
        for i in indices:
            row = [book.op("sub", after[i][j], before[i][j]) for j in range(4)]
            raw = book.op("sub", costs1[i][0], costs0[i][0])
            residual = book.op("sub", row[3], book.op("div", raw, price))
            differences.append(row + [raw, residual])
            initial_m.append(before[i][0]); final_m.append(after[i][0])
        sums = [add_all(row[j] for row in differences) for j in range(6)]
        moment_sums = [add_all(initial_m), add_all(final_m)]

        def vertex(total, point):
            return book.op("add", book.op("mul", common, total),
                           book.op("mul", epsilon, point))

        maximum, maximum_ids, worst_ratio, worst_ratio_id = [None]*6, [None]*6, None, None
        rows = []
        for j, identity in enumerate(ids):
            delta = [vertex(sums[k], differences[j][k]) for k in range(6)]
            m0, m1 = (vertex(moment_sums[k], pair[j]) for k, pair in
                      enumerate((initial_m, final_m)))
            need(book.compare(book.op("sub", m1, m0), delta[0]) == 0,
                 "endpoint_moment_delta_identity")
            need(book.compare(book.op("sub", delta[3], book.op("div", delta[4], price)), delta[5]) == 0,
                 "endpoint_MAC_normalization_identity")
            ratio = book.op("div", m1, m0)
            for k in range(6):
                if maximum[k] is None or book.compare(delta[k], maximum[k]) > 0:
                    maximum[k], maximum_ids[k] = delta[k], identity
            if worst_ratio is None or book.compare(ratio, worst_ratio) > 0:
                worst_ratio, worst_ratio_id = ratio, identity
            rows.append(dict(id=identity, metric_differences=[book.encode(x) for x in delta[:4]],
                raw_MAC_difference=book.encode(delta[4]), normalization_difference=book.encode(delta[5]),
                initial_moment=book.encode(m0), final_moment=book.encode(m1),
                moment_ratio=book.encode(ratio), CE_of_saved_moments_bounds=ce_bounds(ratio)))
        names = ("moment_eta5", "negative_quality", "pixel", "mac_over_18000",
                 "raw_MAC", "MAC_normalization_residual")
        supports = {name:dict(maximum=book.encode(maximum[k]), first_maximizing_id=maximum_ids[k],
                    all_nonpositive=maximum[k].numerator <= 0,
                    all_strictly_negative=maximum[k].numerator < 0) for k, name in enumerate(names)}
        result = dict(schema="hepta.same-mu.saved-endpoint-audit.v1",
            scope="synthetic" if synthetic else "P1078_C512_saved_continuous_F64",
            source_and_snapshot_authentication="required_from_outer_caller_not_performed_here",
            physical_qplus_certified=False, external_domain_evaluated=False,
            true_exp_rounding_certified=False, new_model_AD_exp_log_calls=0,
            epsilon=[1,512], populations=dict(primary=n, constraints=c),
            primary=dict(initial_moment=book.encode(root0), final_moment=book.encode(root1),
                delta_moment=book.encode(root_delta), moment_ratio=book.encode(root_ratio),
                strict_improvement=root_delta.numerator < 0,
                CE_of_saved_moments_bounds=ce_bounds(root_ratio)),
            vertices=rows, support=supports,
            all_four_canonical_constraints=all(maximum[k].numerator <= 0 for k in range(4)),
            same_mu_all_strict_CE_gain=maximum[0].numerator < 0,
            worst_same_mu_ratio=book.encode(worst_ratio), worst_same_mu_ratio_id=worst_ratio_id,
            worst_same_mu_CE_of_saved_moments_bounds=ce_bounds(worst_ratio),
            all_512_vertices_checked=(not synthetic and len(rows) == 512),
            original_training_or_selection_gates_changed=False)
        work["completed"] = True
        return result
    except BaseException as error:
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
