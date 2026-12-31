"""Transparent point-observer instrumentation; original graph bytes remain unchanged."""
import hashlib
import json
import time
from exact_endpoint_codec import need, grid_input, mpi_interval, tick

ASSET_ORDER = ("80", "90", "100", "150")
OBSERVATIONS = (("80", "F"), ("90", "F"), ("100", "Call"), ("150", "Call"),
                ("80", "G"), ("80", "Call"), ("100", "F"))


def input_identity(coordinates):
    wire = [[str(x.numerator), str(x.denominator)] for x in coordinates]
    raw = json.dumps(wire, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


class ObservedPoint:
    """Trusted serial call wrapper, with immediate caller-owned partial records."""
    def __init__(self, centered, progress):
        need(type(progress) is dict and not progress, "fresh observer progress")
        design = centered.DESIGN
        need(tuple((x["asset"], x["channel"]) for x in design["observations"]) == OBSERVATIONS,
             "fixed ordered seven observations")
        need(isinstance(centered.REF.ClosedHX, type), "original ClosedHX class")
        self.centered, self.original = centered, centered.REF.ClosedHX
        self.progress, self.busy = progress, False
        progress.update(schema="hepta.hcsn.async.point-observer.v1", points=[], counts={
            "entries": 0, "point_attempted": 0, "point_returned": 0, "observer_returned": 0,
            "constructors_attempted": 0, "constructors_completed": 0,
            "equity_attempted": 0, "equity_completed": 0,
            "first_hit_attempted": 0, "first_hit_completed": 0,
            "selected_intervals_decoded": 0}, whole_point_cache_hits=0,
            partial_asset_scope="method attempts/completions are observed; complete cache-block count is unknown if the point function fails")

    def __call__(self, coordinates, purpose):
        counts = self.progress["counts"]
        counts["entries"] += 1
        row = {"index": len(self.progress["points"]), "purpose": purpose, "status": "started",
               "constructor": {"attempted": 0, "completed": 0}, "assets": [],
               "point_attempted": False, "point_returned": False,
               "selected_values_returned": None, "selected_intervals_decoded": 0,
               "asset_cache_blocks_completed": None, "class_restored": False, "codec": {}}
        self.progress["points"].append(row)
        started, cpu = time.perf_counter(), time.process_time()
        installed, entered, primary = False, False, None
        answer = None
        original = self.original

        class TrackedHX(original):
            def __init__(model, *args, **kwargs):
                counts["constructors_attempted"] += 1
                row["constructor"]["attempted"] += 1
                t, c = time.perf_counter(), time.process_time()
                try:
                    original.__init__(model, *args, **kwargs)
                    counts["constructors_completed"] += 1
                    row["constructor"]["completed"] += 1
                finally:
                    row["constructor"].update(wall_seconds=time.perf_counter()-t,
                                               cpu_seconds=time.process_time()-c)

            def equity(model, value):
                counts["equity_attempted"] += 1
                index = len(row["assets"])
                need(index < 4, "at most four fixed asset equity calls")
                if index:
                    need(row["assets"][-1]["first_hit_completed"], "one equity/first-hit pair per asset")
                asset = {"asset": ASSET_ORDER[index], "equity_attempted": True,
                         "equity_completed": False, "first_hit_attempted": False,
                         "first_hit_completed": False}
                row["assets"].append(asset)
                t, c = time.perf_counter(), time.process_time()
                try:
                    result = original.equity(model, value)
                    counts["equity_completed"] += 1
                    asset["equity_completed"] = True
                    return result
                finally:
                    asset.update(equity_wall_seconds=time.perf_counter()-t,
                                 equity_cpu_seconds=time.process_time()-c)

            def first_hit(model, value):
                counts["first_hit_attempted"] += 1
                need(bool(row["assets"]), "first-hit requires current asset")
                asset = row["assets"][-1]
                need(asset["equity_completed"] and not asset["first_hit_attempted"],
                     "fixed first-hit order")
                asset["first_hit_attempted"] = True
                t, c = time.perf_counter(), time.process_time()
                try:
                    result = original.first_hit(model, value)
                    counts["first_hit_completed"] += 1
                    asset["first_hit_completed"] = True
                    return result
                finally:
                    asset.update(first_hit_wall_seconds=time.perf_counter()-t,
                                 first_hit_cpu_seconds=time.process_time()-c)

        try:
            need(counts["entries"] <= 141, "fixed point-entry cap")
            need(not self.busy and self.centered.REF.ClosedHX is original,
                 "serial unmodified graph class required")
            self.busy, entered = True, True
            encoded = grid_input(coordinates, row["codec"])
            row.update(input_digest=input_identity(coordinates), exact_decimal_input=encoded)
            self.centered.REF.ClosedHX = TrackedHX
            installed = True
            counts["point_attempted"] += 1
            row["point_attempted"] = True
            values = self.centered.point_observer(encoded)
            counts["point_returned"] += 1
            row["point_returned"] = True
            need(type(values) in (list, tuple), "point observer vector")
            row["selected_values_returned"] = len(values)
            need(len(values) == 7, "complete seven-observation vector")
            need(row["constructor"]["completed"] == 1 and len(row["assets"]) == 4 and
                 all(x["equity_completed"] and x["first_hit_completed"] for x in row["assets"]),
                 "normal point call has observed four asset method pairs")
            row["asset_cache_blocks_completed"] = 4
            converted = []
            for value in values:
                converted.append(mpi_interval(value, row["codec"]))
                counts["selected_intervals_decoded"] += 1
                row["selected_intervals_decoded"] += 1
            answer = tuple(converted)
        except BaseException as error:
            primary = error
            row.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            final_errors = []
            try:
                if installed:
                    if self.centered.REF.ClosedHX is not TrackedHX:
                        final_errors.append("instrumented class binding changed during the call")
                    self.centered.REF.ClosedHX = original
                    row["class_restored"] = self.centered.REF.ClosedHX is original
            except BaseException as error:
                final_errors.append(type(error).__name__ + ": " + str(error))
            finally:
                if entered:
                    self.busy = False
            try:
                if row["point_attempted"]:
                    row["CDF_requests_observed"] = len(self.centered.M.CDF_ARGUMENTS)
                    row["CDF_cache_entries_observed"] = len(self.centered.CACHE)
            except BaseException as error:
                final_errors.append(type(error).__name__ + ": " + str(error))
            row.update(wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu)
            if final_errors:
                row["finalization_errors"] = final_errors
            if primary is None and final_errors:
                row["status"] = "failed"
                raise RuntimeError("; ".join(final_errors))
        row["status"] = "completed"
        counts["observer_returned"] += 1
        return answer

