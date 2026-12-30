"""Import only hash-pinned original source bytes; no legacy checkpoint loader."""
import importlib.util
from pathlib import Path
import sys
import types

from capture_io import read_original, require


MODULE_ORDER = (
    "natural_text_frozen_hcsn.config", "natural_text_frozen_hcsn.model",
    "text_models", "image_models", "speech_models", "prepare_train_batch4",
    "model_data", "context_stream", "training_models",
)


def import_originals(inputs):
    require(set(inputs["import_modules"]) == set(MODULE_ORDER), "nine fixed original modules")
    root = Path(inputs["original_root"]) / "science_repo"
    package_name = "natural_text_frozen_hcsn"
    require(package_name not in sys.modules and all(n not in sys.modules for n in MODULE_ORDER),
            "no already imported original source substitution")
    sys.dont_write_bytecode = True
    package = types.ModuleType(package_name)
    package.__path__ = [str(root / "tools/hcsn/direct_stem_20261227/upstream")]
    package.__package__ = package_name
    sys.modules[package_name] = package
    source_rows = {r["relative_path"]: r for r in inputs["source_files"]}
    modules, observations = {}, {}
    for name in MODULE_ORDER:
        relative = inputs["import_modules"][name]
        pin = source_rows[relative]
        source = {**pin, "relative_path": "science_repo/" + relative}
        raw, identity = read_original(inputs, source)
        path = root / relative
        module = types.ModuleType(name)
        module.__file__, module.__package__ = str(path), name.rpartition(".")[0]
        module.__spec__ = importlib.util.spec_from_loader(name, loader=None, origin=str(path))
        sys.modules[name] = module
        exec(compile(raw, str(path), "exec"), module.__dict__)
        require(sys.modules[name] is module and module.__file__ == str(path), "original module origin")
        modules[name], observations[name] = module, identity
    allowed = {str(root / relative) for relative in inputs["import_modules"].values()}
    for module in tuple(sys.modules.values()):
        name = getattr(module, "__file__", None)
        if name and str(name).startswith(str(root) + "/"):
            require(str(name) in allowed, "unexpected original source module imported")
    return modules, observations
