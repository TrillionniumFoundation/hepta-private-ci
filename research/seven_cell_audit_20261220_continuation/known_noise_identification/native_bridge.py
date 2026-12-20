"""Journal real calls through the pinned, existing transports."""

import struct
import traceback
from pathlib import Path

from .correction import grid, hold
from .study_io import append, bump, require
from .vendor.native_temporal_runtime import NativeTemporalRuntime
from .vendor.native_wide_ls import NativeWideLeastSquares


def ordinary_model(candidate, prior, cost):
    if candidate is None:
        return hold(prior, "ordinary native denominator is zero")
    numerical = grid(
        [int(candidate["N_lambda"]), int(candidate["N_omega"])],
        int(candidate["D"]),
        prior,
        cost,
    )
    require(
        numerical["coefficients_q8"] == candidate["coefficients"],
        "native coefficients differ from their reported exact statistics",
    )
    # The stored model still comes from the actual native output.
    return dict(
        numerical,
        coefficients_q8=list(candidate["coefficients"]),
        origin="actual native output",
        native_statistics=candidate,
    )


def fit_call(native, rows, prior, cost, label):
    source = b"".join(
        struct.pack("<iiiiHhh", *row["H"], *row["Z"], row["T"], *row["U"])
        for row in rows
    )
    workspace = struct.pack("<QHhI", len(rows), *prior, 1)
    calls, nanoseconds = native.calls, native.native_ns
    bump(cost, "native_fit_rows_presented", len(rows))
    returned = False
    try:
        result = native.call(source, workspace, label=label)
        returned = True
        bump(cost, "native_fit_returns")
        status = result["status"]
        if status == 0:
            bump(cost, "native_fit_HOLD")
            require("candidate" not in result, "HOLD output must not be decoded")
            return result, None
        if status == 0xFFFFFFFF:
            bump(cost, "native_fit_rejections")
            raise ArithmeticError("native estimator rejected a valid planned frame")
        require(status == 80, "successful native candidate status")
        candidate = result["candidate"]
        require(candidate["count"] == len(rows), "native row count")
        bump(cost, "native_fit_rows_accumulated", len(rows))
        return result, candidate
    finally:
        attempted = native.calls - calls
        bump(cost, "native_fit_call_attempts", attempted)
        bump(cost, "native_fit_ns", native.native_ns - nanoseconds)
        if not returned and attempted:
            bump(cost, "native_fit_unknown_or_failed_call_upper_bound", attempted)


def open_fit(root, protocol, trace_path):
    spec = protocol["libraries"]["ols"]
    return NativeWideLeastSquares(
        Path(root) / "libraries" / spec["library_name"],
        spec["library_sha256"],
        trace_path=trace_path,
    )


class Forward:
    def __init__(self, root, protocol, trace_path, cost):
        spec = protocol["libraries"]["forward"]
        self.native = NativeTemporalRuntime(
            Path(root) / "libraries" / spec["library_name"], spec["library_sha256"]
        )
        self.trace = Path(trace_path).open("x")  # noqa: SIM115 -- caller closes in finally.
        self.cost = cost

    def close(self):
        self.trace.close()

    def step(self, state, row, coefficients, label):
        before_calls, before_ns = self.native.calls, self.native.native_ns
        source = struct.pack("<ii", *state)
        workspace = struct.pack("<QQHhhh", row["T"], 1, *coefficients, *row["U"])
        append(
            self.trace,
            {
                "event": "before",
                "label": label,
                "state": state,
                "public_input": row,
                "coefficients_q8": coefficients,
                "source_hex": source.hex(),
                "workspace_hex": workspace.hex(),
                "output_before_hex": (b"\x6d" * 8).hex(),
            },
        )
        returned = False
        try:
            result = self.native.step(
                [list(state)], row["T"], [tuple(coefficients + row["U"])]
            )[0]
            returned = True
            bump(self.cost, "native_prediction_returns")
            bump(self.cost, "native_prediction_coordinates", 2)
            append(
                self.trace,
                {
                    "event": "after",
                    "label": label,
                    "state": result,
                    "output_hex": struct.pack("<ii", *result).hex(),
                    "native_ns": self.native.native_ns - before_ns,
                    "guard_check": "passed inside pinned runtime",
                    "raw_guard_bytes_observed_by_study": False,
                },
            )
            return result
        except BaseException:
            append(
                self.trace,
                {"event": "exception", "label": label, "error": traceback.format_exc()},
            )
            raise
        finally:
            attempted = self.native.calls - before_calls
            bump(self.cost, "native_prediction_call_attempts", attempted)
            bump(self.cost, "native_prediction_ns", self.native.native_ns - before_ns)
            if not returned and attempted:
                bump(
                    self.cost,
                    "native_prediction_unknown_or_failed_call_upper_bound",
                    attempted,
                )
