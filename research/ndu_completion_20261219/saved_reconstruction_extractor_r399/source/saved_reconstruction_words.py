"""Exact arithmetic on immutable logical Tensor words; no Tensor library imports."""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import struct

UNIT = 1 << 1074
SQUARE_UNIT = UNIT * UNIT
SUM_BITS = 2200
KINDS = ("image", "speech")


@dataclass(frozen=True)
class TensorWords:
    shape: tuple
    dtype: str
    device: str
    raw: bytes
    origin: str

    def identity(self):
        return dict(shape=list(self.shape), dtype=self.dtype, device=self.device,
                    sha256=hashlib.sha256(self.raw).hexdigest())


def scaled_word(raw, index):
    if type(raw) is not bytes or type(index) is not int or index < 0 or 8 * (index + 1) > len(raw):
        raise ValueError("binary64 word range")
    word = struct.unpack_from("<Q", raw, 8 * index)[0]
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("finite binary64 word")
    numerator = fraction if exponent == 0 else ((1 << 52) + fraction) << (exponent - 1)
    return -numerator if word >> 63 else numerator


def scalar(raw, index):
    return F(scaled_word(raw, index), UNIT)


def tensor(value, shape, dtype):
    if (type(value) is not TensorWords or value.shape != shape or value.dtype != dtype
            or value.device != "cpu" or type(value.raw) is not bytes):
        raise ValueError("exact logical Tensor word signature")
    count = 1
    for n in shape:
        if type(n) is not int or n < 1:
            raise ValueError("positive fixed Tensor shape")
        count *= n
    width = 1 if dtype == "torch.bool" else 8
    if len(value.raw) != count * width:
        raise ValueError("complete logical Tensor bytes")
    return value


def exact_row(old, new, target, mask, n, alpha, old_mse, new_mse,
              old_y, new_y, journal, checkpoint=None):
    """One row; all three arrays and the full mask are validated, including padding."""
    if type(journal) is not dict or journal:
        raise ValueError("fresh row journal")
    journal.update(status="STARTED", completed_elements=0, current=None,
                   sums=[0, 0, 0], maximum_sum_bits=0)
    try:
        if (any(type(x) is not bytes for x in (old, new, target, mask))
                or len(old) != len(new) or len(old) != len(target)
                or len(old) != len(mask) * 8 or not 1 <= len(mask) <= 4096
                or type(n) is not int or not 1 <= n <= len(mask)
                or type(alpha) is not F or alpha not in (F(1), F(1, 2))):
            raise ValueError("bounded exact row inputs")
        journal.update(elements=len(mask), valid_count=n, alpha=alpha)
        sums = journal["sums"]
        lower = 0 if alpha == 1 else -UNIT
        for index, flag in enumerate(mask):
            if checkpoint is not None and index % 256 == 0:
                checkpoint()
            current = dict(index=index, mask=flag, phase="decode", decoded={})
            journal["current"] = current
            if flag not in (0, 1) or flag != int(index < n):
                raise ValueError("exact prefix mask")
            decoded = []
            for name, raw in (("old", old), ("new", new), ("target", target)):
                current.update(field=name, raw_word=raw[8 * index:8 * (index + 1)].hex())
                value = scaled_word(raw, index)
                current["decoded"][name] = value
                if not lower <= value <= UNIT:
                    raise ValueError("bounded reconstruction or target")
                decoded.append(value)
            if not flag:
                if decoded[2] != 0:
                    raise ValueError("zero padded target")
            else:
                for number, (left, right) in enumerate(((0, 2), (1, 2), (1, 0))):
                    current.update(phase="square", sum_index=number,
                                   left=decoded[left], right=decoded[right])
                    difference = decoded[left] - decoded[right]
                    current["difference"] = difference
                    square = difference * difference
                    current.update(phase="accumulate", square=square, previous=sums[number])
                    result = sums[number] + square
                    current["result"] = result
                    journal["maximum_sum_bits"] = max(journal["maximum_sum_bits"], result.bit_length())
                    if result.bit_length() > SUM_BITS:
                        raise ValueError("row integer bit cap")
                    sums[number] = result
            journal["completed_elements"] = index + 1
        current = dict(phase="completed_sums", sums=list(sums), n=n, alpha=alpha)
        journal["current"] = current
        result = {}
        journal["prepared_result"] = result
        result["mse_old_real"] = F(sums[0], n * SQUARE_UNIT)
        result["mse_new_real"] = F(sums[1], n * SQUARE_UNIT)
        result["diversity"] = alpha * F(sums[2], n * SQUARE_UNIT)
        result["old_real"] = -F(1, 4) - alpha * result["mse_old_real"]
        result["new_real"] = -F(1, 4) - alpha * result["mse_new_real"]
        for name, raw in (("mse_old_machine", old_mse), ("mse_new_machine", new_mse),
                          ("old_machine", old_y), ("new_machine", new_y)):
            current.update(phase="machine_scalar", field=name,
                           raw_word=raw.hex() if type(raw) is bytes else None)
            if type(raw) is not bytes or len(raw) != 8:
                raise ValueError("one saved binary64 scalar")
            value = scalar(raw, 0)
            result[name] = value
            if name.startswith("mse_"):
                if not 0 <= value <= 8:
                    raise ValueError("saved machine loss envelope")
            elif not -F(9, 4) <= value <= -F(1, 4):
                raise ValueError("saved machine continuation support")
        for left, right, name in (("mse_old_real", "mse_old_machine", "mse_old_residual"),
                                 ("mse_new_real", "mse_new_machine", "mse_new_residual"),
                                 ("old_real", "old_machine", "old_terminal_residual"),
                                 ("new_real", "new_machine", "new_terminal_residual")):
            result[name] = result[left] - result[right]
        if not all(-F(9, 4) <= result[k] <= -F(1, 4) for k in ("old_real", "new_real")):
            raise ArithmeticError("exact reconstruction support")
        journal.update(status="COMPLETE", current=None)
        return result
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise


