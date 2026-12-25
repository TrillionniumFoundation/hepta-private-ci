"""Post-hoc finite-table diagnosis; no model imports or model execution."""
import argparse
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import time
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
PRICE = F(1, 2000)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def finite_fraction(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("An original finite binary64 terminal value is required")
    return F.from_float(value)


def record(value):
    return {"exact": str(value), "float_display": float(value)}


def dec(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def paths_expected():
    edges = tuple(product((1, 2), (-1, 1)))
    return {(), *((edge,) for edge in edges), *product(edges, repeat=2)}


def analyze_context(rows):
    indexed = {}
    for row in rows:
        path = tuple(tuple(edge) for edge in row["path"])
        if path in indexed or path not in paths_expected():
            raise ValueError("Duplicate or unexpected physical path")
        depth = len(path)
        if row["depth"] != depth or row["work_units"] != 4 + 18 * depth:
            raise ValueError("Path tariff differs from the fixed cap40 profile")
        terminal = finite_fraction(row["original_terminal_ce"])
        net = terminal - PRICE * row["work_units"]
        if abs(finite_fraction(row["external_net_terminal_ce"]) - net) > F(1, 10**14):
            raise ValueError("Saved net CE differs from the tariff beyond declared rounding tolerance")
        if abs(finite_fraction(row["cost"]) - PRICE * row["work_units"]) > F(1, 10**16):
            raise ValueError("Saved cost differs from canonical tariff")
        indexed[path] = (terminal, net)
    if set(indexed) != paths_expected():
        raise ValueError("All 21 physical stopping paths are required")
    root_terminal, root_net = indexed[()]
    refinements = [(path, value) for path, value in indexed.items() if path]
    gaps = [(path, root_net - value[1]) for path, value in refinements]
    threshold = max([F(0)] + [(value[0] - root_terminal) / (18 * len(path))
                              for path, value in refinements])
    smallest = min(gaps, key=lambda item: item[1])
    best = max(indexed, key=lambda path: indexed[path][1])
    return {"emit_gross": record(root_terminal), "emit_net": record(root_net),
            "maximum_path_net": record(indexed[best][1]), "maximum_path": best,
            "minimum_refinement_gap": record(smallest[1]), "minimum_gap_path": smallest[0],
            "path_dominance_price_threshold": record(threshold),
            "all_paths_weakly_dominated_by_emit": all(gap >= 0 for _, gap in gaps),
            "all_refined_paths_strictly_dominated": all(gap > 0 for _, gap in gaps),
            "refined_paths_beating_emit": sum(gap < 0 for _, gap in gaps),
            "per_depth_maximum_gross_gain": {
                str(d): record(max(value[0] - root_terminal for path, value in refinements if len(path) == d))
                for d in (1, 2)},
            "path_gaps": [{"path": path, "emit_minus_path_net": record(gap)} for path, gap in gaps]}


def summarize(contexts):
    with localcontext() as ctx:
        ctx.prec = 90
        eta, floor = Decimal(4), Decimal(1) / 8
        roots = [dec(F(row["emit_net"]["exact"])) for row in contexts]
        ceilings = [dec(F(row["maximum_path_net"]["exact"])) for row in contexts]
        margins = [dec(F(row["minimum_refinement_gap"]["exact"])) for row in contexts]
        mean = lambda values: sum(values, Decimal(0)) / Decimal(len(values))
        emit = -(mean([(-eta * value).exp() for value in roots])).ln() / eta
        ceiling = -(mean([(-eta * value).exp() for value in ceilings])).ln() / eta
        strict = all(row["all_refined_paths_strictly_dominated"] for row in contexts)
        floor_bound = None
        if strict:
            moments = [(-eta * root).exp() * (1 - floor + floor * (eta * gap).exp())
                       for root, gap in zip(roots, margins)]
            bound = -mean(moments).ln() / eta
            floor_bound = {"external_ce_upper_decimal90": str(bound),
                           "emit_minus_upper_decimal90": str(emit - bound)}
    return {"contexts": len(contexts),
            "weakly_dominated_contexts": sum(row["all_paths_weakly_dominated_by_emit"] for row in contexts),
            "strictly_dominated_contexts": sum(row["all_refined_paths_strictly_dominated"] for row in contexts),
            "minimum_refinement_gap": record(min(F(row["minimum_refinement_gap"]["exact"]) for row in contexts)),
            "maximum_price_threshold": record(max(F(row["path_dominance_price_threshold"]["exact"]) for row in contexts)),
            "emit_external_ce_decimal90": str(emit), "arbitrary_path_ce_ceiling_decimal90": str(ceiling),
            "floor_external_bound": floor_bound}


def source_identity():
    raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    for name, meta in json.loads(raw)["files"].items():
        data = (HERE / name).read_bytes()
        if len(data) != meta["bytes"] or sha(data) != meta["sha256"]:
            raise ValueError("Frozen analysis source differs: " + name)
    return sha(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    identity = source_identity()
    protocol = json.loads((HERE / "PROTOCOL.json").read_bytes())
    raw = args.archive.read_bytes()
    if len(raw) != protocol["archive"]["bytes"] or sha(raw) != protocol["archive"]["sha256"]:
        raise ValueError("Original archive differs")
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {"schema": "hepta.saved-path-dominance.result.v1", "source_manifest_sha256": identity,
              "post_hoc_analysis": True, "model_imports": 0, "model_calls": 0, "training_updates": 0,
              "new_contexts": 0, "old_qualification_repeated": False, "panels": {}}
    try:
        with zipfile.ZipFile(args.archive) as archive:
            manifest = json.loads(archive.read("ARCHIVE_MANIFEST.json"))
            if set(archive.namelist()) != set(manifest) | {"ARCHIVE_MANIFEST.json"} or archive.testzip() is not None:
                raise ValueError("Archive closure or CRC differs")
            for name, meta in manifest.items():
                data = archive.read(name)
                if len(data) != meta["bytes"] or sha(data) != meta["sha256"]:
                    raise ValueError("Original archive member differs: " + name)
            result["original_archive_members_rehashed"] = len(manifest)
            for panel, pin in protocol["panels"].items():
                data = archive.read(pin["member"])
                if len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
                    raise ValueError("Original path-table identity differs")
                tables = json.loads(data)
                if sorted(tables) != sorted(pin["models"]):
                    raise ValueError("Original model set differs")
                result["panels"][panel] = {}
                for model in pin["models"]:
                    groups = defaultdict(list)
                    for row in tables[model]:
                        groups[row["context"]].append(row)
                    if set(groups) != set(range(pin["contexts"])):
                        raise ValueError("Context set differs")
                    contexts = []
                    for context in range(pin["contexts"]):
                        with (args.out / "PREFIX.jsonl").open("a") as stream:
                            stream.write(json.dumps({"phase": "begin_context", "panel": panel, "model": model, "context": context}) + "\n")
                        row = {"context": context, **analyze_context(groups[context])}
                        with (args.out / "PREFIX.jsonl").open("a") as stream:
                            stream.write(json.dumps({"phase": "context_result", "panel": panel, "model": model, **row}) + "\n")
                        contexts.append(row)
                    result["panels"][panel][model] = {"summary": summarize(contexts), "contexts": contexts}
        if source_identity() != identity:
            raise ValueError("Analysis source changed during execution")
        result.update(completed=True, wall_seconds=time.perf_counter() - started)
        write(args.out / "RESULT.json", result)
        print(json.dumps({panel: {model: rows["summary"] for model, rows in models.items()}
                          for panel, models in result["panels"].items()}, indent=2))
    except BaseException as error:
        write(args.out / "FAILURE.json", {"error_type": type(error).__name__, "message": str(error),
                                         "traceback": traceback.format_exc(), "partial": result})
        raise
    finally:
        files = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                 for path in sorted(args.out.iterdir()) if path.is_file() and path.name != "FILE_MANIFEST.json"}
        write(args.out / "FILE_MANIFEST.json", {"files": files})


if __name__ == "__main__":
    main()
