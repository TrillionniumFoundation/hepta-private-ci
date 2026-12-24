"""Original703 byte scope relocated to the explicitly qualified physical epoch."""
import os
from pathlib import Path
import sys
from bootstrap import need
from recovered_runtime import SITE, BOOT_PATHS, Reader, bound_row, epoch_facts, same

STDLIB=Path("/usr/lib/python3.14")
RANDOM_EXTENSIONS=("bit_generator","_bounded_integers","_common","_generator","_mt19937",
                   "_pcg64","_philox","_sfc64","mtrand")


def collect_profile():
    reader=Reader()
    try:
        binding,result,saved=epoch_facts(reader)
        extra=saved["RUNTIME_EXTRA.json"]
        need(extra["schema"]=="hepta.e96.relocated-runtime-extra.v1" and extra["original_members"]==703
             and len(extra["files"])==703 and extra["startup_sys_path"]==BOOT_PATHS,
             "same_703_relocated_runtime_contract")
        need(STDLIB.resolve(strict=True)==STDLIB and SITE.resolve(strict=True)==SITE
             and (SITE/"numpy/random").resolve(strict=True)==SITE/"numpy/random","fixed_runtime_roots")
        actual=set(); traversed=0
        def error(exc):
            raise exc
        for directory,dirs,names in os.walk(STDLIB,followlinks=False,onerror=error):
            traversed+=len(dirs)+len(names)
            need(traversed<=65536,"stdlib_metadata_entry_cap")
            for name in dirs:
                need(not (Path(directory)/name).is_symlink(),"no_implicit_stdlib_directory_link")
            for name in names:
                path=Path(directory)/name
                if path.suffix in (".py",".so"):
                    actual.add(str(path))
        actual.update(str(SITE/"numpy/random"/(n+".cpython-314-x86_64-linux-gnu.so")) for n in RANDOM_EXTENSIONS)
        actual.update(str(SITE/"numpy/random"/n) for n in ("__init__.py","_pickle.py"))
        archive=Path("/usr/lib/python314.zip")
        need(not archive.exists() and not archive.is_symlink() and actual==set(extra["files"]),
             "complete_stdlib_and_eleven_rng_set")
        for name,row in extra["files"].items():
            need(name==row["path"],"runtime_extra_key_equals_path")
            bound_row(reader,row)
        return extra,reader.obs
    except BaseException as exc:
        reader.note(exc)
        raise


def collect_files():
    return collect_profile()[0]["files"]


def check(extra,root,science_loaded):
    current,observed=collect_profile()
    need(same(extra,current),"metadata_frozen_extra_equals_actual_D_extra")
    expected=BOOT_PATHS[:]
    if science_loaded:
        expected=[str(root/"source"),str(root/"source/references"),*expected,str(SITE)]
    need(sys.path==expected and "sitecustomize" not in sys.modules and "usercustomize" not in sys.modules,
         "explicit_new_epoch_import_path")
    return dict(files=extra["files"],startup_sys_path=extra["startup_sys_path"],registered_gate_IO=observed,
                scope="Current full SHA/natural identities of all original703 relocated stdlib/RNG sources; D separately verified the full installed library.")
