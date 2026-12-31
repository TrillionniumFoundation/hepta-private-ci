"""Select Hepta explicitly without shadowing the owning tools namespace."""
import hashlib
import importlib
import inspect
from pathlib import Path
import sys
import types


def load_hia(hepta_root):
    root = Path(hepta_root).resolve(strict=True)
    for name, module in tuple(sys.modules.items()):
        if name == "hepta" or name.startswith("hepta."):
            filename = getattr(module, "__file__", None)
            if filename and not Path(filename).resolve().is_relative_to(root/"hepta"):
                raise ValueError("another Hepta checkout is already loaded")
    sys.path.insert(0, str(root))
    service = importlib.import_module("hepta.hia_agent_service")
    if Path(inspect.getfile(service)).resolve().parent != root/"hepta":
        raise ValueError("HIA service path mismatch")
    alias = "_hcsn_hia_tools_"+hashlib.sha256(str(root).encode()).hexdigest()[:16]
    if alias not in sys.modules:
        package = types.ModuleType(alias)
        package.__package__ = alias
        package.__path__ = [str(root/"tools")]
        sys.modules[alias] = package
    elif sys.modules[alias].__path__ != [str(root/"tools")]:
        raise ValueError("HIA client namespace conflict")
    client = importlib.import_module(alias+".hia_agent_native_qualification")
    if Path(inspect.getfile(client)).resolve() != root/"tools/hia_agent_native_qualification.py":
        raise ValueError("HIA client path mismatch")
    return service.HIAAgentService, client.Session, client.ToolClient
