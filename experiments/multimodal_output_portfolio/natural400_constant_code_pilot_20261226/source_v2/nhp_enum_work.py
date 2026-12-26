"""Actual primitive accounting and retained partial enumeration prefixes."""
import math
from nhp_contract import word

class EnumerationWork:
    def __init__(self, meter, *, arithmetic_prefix="constant"):
        if arithmetic_prefix not in ("constant", "qualification_constant"):
            raise ValueError("One frozen qualification or actual arithmetic namespace")
        self.prefix = arithmetic_prefix + "_"
        self.meter = meter
        self.current = None
        self.active_primitive = None
        self.acknowledged = []
        self.exp_returns = []
        self.fsum_returns = []
        self.atanh_returns = []

    def exp(self, argument):
        self.active_primitive = {"operation": "exp", "score": self.current, "input": argument}
        self.meter.arithmetic(self.prefix + "exp_attempted")
        value = math.exp(argument)
        record = {"score": self.current, "ordinal": len(self.exp_returns),
                  "input": argument, "returned": value}
        self.exp_returns.append(record)
        self.meter.arithmetic(self.prefix + "exp_returned")
        name = self.meter.snapshot("constant_exp_return", record)
        self.acknowledged.append(name)
        self.active_primitive = None
        return value

    def fsum(self, values):
        values = tuple(values)
        self.active_primitive = {"operation": "fsum", "score": self.current, "inputs": values}
        self.meter.arithmetic(self.prefix + "fsum_attempted")
        value = math.fsum(values)
        record = {"score": self.current, "ordinal": len(self.fsum_returns),
                  "inputs": values, "returned": value}
        self.fsum_returns.append(record)
        self.meter.arithmetic(self.prefix + "fsum_returned")
        name = self.meter.snapshot("constant_fsum_return", record)
        self.acknowledged.append(name)
        self.active_primitive = None
        return value

    def bias(self, code):
        if type(code) is not int or not 0 <= code <= 255:
            raise ValueError("One selected image code in 0..255")
        if code in (0, 255):
            value = -4.0 if code == 0 else 4.0
            return {"code": code, "bias": value, "bias_word": word(value),
                    "endpoint_box_value": True, "atanh_calls": 0,
                    "actual_codec_still_required": True}
        argument = 2.0 * code / 255.0 - 1.0
        self.active_primitive = {"operation": "atanh", "code": code, "input": argument}
        self.meter.arithmetic(self.prefix + "atanh_attempted")
        value = math.atanh(argument)
        record = {"code": code, "input": argument, "returned": value}
        self.atanh_returns.append(record)
        self.meter.arithmetic(self.prefix + "atanh_returned")
        name = self.meter.snapshot("constant_atanh_return", record)
        self.acknowledged.append(name)
        self.active_primitive = None
        return {"code": code, "input": argument, "bias": value,
                "bias_word": word(value), "endpoint_box_value": False,
                "atanh_calls": 1, "actual_codec_still_required": True}

    def record(self):
        return {"arithmetic": {k:v for k,v in self.meter.ops.items() if k.startswith(self.prefix)},
                "arithmetic_prefix": self.prefix,
                "exp_return_prefix": tuple(self.exp_returns),
                "fsum_return_prefix": tuple(self.fsum_returns),
                "atanh_return_prefix": tuple(self.atanh_returns),
                "current_score": self.current,
                "active_primitive_request": self.active_primitive,
                "primitive_return_captures": tuple(self.acknowledged),
                "all_primitive_return_captures_acknowledged": len(self.acknowledged) ==
                    len(self.exp_returns)+len(self.fsum_returns)+len(self.atanh_returns),
                "prefix_is_not_a_success_claim": True}