def extract_pair(kind, inputs, old, new, journal, checkpoint=None):
    if type(journal) is not dict or journal:
        raise ValueError("fresh pair journal")
    journal.update(status="STARTED", kind=kind, rows=[], completed_rows=0, current_row=None)
    try:
        if kind not in KINDS:
            raise ValueError("fixed output modality")
        shape, width = ((64, 28, 28), 784) if kind == "image" else ((64, 4096), 4096)
        target = tensor(inputs["target"], shape, "torch.float64")
        mask = tensor(inputs["mask"], shape, "torch.bool")
        prior = tensor(old["reconstruction"], shape, "torch.float64")
        posterior = tensor(new["reconstruction"], shape, "torch.float64")
        for record in (old, new):
            tensor(record["per_example_mse"], (64,), "torch.float64")
            tensor(record["continuation"], (64,), "torch.float64")
        if old["rows"] != inputs["rows"] or new["rows"] != inputs["rows"]:
            raise ValueError("same saved row order")
        if kind == "image":
            if any(x["lengths"] is not None for x in (inputs, old, new)):
                raise ValueError("image has no lengths")
            lengths = (784,) * 64
        else:
            sizes = [tensor(x["lengths"], (64,), "torch.int64") for x in (inputs, old, new)]
            if any(x.raw != sizes[0].raw for x in sizes[1:]):
                raise ValueError("same saved speech lengths")
            lengths = struct.unpack("<64q", sizes[0].raw)
            if any(not 1 <= n <= 4096 for n in lengths):
                raise ValueError("speech length bounds")
        journal["logical_tensor_pins"] = {"target": target.identity(), "mask": mask.identity(),
                                          "old": prior.identity(), "new": posterior.identity()}
        rows = journal["rows"]
        for index in range(64):
            child = dict(index=index, source_row=inputs["rows"][index], arithmetic={})
            rows.append(child)
            journal["current_row"] = index
            start, end = index * width * 8, (index + 1) * width * 8
            result = exact_row(prior.raw[start:end], posterior.raw[start:end], target.raw[start:end],
                mask.raw[index * width:(index + 1) * width], lengths[index],
                F(1) if kind == "image" else F(1, 2),
                old["per_example_mse"].raw[index * 8:(index + 1) * 8],
                new["per_example_mse"].raw[index * 8:(index + 1) * 8],
                old["continuation"].raw[index * 8:(index + 1) * 8],
                new["continuation"].raw[index * 8:(index + 1) * 8], child["arithmetic"], checkpoint)
            child["returned"] = True
            journal["completed_rows"] = index + 1
        result = {key: tuple(row["arithmetic"]["prepared_result"][key] for row in rows)
                  for key in ("old_real", "new_real", "diversity", "old_machine", "new_machine")}
        result["old_terminal_residual_bound"] = max(abs(row["arithmetic"]["prepared_result"]
                                                          ["old_terminal_residual"]) for row in rows)
        result["new_terminal_residual_bound"] = max(abs(row["arithmetic"]["prepared_result"]
                                                          ["new_terminal_residual"]) for row in rows)
        journal.update(status="COMPLETE", current_row=None, result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
