"""Freeze byte inputs and retained answers for review; never invoke an actor."""
import hashlib
import json
from pathlib import Path
import shutil
from ..integer_mass_bellman_20261231 import compiler
from . import raw, layout as L, build, static_check

CPU_SOURCE_SHA = "184a35ad9857d02de8de9badb6d1911d4410b71b9d939fb4fc810e536b8a9901"
MODEL_IDS = {
    "static": "cd008e90af5360908ae008739ac86713bde6be855fcab6a69578ec23b2b13f67",
    "switching_discount": "7c82d2b2d9e3a44472729f81ea53f1644149e36364ad57f87f1e48daddca117f",
    "expensive": "714528576dda953dc3a090478f5f5e2bbc77adb231d0e6f90be41aa6179e7054",
    "zero_discount": "985699ef607f804cfd0025544cb5355fa11e73271bec3076338678099cda068e",
    "deterministic_formal_boundary": "513d8278a2f04ea5b22bb7435c1443131c29e26fe182751ab9bbb09178de8f08",
    "negative_wait": "cc863ada71eac221b3a726b2e071a84fe9a54bd129a9d54044d6b7830c9feaa6",
}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(data)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def identity(data):
    return dict(bytes=len(data), sha256=raw.digest(data))


def prepare(retained, output):
    if raw.digest(Path(compiler.__file__).read_bytes()) != CPU_SOURCE_SHA:
        raise ValueError("unchanged exact compiler source required")
    source = build.source()
    structural = static_check.check(source)
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((retained/"REFERENCE_PROTOCOL.json").read_bytes())
    extracted = json.loads((retained/"RETAINED_RECORDS.json").read_bytes())
    records = extracted["records"]
    if (extracted["original_result_blob"] != "422178198df9800b30bc7ebaa3360c66b05817af"
            or len(records) != 240 or len(protocol["models"]) != 6):
        raise ValueError("complete unchanged retained panel required")
    for filename in ("REFERENCE_PROTOCOL.json", "RETAINED_RECORDS.json"):
        write(output/"retained"/filename, (retained/filename).read_bytes())
    models, configs = {}, {}
    wanted_fields = {"p", "h", "utility", "actionCost", "observationCost", "discount"}
    for item in protocol["models"]:
        name = item["name"]
        if name not in MODEL_IDS or name in models:
            raise ValueError("unexpected or repeated model")
        model = compiler.compile_model({key: item[key] for key in wanted_fields})
        if model.identity != MODEL_IDS[name]:
            raise ValueError("original compiled model identity differs")
        models[name], configs[name] = model, raw.pack_config(model)
        write(output/"configs"/(name+".compiled.json"), model.dumps())
        write(output/"configs"/(name+".bmc"), configs[name])
        save(output/"configs"/(name+".manifest.json"), raw.manifest(model))
    seen, schedule = set(), []
    for item in records:
        name, first, depth, masses = item["model"], item["first"], item["depth"], item["masses"]
        key = (name, first, depth, tuple(masses))
        if (key in seen or name not in models or type(first) is not bool or type(depth) is not int
                or depth not in protocol["horizons"] or masses not in protocol["masses"]):
            raise ValueError("retained query set differs")
        seen.add(key)
        for variant, prune in (("ordinary", False), ("pruned", True)):
            query = raw.pack_query([int(x) for x in masses], first, depth, prune)
            filename = "queries/"+format(len(schedule), "04d")+".bmi"
            write(output/filename, query)
            schedule.append(dict(index=len(schedule), model=name, variant=variant,
                first=first, depth=depth, masses=masses, query=filename, query_identity=identity(query),
                config="configs/"+name+".bmc", config_identity=identity(configs[name]),
                compiled_model_identity=models[name].identity, expected_retained=item[variant],
                independent_full_alpha_retained=item["reference"]))
    if len(seen) != 240 or len(schedule) != 480:
        raise ValueError("complete frozen grid missing")
    save(output/"SCHEDULE.json", schedule)
    template = raw.pack_output(0xa5)
    write(output/"OUTPUT_TEMPLATE.bmo", template)

    # These are unexecuted arithmetic boundary fixtures with closed-form values.
    # They are not new trained models, and use the raw numerical ABI rather than
    # pretending that enormous nonminimal denominators are canonical tiny profiles.
    qw, qg, maximum = (1 << 1024)-1, (1 << 128)-1, (1 << 4096)-1
    wide = []
    plans = [
        ("negative-full", False, 3, False, "negative", (maximum, maximum)),
        ("negative-pruned", False, 3, True, "negative", (maximum, maximum)),
        ("positive-genesis-full", True, 3, False, "positive", (maximum, maximum)),
        ("positive-genesis-pruned", True, 3, True, "positive", (maximum, maximum)),
        ("zero-gamma-ordinary", False, 3, False, "zero-gamma", (maximum, maximum)),
        ("zero-gamma-genesis", True, 3, True, "zero-gamma", (maximum, maximum)),
        ("zero-mass", False, 3, False, "negative", (0, 0)),
        ("negative-horizon-zero", True, 0, False, "negative", (maximum, 0)),
    ]
    for name, first, depth, prune, mode, masses in plans:
        config = bytearray(configs["static"])
        raw.put32(config, 32, L.D//2); raw.put32(config, 36, L.D//2)
        raw.put_unsigned(config, L.CONFIG_QW, qw, 32)
        raw.put_unsigned(config, L.CONFIG_QG, qg, 4)
        raw.put_unsigned(config, L.CONFIG_G, 0 if mode == "zero-gamma" else qg, 4)
        raw.put_unsigned(config, L.CONFIG_C, qw if mode == "negative" else 0, 32)
        for offset in L.CONFIG_CA:
            raw.put_unsigned(config, offset, 0 if mode == "positive" else qw, 32)
        for offset in L.CONFIG_U:
            raw.put_signed(config, offset, qw if mode == "positive" else -qw, 32)
        scale = 1 if depth == 0 else qg*L.D*(qg*L.D*L.D)**(depth-1) if first else (qg*L.D*L.D)**depth
        total = sum(masses)
        value = 0 if total == 0 or (mode == "zero-gamma" and depth) else (qw if mode == "positive" else -2*qw)*total*scale
        action = 2 if total and mode == "zero-gamma" and depth else 0
        expanded = bool(total and depth and not prune and mode != "zero-gamma")
        counters = dict(nodes=15 if expanded else 1, massKernelCalls=14 if expanded else 0,
            upperBoundStops=int(bool(total and depth and prune and mode != "zero-gamma")),
            zeroMassReturns=int(total == 0), zeroDiscountShortcuts=int(bool(total and depth and mode == "zero-gamma")))
        cfg_path, qry_path = "width/"+name+".bmc", "width/"+name+".bmi"
        query = raw.pack_query(masses, first, depth, prune)
        write(output/cfg_path, bytes(config)); write(output/qry_path, query)
        wide.append(dict(name=name, config=cfg_path, query=qry_path,
            config_identity=identity(bytes(config)), query_identity=identity(query),
            expected=dict(scaled_value=str(value), value_denominator=str(qw*scale), action=action,
                rank=action, children=[0, 0] if action == 2 else None, counters=counters),
            expected_source="closed-form constant terminal utilities; no recursive reference evaluation",
            scope="raw ABI arithmetic fixture; not a typed canonical model or natural task"))
    save(output/"WIDTH_FIXTURES.json", wide)

    base_config, base_query = configs["static"], raw.pack_query((1, 1), True, 3, False)
    reject = []
    specs = [
        ("config-truncated", "config", None, None, 10), ("query-truncated", "query", None, None, 10),
        ("output-truncated", "output", None, None, 10), ("config-magic", "config", 0, 0, 10),
        ("query-magic", "query", 0, 0, 10), ("output-magic", "output", 0, 0, 10),
        ("states", "config", 4, 3, 10), ("actions", "config", 8, 3, 10),
        ("maximum-horizon", "config", 12, 4, 10), ("probability-denominator", "config", 16, 1, 10),
        ("initial-bit-budget", "config", 20, 4097, 10), ("score-capacity", "config", 24, 175, 10),
        ("mass-capacity", "config", 28, 131, 10), ("reserved", "config", 48, 1, 10),
        ("first", "query", 4, 2, 10), ("horizon", "query", 8, 4, 10), ("prune", "query", 12, 2, 10),
        ("emission", "config", 32, L.D+1, 11), ("hazard", "config", 36, L.D//2+1, 11),
        ("zero-qw", "config", L.CONFIG_QW, 0, 11), ("zero-qg", "config", L.CONFIG_QG, 0, 11),
        ("gamma-above-one", "config", L.CONFIG_G, 2, 11), ("observation-cost", "config", L.CONFIG_C, 65, 11),
        ("late-negative-zero", "config", L.CONFIG_U[3], 1, 11),
        ("action-cost-zero", "config", L.CONFIG_CA[0], 65, 11),
        ("action-cost-one", "config", L.CONFIG_CA[1], 65, 11),
        ("late-utility-magnitude", "config", L.CONFIG_U[3]+4, 65, 11),
        ("late-sign", "config", L.CONFIG_U[3], 2, 11),
        ("declared-config-extent", "config", 40, 1, 10), ("config-version", "config", 44, 2, 10),
        ("output-version", "output", 4, 2, 10), ("output-score-capacity", "output", 8, 175, 10),
    ]
    for name, role, offset, value, status in specs:
        buffers = dict(config=bytearray(base_config), query=bytearray(base_query), output=bytearray(template))
        if offset is None:
            buffers[role] = buffers[role][:-1]
        else:
            raw.put32(buffers[role], offset, value)
        if name == "late-negative-zero":
            raw.put_unsigned(buffers["config"], L.CONFIG_U[3]+4, 0, 32)
        paths = {}
        for key, data in buffers.items():
            path = "rejections/"+name+"."+key
            write(output/path, bytes(data)); paths[key] = dict(path=path, **identity(bytes(data)))
        reject.append(dict(name=name, buffers=paths, expected_status=status, expected_output="byte-exact unchanged"))
    save(output/"REJECTIONS.json", reject)
    own = Path(__file__).parent
    for path in sorted(own.iterdir()):
        if path.suffix in (".py", ".md", ".hepta"):
            write(output/"source"/path.name, path.read_bytes())
    write(output/"dependencies"/"compiler.py", Path(compiler.__file__).read_bytes())
    save(output/"STATIC_RESULT.json", structural)
    result = dict(schema="hepta.integer-mass-bellman-hia-review-plan.v1",
        status="frozen source/inputs for compiler and budget review; native execution not yet authorized",
        exact_hepta_pin="4959d90065628ef211531e7272e74d4f980d11b3",
        source_sha256=raw.digest(source.encode()), output_bytes=L.OUTPUT_BYTES,
        source_models=MODEL_IDS, retained_record_count=240, equivalence_calls=480,
        width_closed_form_calls=8, rejection_calls=32, proposed_owned_native_calls=520,
        build_admission_calls="must be planned and counted separately before any service installation",
        cold_execution="not in this proposal; any addition requires a distinct frozen budget",
        max_attempts_per_case=1, on_failure="stop, retain exact intent/receipt/buffers; no automatic replay",
        on_unknown="do not invoke again; recover service evidence or preserve unknown",
        expected_arithmetic="exact integers; compare retained rational values by cross multiplication",
        scopes=["same 480 fixed conditions as completed CPU qualification",
                "eight separately labeled raw-arithmetic width fixtures",
                "32 raw input rejections with exact unchanged output"],
        hia_compiler_invocations=0, native_calls=0, model_queries=0,
        gradient_steps=0, new_natural_samples=0, production_adoption=False)
    save(output/"PROTOCOL.json", result)
    manifest = {str(path.relative_to(output)): identity(path.read_bytes())
                for path in sorted(output.rglob("*")) if path.is_file()}
    save(output/"FROZEN.json", manifest)
    return result
