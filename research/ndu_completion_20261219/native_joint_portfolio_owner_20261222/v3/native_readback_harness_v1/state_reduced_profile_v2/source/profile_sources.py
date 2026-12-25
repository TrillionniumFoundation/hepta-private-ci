"""Source-only prospective Cargo profile capture; no subprocess, import of controller, or writes."""
import hashlib
import os
from pathlib import Path
import stat
import time
import tomllib

FIXED = {"CARGO_PROFILE_DEV_DEBUG":"0", "CARGO_PROFILE_DEV_INCREMENTAL":"false",
         "CARGO_INCREMENTAL":"0"}
FROZEN_FLAG_OVERRIDES = {"RUSTFLAGS":"", "CARGO_ENCODED_RUSTFLAGS":""}
FROZEN_WORKSPACE_TARGET_CONFIG = {"bytes":634,
    "sha256":"b8ae1cea341beb2d4a3c8fb81f97a96f4aee1fd53f769c57f140dfe949806a80"}
MAX_CONFIG_FILES = 64
MAX_CONFIG_BYTES = 1048576
MAX_ENV_BYTES = 65536

def relevant(name):
    return (name.startswith("CARGO_PROFILE_") or name == "CARGO_INCREMENTAL"
            or name in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","CARGO_BUILD_RUSTFLAGS")
            or (name.startswith("CARGO_TARGET_") and name.endswith("_RUSTFLAGS")))

def selected(environment):
    return {k:environment[k] for k in sorted(environment) if relevant(k)}

