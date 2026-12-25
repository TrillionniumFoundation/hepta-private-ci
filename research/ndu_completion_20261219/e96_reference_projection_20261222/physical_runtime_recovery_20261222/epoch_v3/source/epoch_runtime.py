"""Explicit fixed-byte mapping and finite cases for the new physical runtime epoch."""
import ctypes
import os
from pathlib import Path
import stat
import struct
import sys
from recovery_install_io import ROOT, SITE, VENV, inventory, need

OLD_SITE=Path("/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages")
STDLIB=Path("/usr/lib/python3.14")
BITS=("0000000000000000","8000000000000000","0000000000000001","8000000000000001",
      "0010000000000000","3ff0000000000000","7fefffffffffffff","ffefffffffffffff")


def mapped(path):
    path=Path(path)
    return SITE/path.relative_to(OLD_SITE) if path.is_relative_to(OLD_SITE) else path


def metadata(path):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"new_runtime_regular_single_link")
    return dict(device=st.st_dev,inode=st.st_ino,bytes=st.st_size,mode=stat.S_IMODE(st.st_mode),
                nlink=st.st_nlink,uid=st.st_uid,gid=st.st_gid,mtime_ns=st.st_mtime_ns,ctime_ns=st.st_ctime_ns)


def links(path,expected):
    cursor=path
    for row in expected:
        need(str(cursor)==row["path"] and cursor.parent.resolve(strict=True)==cursor.parent
             and cursor.is_symlink() and os.readlink(cursor)==row["target"],"fixed_system_runtime_link")
        target=Path(row["target"])
        cursor=target if target.is_absolute() else Path(os.path.abspath(cursor.parent/target))
    need(not cursor.is_symlink() and path.resolve(strict=True)==cursor,"complete_runtime_link_chain")
    return cursor


def bind_file(stage,path,expected,chain,installed):
    target=links(path,chain)
    before=metadata(target)
    if target.is_relative_to(VENV):
        value=installed[target.relative_to(VENV).as_posix()]
        need(value==expected,"installed_payload_matches_original_runtime_bytes")
    else:
        value=stage.files.hashed(target,expected)
        stage.originals.append((target,expected))
    after=metadata(target)
    need(before==after and target==links(path,chain),"stable_runtime_target_and_links")
    return dict(path=str(path),resolved=str(target),links=chain,**value,natural=after)


def pin703(stage,old,installed):
    need(old["schema"]=="hepta.selected-qplus-path.runtime-extra.v1"
         and len(old["files"])==703 and old["startup_sys_path"]==
         ["/usr/lib/python314.zip","/usr/lib/python3.14","/usr/lib/python3.14/lib-dynload"],
         "original_703_runtime_contract")
    need(not Path("/usr/lib/python314.zip").exists() and not Path("/usr/lib/python314.zip").is_symlink(),
         "no_unpinned_stdlib_archive")
    expected={}; seen=set()
    for name,row in old["files"].items():
        stage.check()
        need(name==row["path"] and type(row["bytes"]) is int and row["bytes"]>=0,"original_extra_row")
        path=mapped(name)
        chain=[] if Path(name).is_relative_to(OLD_SITE) else row["links"]
        if Path(name).is_relative_to(OLD_SITE):
            need(not row["links"] and Path(name).is_relative_to(OLD_SITE/"numpy/random"),
                 "only_eleven_package_rng_relocations")
        expected[str(path)]=bind_file(stage,path,{k:row[k] for k in ("bytes","sha256")},chain,installed)
        seen.add(str(path))
    actual=set()
    def onerror(exc):
        raise exc
    for directory,dirs,names in os.walk(STDLIB,followlinks=False,onerror=onerror):
        for name in dirs:
            need(not (Path(directory)/name).is_symlink(),"no_implicit_stdlib_directory_link")
        for name in names:
            path=Path(directory)/name
            if path.suffix in (".py",".so"):
                actual.add(str(path))
    rng={str(mapped(name)) for name in old["files"] if Path(name).is_relative_to(OLD_SITE)}
    need(len(rng)==11 and actual|rng==seen,"complete_same_stdlib_and_eleven_rng_set")
    return dict(schema="hepta.e96.relocated-runtime-extra.v1",files=expected,
                startup_sys_path=list(old["startup_sys_path"]),original_members=703,
                scope="All original stdlib .py/.so plus eleven RNG files under explicit new SITE mapping.")


