"""Load the exact original seven-file Hepta dependency closure without editing it."""

import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys


class Backend:
    def __init__(self, package_path, manifest):
        self.package_path = Path(package_path).resolve()
        self.files = json.loads(Path(manifest).read_text())["files"]
        self.verify()
        name = "_hepta_common_primal_" + hashlib.sha256(str(self.package_path).encode()).hexdigest()[:16]
        spec = importlib.util.spec_from_file_location(name, self.package_path / "__init__.py",
                                                     submodule_search_locations=[str(self.package_path)])
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        self.forward = importlib.import_module(name + ".sampled_hepta_inference_v3")
        self.gradient = importlib.import_module(name + ".sampled_hepta_torch_logmass_v5")
        self.core = importlib.import_module(name + ".sampled_hepta_core_v3")

    def verify(self):
        for relative, expected in self.files.items():
            if Path(relative).name != relative or hashlib.sha256((self.package_path / relative).read_bytes()).hexdigest() != expected:
                raise ValueError("Frozen backend source differs: " + relative)