def _pin(data):
    return {"bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()}

def capture(parent_environment, base_overrides, cwd, root_manifest, cargo_home, argv, deadline):
    """Caller persists the returned private record before inspecting admitted.
    No supplied source is modified. This function has not been executed in this proposal.
    All future reads, including failed/partial reads, count inside the caller's original budget.
    """
    started = time.monotonic()
    problems, entries = [], []
    parent = selected(parent_environment)
    inherited_bytes = sum(len(k.encode())+len(v.encode()) for k,v in parent.items())
    if len(parent)>256 or inherited_bytes>MAX_ENV_BYTES:
        return {"admitted":False,"environment_complete":False,
                "problems":["PROFILE_ENVIRONMENT_CAP"],"profile_environment_keys":list(parent)}
    overrides = dict(base_overrides)
    for key,value in FROZEN_FLAG_OVERRIDES.items():
        if base_overrides.get(key)!=value:
            problems.append("FROZEN_HELPER_FLAG_OVERRIDE_MISMATCH:"+key)
    overrides.update(FIXED)
    effective = dict(parent_environment)
    effective.update(overrides)
    profile_env = selected(effective)
    unexpected = sorted(set(profile_env)-set(FIXED)-set(FROZEN_FLAG_OVERRIDES))
    if unexpected:
        problems.append("UNFROZEN_PROFILE_ENVIRONMENT:"+",".join(unexpected))
    cwd, root_manifest, cargo_home = Path(cwd), Path(root_manifest), Path(cargo_home)
    if not all(p.is_absolute() for p in (cwd,root_manifest,cargo_home)):
        problems.append("ABSOLUTE_PATHS_REQUIRED")
    expected = [argv[0] if argv else None,"build","--locked","--offline","--manifest-path",
                str(root_manifest),"--bin","hepta-native-state-id-readback-reference","-j","2"]
    if list(argv)!=expected:
        problems.append("UNFROZEN_ARGV_OR_EXTRA_PROFILE_CONFIG")
    if str(cargo_home)!=effective.get("CARGO_HOME"):
        problems.append("CARGO_HOME_MISMATCH")
    candidates, seen = [], set()
    for directory in (cwd,*cwd.parents):
        for leaf in ("config","config.toml"):
            path=directory/".cargo"/leaf
            if str(path) not in seen:
                seen.add(str(path));candidates.append(("possible_config",path))
    for leaf in ("config","config.toml"):
        path=cargo_home/leaf
        if str(path) not in seen:
            seen.add(str(path));candidates.append(("possible_config",path))
    candidates.append(("workspace_manifest",root_manifest))
    if len(candidates)>MAX_CONFIG_FILES:
        problems.append("CONFIG_FILE_COUNT_CAP")
        candidates=candidates[:MAX_CONFIG_FILES]
    total_bytes=0
    for kind,path in candidates:
        entry={"kind":kind,"path":str(path)}
        entries.append(entry)
        try:
            if time.monotonic()>=deadline:
                raise RuntimeError("PROGRAM_DEADLINE")
            try:
                before=path.lstat()
            except FileNotFoundError:
                entry["state"]="absent"
                if kind=="workspace_manifest":problems.append("ROOT_MANIFEST_ABSENT")
                continue
            if not stat.S_ISREG(before.st_mode) or stat.S_ISLNK(before.st_mode):
                raise ValueError("REGULAR_CONFIG_REQUIRED")
            if before.st_size>65536 or total_bytes+before.st_size>MAX_CONFIG_BYTES:
                raise ValueError("CONFIG_READ_CAP")
            with path.open("rb") as handle:
                data=handle.read(65537)
            total_bytes+=len(data)
            entry["observed_bytes"]=len(data)
            if total_bytes>MAX_CONFIG_BYTES:
                raise ValueError("CONFIG_READ_CAP")
            after=path.lstat()
            fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
            if len(data)!=before.st_size or any(getattr(before,k)!=getattr(after,k) for k in fields):
                raise ValueError("CONFIG_CHANGED_DURING_READ")
            entry.update(state="read",identity=_pin(data),
                         stat={k:getattr(after,k) for k in fields})
            doc=tomllib.loads(data.decode("utf-8"))
            profile=doc.get("profile",{})
            entry["profile_repr"]=repr(profile)
            if profile:
                problems.append("UNFROZEN_PROFILE_TABLE:"+str(path))
            if kind=="possible_config":
                entry["top_level_keys"]=sorted(doc)
                if "include" in doc:
                    entry["include_repr"]=repr(doc["include"])
                    problems.append("CONFIG_INCLUDE_CLOSURE_UNRESOLVED:"+str(path))
                env=doc.get("env",{})
                if not isinstance(env,dict):
                    raise ValueError("CONFIG_ENV_TABLE")
                profile_injections={k:repr(v) for k,v in env.items() if relevant(k)}
                entry["profile_environment_injections"]=profile_injections
                if profile_injections:
                    problems.append("CONFIG_PROFILE_ENV_INJECTION:"+str(path))
                build=doc.get("build",{})
                if not isinstance(build,dict):raise ValueError("CONFIG_BUILD_TABLE")
                entry["build_incremental_repr"]=repr(build.get("incremental"))
                entry["build_rustflags_repr"]=repr(build.get("rustflags"))
                if "rustflags" in build:
                    problems.append("UNFROZEN_BUILD_RUSTFLAGS:"+str(path))
                targets=doc.get("target",{})
                if not isinstance(targets,dict):raise ValueError("CONFIG_TARGET_TABLE")
                flags={}
                for target,value in targets.items():
                    if not isinstance(value,dict):raise ValueError("CONFIG_TARGET_SUBTABLE")
                    if "rustflags" in value:flags[target]=repr(value["rustflags"])
                entry["target_rustflags_repr"]=flags
                if flags:
                    recognized=(path==cwd/".cargo/config.toml"
                        and entry["identity"]==FROZEN_WORKSPACE_TARGET_CONFIG
                        and all(profile_env.get(k)==v for k,v in FROZEN_FLAG_OVERRIDES.items()))
                    if recognized:
                        entry["frozen_target_config"]="native_windows_stack_flags_exact_v1"
                    else:
                        problems.append("UNFROZEN_TARGET_RUSTFLAGS:"+str(path))
        except Exception as error:
            entry.update(state="failed",error={"type":type(error).__name__,"message":str(error)})
            problems.append("CONFIG_SOURCE_UNRESOLVED:"+str(path))
            if isinstance(error,RuntimeError) and str(error)=="PROGRAM_DEADLINE":
                break
    if time.monotonic()>=deadline:
        problems.append("PROGRAM_DEADLINE")
    return {"schema":"hepta.native-state.profile-snapshot.private.v3",
            "admitted":not problems,"environment_complete":True,"problems":problems,
            "parent_profile_environment":parent,
            "parent_origin":"Inherited process environment; upstream shell/file origin is unknown.",
            "effective_profile_environment":profile_env,
            "environment_origins":{k:("fixed PROFILE.json" if k in FIXED else
                "published v6 helper environment explicit empty override" if k in FROZEN_FLAG_OVERRIDES
                else "base overrides" if k in base_overrides else "inherited") for k in profile_env},
            "effective_overrides":overrides,
            "cwd":str(cwd),"manifest":str(root_manifest),"cargo_home":str(cargo_home),
            "argv":list(argv),"config_candidates":entries,"bytes_read":total_bytes,
            "wall_seconds":time.monotonic()-started,
            "source_scope":"Both config spellings recorded conservatively. Only the exact frozen cwd/.cargo/config.toml Windows flags file is recognized with the existing empty compiler-flag overrides; other target/build flags, nonempty profile tables, relevant env injections and includes remain rejected.",
            "effective_codegen_units_observed":False}

def public_projection(snapshot):
    """Raw inherited strings and parsed private config values do not enter publication."""
    return {"schema":"hepta.native-state.profile-snapshot.public.v3",
            "admitted":snapshot["admitted"],"environment_complete":snapshot["environment_complete"],
            "fixed_environment":dict(FIXED),
            "fixed_compiler_flag_environment":dict(FROZEN_FLAG_OVERRIDES),
            "profile_environment_keys":sorted(snapshot.get("effective_profile_environment",{})),
            "config_candidates":[{k:v for k,v in entry.items()
                                  if k in ("kind","path","state","identity","frozen_target_config")}
                                 for entry in snapshot.get("config_candidates",[])],
            "rejection_count":len(snapshot["problems"]),
            "upstream_environment_origins_known":False,
            "effective_codegen_units_observed":False}