def critical(stage,old,installed):
    need(sys.version==old["python_version"] and sys.executable==str(VENV/"bin/python")
         and sys.prefix==sys.exec_prefix==str(VENV),"new_interpreter_with_original_python_bytes")
    rows=[dict(path=str(VENV/"bin/python"),links=[],**{k:old["python_binary"][k] for k in ("bytes","sha256")}),
          dict(path=str(VENV/"pyvenv.cfg"),links=[],**installed["pyvenv.cfg"]),
          old["libpython"]]
    for package in old["packages"].values():
        for row in package["files"]:
            need(not row["links"],"original_package_entry_no_links")
            rows.append(dict(path=str(mapped(row["path"])),links=[],
                             **{k:row[k] for k in ("bytes","sha256")}))
    need(len(rows)==14,"fourteen_explicit_runtime_files")
    files={}
    for row in rows:
        files[row["path"]]=bind_file(stage,Path(row["path"]),
            {k:row[k] for k in ("bytes","sha256")},row["links"],installed)
    return dict(schema="hepta.e96.new-physical-runtime-epoch.v1",executable=sys.executable,
                python_version=sys.version,files=files,package_versions={"numpy":"2.3.5","torch":"2.14.0+cpu"},
                original_hardlink_topology_recreated=False,old_restoration_receipt_inherited=False)


def loaded(stage,installed,extra,source_paths):
    allowed={str(VENV/name) for name in installed}
    allowed.update(row["resolved"] for row in extra["files"].values())
    allowed.update(source_paths)
    files={}; virtual={}; no_file=[]
    torch=sys.modules["torch"]
    for name,module in sorted(list(sys.modules.items())):
        value=getattr(module,"__file__",None)
        if name in ("torch.classes","torch.ops"):
            owner_name,class_name,sentinel=("torch._classes","_Classes","_classes.py") if name=="torch.classes" else (
                "torch._ops","_Ops","_ops.py")
            owner=sys.modules[owner_name]
            kind=getattr(owner,class_name)
            need(type(module) is kind and kind.__module__==owner_name and kind.__name__==class_name
                 and module.__name__==name and value==sentinel
                 and getattr(torch,name.split(".")[1]) is module
                 and getattr(owner,name.split(".")[1]) is module,"exact_fixed_torch_virtual_alias")
            virtual[name]=dict(type_module=owner_name,type_name=class_name,sentinel=sentinel)
        elif value is None:
            no_file.append(name)
        else:
            path=Path(value)
            need(path.is_absolute(),"ordinary_module_has_absolute_file:"+name)
            resolved=str(path.resolve(strict=True))
            need(resolved in allowed,"loaded_file_in_complete_installed_or_fixed_stdlib_set:"+name)
            files[name]=resolved
        stage.check()
    return dict(files=files,virtual=virtual,no_file=no_file,
                scope="File-backed modules and two exact Torch aliases; no-file names are listed, not assigned a fabricated file.")


