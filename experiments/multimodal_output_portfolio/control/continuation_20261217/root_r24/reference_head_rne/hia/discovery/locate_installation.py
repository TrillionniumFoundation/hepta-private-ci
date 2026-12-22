"""Bounded read-only top-level module-location discovery; no Hepta imports."""
import importlib.machinery
import json
import os
import resource
import site
import sys
import sysconfig
import time

started, cpu_started = time.monotonic(), time.process_time()
def require(value, message):
    if not value:
        raise ValueError(message)
def budget():
    require(time.monotonic() - started < 8, "source-location wall budget")
    require(time.process_time() - cpu_started < 4, "source-location CPU budget")
def lower(which, soft, hard):
    a, b = resource.getrlimit(which)
    bounded = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    h = bounded(b, hard)
    resource.setrlimit(which, (min(bounded(a, soft), h), h))
lower(resource.RLIMIT_AS, 256 * 1024 * 1024, 256 * 1024 * 1024)
lower(resource.RLIMIT_CPU, 5, 6)
lower(resource.RLIMIT_CORE, 0, 0)
lower(resource.RLIMIT_FSIZE, 1024 * 1024, 1024 * 1024)
lower(resource.RLIMIT_NOFILE, 64, 64)
require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
        "isolated -I -S -B discovery required")
require(not any(name == "hepta" or name.startswith("hepta.") for name in sys.modules),
        "Hepta must not be preloaded")
require("sitecustomize" not in sys.modules and "usercustomize" not in sys.modules,
        "no site startup customization")
hooks = [(getattr(h, "__module__", ""), getattr(h, "__qualname__", "")) for h in sys.path_hooks]
require(set(hooks) <= {("zipimport", "zipimporter"),
                     ("_frozen_importlib_external", "FileFinder.path_hook.<locals>.path_hook_for_FileFinder")},
        "only standard nonexecuting path finders")
paths, sources, omitted_relative = [], {}, 0
def add(path, origin):
    global omitted_relative
    if not isinstance(path, str) or not path:
        return
    if not os.path.isabs(path):
        omitted_relative += 1
        return
    require("\0" not in path and len(path) <= 4096, "bounded absolute search path")
    if path not in sources:
        require(len(paths) < 32, "finite source-location paths")
        paths.append(path)
        sources[path] = []
    sources[path].append(origin)
for path in sys.path:
    add(path, "isolated interpreter sys.path")
for name in ("purelib", "platlib"):
    add(sysconfig.get_path(name), "sysconfig." + name)
for path in site.getsitepackages():
    add(path, "stdlib site.getsitepackages without site.main")
user_site = site.getusersitepackages()
for path in ([user_site] if isinstance(user_site, str) else user_site):
    add(path, "stdlib computed user-site; not activated")
for path in os.environ.get("PYTHONPATH", "").split(os.pathsep):
    add(path, "inherited PYTHONPATH read as data; -I did not activate it")
observed = []
for path in paths:
    budget()
    spec = importlib.machinery.PathFinder.find_spec("hepta", [path])
    locations = [] if spec is None or spec.submodule_search_locations is None else list(spec.submodule_search_locations)
    require(len(locations) <= 16 and all(isinstance(v, str) and len(v) <= 4096 for v in locations),
            "bounded package locations")
    origin = None if spec is None else spec.origin
    require(origin is None or isinstance(origin, str) and len(origin) <= 4096, "bounded module origin")
    observed.append({"search_path": path, "path_sources": sources[path],
                     "exists": os.path.exists(path), "found": spec is not None,
                     "origin": origin, "package_locations": locations,
                     "loader_type": None if spec is None or spec.loader is None else
                     type(spec.loader).__module__ + "." + type(spec.loader).__qualname__})
require(not any(name == "hepta" or name.startswith("hepta.") for name in sys.modules),
        "location lookup must not import Hepta")
require("sitecustomize" not in sys.modules and "usercustomize" not in sys.modules,
        "lookup must not activate site hooks")
report = {"schema": "hepta.hia.reference-head.source-location.v1",
          "complete": True, "host_scope": "this explicit ROG Python discovery process; not the MCP worker environment",
          "python_executable": sys.executable, "python_version": sys.version,
          "prefix": sys.prefix, "base_prefix": sys.base_prefix, "cwd": os.getcwd(),
          "searched": observed, "omitted_relative_paths": omitted_relative,
          "hepta_imported": False, "site_startup_executed": False,
          "pth_files_executed": False, "hia_compiler_executed": False, "hepta_source_files_read": False,
          "selected_owner_environment_changed": False, "full_compiler_identity": False,
          "absence_scope": "No result means only absent from these explicit observed search paths.",
          "process_cpu_seconds": time.process_time() - cpu_started,
          "wall_seconds": time.monotonic() - started}
encoded = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
require(len(encoded.encode()) <= 65536, "bounded complete discovery report")
budget()
print(encoded, flush=True)
budget()
