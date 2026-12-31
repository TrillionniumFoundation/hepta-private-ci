"""One actual HIA startup image, captured unchanged by every native source child.

The producer still executes once per original bounded package. Reuse concerns
the immutable launcher image, never a result or an execution receipt.
"""
from pathlib import Path
import json
import struct

import native_producer_budget as budget

SCHEMA = "codex.hia.native-source-shared-startup.v1"
POLICY = "one-native-startup-image-for-complete-source-batches-v1"
FIXED = {
    "startup_reuse_policy": POLICY,
    "startup_text_backend": "native-hia-elf-remainders-v1",
    "startup_object_backend": "native-hia-elf-remainders-v1",
    "entry_packing_backend": "native-hia-producer-entry-window-v1",
    "runtime_startup_assembler": False, "startup_commands": [],
}
FILES = {"execution_image_sha256": "execution.elf", "budget_object_sha256": "budget.o",
         "budget_binary_sha256": "budget.bin", "budget_request_sha256": "budget.request.bin"}
RECIPES = {"budget_object_recipe_sha256": "budget_object",
           "launcher_text_recipe_sha256": "launcher_text",
           "entry_packing_recipe_sha256": "producer_entry_packing"}


def prepare(config_path, compiler, directory, text_builder):
    from native_source_batches import COMMON, decode, require, sha
    from native_source_producer import SOURCES, select
    directory = Path(directory)
    values, captured = select(config_path, compiler)
    root = Path(__file__).resolve().parent
    captured.update({root / name: (root / name).read_bytes() for name in SOURCES.values()})
    roles = {"config_sha256": "config", "producer_sha256": "producer",
             "producer_manifest_sha256": "manifest", "cold_report_sha256": "cold_report"}
    for key, file in COMMON.items():
        (directory / file).write_bytes(values[roles[key]])
    image, commands = budget.wrap(values["producer"], directory,
                                  text_builder=text_builder, entry_packer=text_builder)
    require(commands == [], "shared native startup invoked a host assembler")
    (directory / "execution.elf").write_bytes(image)
    record = {"schema": SCHEMA, "status": "built", **FIXED,
              "compiler_sha256": sha(Path(compiler).read_bytes()),
              "budget_profile": budget.PROFILE, "limits": budget.LIMITS,
              **{"budget_" + key: value for key, value in budget.LIMITS.items()},
              **{key: sha((directory / file).read_bytes()) for key, file in {**COMMON, **FILES}.items()},
              **{key: text_builder.rows[operation] for key, operation in RECIPES.items()},
              **{key: sha(captured[root / file]) for key, file in SOURCES.items()},
              "runtime_python": True, "whole_native_delivery_qualified": False}
    raw = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
    (directory / "shared-startup.json").write_bytes(raw)
    captured.update(text_builder.inputs)
    captured.update({directory / file: (directory / file).read_bytes()
                     for file in [*COMMON.values(), *FILES.values(), "shared-startup.json"]})
    require(all(path.read_bytes() == raw for path, raw in captured.items()),
            "shared startup changed during native emission")
    return {"directory": directory, "record": decode(raw), "sha256": sha(raw), "inputs": captured}


def consume(shared, values, directory):
    from native_source_batches import COMMON, require, sha
    directory = Path(directory)
    record, original = shared["record"], shared["directory"]
    require(all(path.read_bytes() == raw for path, raw in shared["inputs"].items()),
            "shared native startup changed before child execution")
    roles = {"config_sha256": "config", "producer_sha256": "producer",
             "producer_manifest_sha256": "manifest", "cold_report_sha256": "cold_report"}
    require(all(values[roles[key]] == (original / file).read_bytes() for key, file in COMMON.items()),
            "native child selected a different shared producer")
    for file in [*FILES.values(), "shared-startup.json"]:
        (directory / file).write_bytes((original / file).read_bytes())
    fields = {"schema": "codex.hia.native-source-producer.v5", **FIXED,
              **{key: record[key] for key in [*FILES, *RECIPES]},
              "shared_startup_receipt_sha256": shared["sha256"],
              "startup_adapter_owner": "HIA fixed Linux startup-budget object emitter",
              "host_owner": "Python captured shared image transport, ordered custody and receipts",
              "native_owner": "HIA startup-budget object emission, launcher text extraction, producer entry packing and source compilation"}
    require(sha((directory / "shared-startup.json").read_bytes()) == shared["sha256"],
            "native child copied a different shared startup")
    return (directory / "execution.elf").read_bytes(), [], fields, dict(shared["inputs"])


def admit(directory, receipt, compiler_sha256, source_root, bind):
    from native_source_batches import COMMON, decode, exact, require, sha
    from native_source_producer import SOURCES
    directory, source_root = Path(directory), Path(source_root)
    record = decode(bind(directory / "shared-startup.json", receipt["shared_startup_receipt_sha256"]))
    fixed = {"schema": SCHEMA, "status": "built", **FIXED,
             "compiler_sha256": compiler_sha256, "budget_profile": budget.PROFILE,
             "limits": budget.LIMITS, "runtime_python": True, "whole_native_delivery_qualified": False,
             **{"budget_" + key: value for key, value in budget.LIMITS.items()}}
    require(all(exact(record.get(k), v) for k, v in fixed.items()) and
            all(exact(receipt.get(k), v) for k, v in FIXED.items()),
            "shared native startup identity or original budget differs")
    require(set(record) == {*fixed, *COMMON, *FILES, *RECIPES, *SOURCES},
            "shared native startup fields differ")
    for key, file in SOURCES.items():
        require(record[key] == receipt[key], "shared startup helper source differs")
        bind(source_root / file, record[key])
    values = {}
    for key, file in {**COMMON, **FILES}.items():
        require(record[key] == receipt[key], "shared native startup bytes differ")
        values[file] = bind(directory / file, record[key])
    for key in RECIPES:
        require(record[key] == receipt[key] and isinstance(record[key], str) and
                len(record[key]) == 64 and all(c in "0123456789abcdef" for c in record[key]),
                "shared native startup recipe binding differs")
    require(values["budget.request.bin"] == b"\x01" + bytes(15) and len(values["budget.o"]) == 960,
            "shared native startup adapter profile differs")
    image, stub, execution = (values[name] for name in ("producer.elf", "budget.bin", "execution.elf"))
    expected = (b"\x7fELF\x02\x01\x01\0" + bytes(8), 2, 62, 1, 0x4000B0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    require(len(image) >= 176 and len(stub) == 244 and stub[-8:] == bytes(8) and
            struct.unpack_from("<16sHHIQQQIHHHHHH", image) == expected and
            struct.unpack_from("<IIQQQQQQ", image, 64) == (1, 5, 0, 0x400000, 0x400000, len(image), len(image), 4096) and
            struct.unpack_from("<IIQQQQQQ", image, 120) == (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
            "shared native startup original closed ELF differs")
    start = (len(image) + 15) & ~15
    require(len(execution) == start + len(stub) and execution[:24] == image[:24] and
            execution[32:96] == image[32:96] and execution[112:len(image)] == image[112:] and
            execution[len(image):start] == bytes(start - len(image)) and execution[start:-8] == stub[:-8] and
            struct.unpack_from("<Q", execution, 24)[0] == 0x400000 + start and
            struct.unpack_from("<QQ", execution, 96) == (len(execution), len(execution)) and
            struct.unpack_from("<Q", execution, len(execution) - 8)[0] == 0x4000B0,
            "shared execution image differs from the native launcher product")
    return record