def finite_cases(stage,extra):
    need("numpy" not in sys.modules and "torch" not in sys.modules,"fresh_numeric_import")
    before_path=list(sys.path)
    need(before_path==extra["startup_sys_path"] and "sitecustomize" not in sys.modules
         and "usercustomize" not in sys.modules,"isolated_original_startup_path")
    sys.path.append(str(SITE))
    import numpy as np
    import torch
    need(Path(np.__file__).resolve()==SITE/"numpy/__init__.py"
         and Path(torch.__file__).resolve()==SITE/"torch/__init__.py"
         and np.__version__=="2.3.5" and torch.__version__=="2.14.0+cpu","fixed_new_package_entries")
    for value,name in ((np.random.PCG64,"numpy.random._pcg64"),(np.random.SeedSequence,"numpy.random.bit_generator")):
        need(value.__module__==name and str(Path(sys.modules[name].__file__).resolve()) in extra["files"],
             "fixed_rng_implementation")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    library=ctypes.CDLL(None)
    library.fegetround.argtypes=[]; library.fegetround.restype=ctypes.c_int
    def environment():
        need(library.fegetround()==0 and torch.get_num_threads()==torch.get_num_interop_threads()==1
             and torch.is_grad_enabled() and not torch.is_inference_mode_enabled(),"fixed_numerical_mode")
        need(sys.path==before_path+[str(SITE)] and "sitecustomize" not in sys.modules
             and "usercustomize" not in sys.modules,"unchanged_explicit_import_path")
    environment()
    cases=[]
    stage.result["finite_cases"]=cases
    stage.result["finite_observed"]=dict(operations={},research_model_calls=0,AD=0)
    obs=stage.result["finite_observed"]["operations"]
    def call(name,action):
        stage.check()
        row=obs.setdefault(name,dict(attempted=0,returned=0))
        row["attempted"]+=1
        result=action()
        row["returned"]+=1
        stage.check()
        return result
    for word in BITS:
        stage.check()
        raw=bytes.fromhex(word)[::-1]
        a=call("numpy.frombuffer",lambda:np.frombuffer(raw,dtype="<f8"))
        a=call("ndarray.copy",a.copy)
        t=call("torch.from_numpy",lambda:torch.from_numpy(a))
        t=call("tensor.clone",t.clone)
        observed_array=call("tensor.numpy",t.numpy)
        observed=call("ndarray.tobytes",observed_array.tobytes)
        cases.append(dict(kind="binary64_copy_roundtrip",input_word=word,output_bytes=observed.hex(),passed=observed==raw))
        need(observed==raw,"exact_binary64_copy_roundtrip")
    stage.check()
    with torch.no_grad():
        x=call("torch.tensor",lambda:torch.tensor([[1.0,2.0],[3.0,4.0]],dtype=torch.float64,device="cpu"))
        weight=call("torch.tensor",lambda:torch.tensor([[0.5,1.0]],dtype=torch.float64,device="cpu"))
        bias=call("torch.tensor",lambda:torch.tensor([0.25],dtype=torch.float64,device="cpu"))
        result=call("functional.linear",lambda:torch.nn.functional.linear(x,weight,bias))
        observed_array=call("tensor.numpy",result.numpy)
        actual=call("ndarray.tobytes",observed_array.tobytes)
    expected=struct.pack("<dd",2.75,5.75)
    cases.append(dict(kind="one_synthetic_F64_linear",shape=list(result.shape),
                      output_bytes=actual.hex(),expected_bytes=expected.hex(),passed=actual==expected and list(result.shape)==[2,1]))
    need(cases[-1]["passed"] and len(cases)==9 and result.dtype==torch.float64 and result.device.type=="cpu",
         "fixed_finite_cases_complete")
    expected={"numpy.frombuffer":8,"ndarray.copy":8,"torch.from_numpy":8,"tensor.clone":8,
              "tensor.numpy":9,"ndarray.tobytes":9,"torch.tensor":3,"functional.linear":1}
    need(set(obs)==set(expected) and all(obs[k]==dict(attempted=v,returned=v) for k,v in expected.items()),
         "complete_54_finite_API_calls")
    environment()
    stage.check()
    return dict(numpy=np.__version__,torch=torch.__version__,threads=[1,1],rounding="FE_TONEAREST",
                grad_enabled=True,inference_mode=False,cases=9,synthetic_forward_API_calls=1,
                synthetic_linear_MAC=4,research_model_calls=0,reverse_API_calls=0)


def unchanged_mapping(profile):
    for row in profile["files"].values():
        target=links(Path(row["path"]),row["links"])
        need(str(target)==row["resolved"] and metadata(target)==row["natural"],
             "final_explicit_runtime_mapping_unchanged")
