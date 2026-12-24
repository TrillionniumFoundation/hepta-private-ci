"""Explicit 158-file stdlib successor; original venv/NumPy identity is not claimed."""
import importlib.util
import os
from pathlib import Path
import sys
from e96_qual_owner_io import need

STDLIB=Path("/usr/lib/python3.14")
PROFILE=dict(bytes=27507,sha256="990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e")


def failure(error):
    return dict(type=type(error).__name__,message=str(error))


class Runtime:
    def __init__(self,book,source_pins,expected_paths,run):
        need(book.byte_cap==512<<20 and book.call_cap==4000,"original_metadata_caps")
        self.book,self.sources,self.expected_paths=book,source_pins,expected_paths
        self.special=dict(maps_read_attempts=0,maps_read_calls=0,maps_bytes_requested=0,
            maps_bytes_returned=0,maps_reserved_bytes=2*((1<<20)+1),
            maps_events=[],cleanup_failures=[])
        self.snapshots=[]
        book.byte_cap-=self.special["maps_reserved_bytes"]
        book.call_cap-=2
        need(book.bytes<=book.byte_cap and len(book.events)<=book.call_cap,"reserved_runtime_maps_within_original_metadata_caps")
        need(__debug__ and sys.flags.optimize==0 and sys.flags.isolated==sys.flags.no_site==1
             and sys.flags.dont_write_bytecode==1 and sys.byteorder=="little"
             and tuple(sys.version_info[:3])==(3,14,4)
             and sys.executable=="/usr/bin/python3.14"
             and Path(sys.executable).resolve(strict=True)==Path("/usr/bin/python3.14")
             and sys.pycache_prefix==str(run/"pycache")
             and not (run/"pycache").exists() and not (run/"pycache").is_symlink(),
             "explicit_new_stdlib_interpreter_not_original_venv")

    def modules(self,runtime):
        need(sys.path==self.expected_paths and "sitecustomize" not in sys.modules
             and "usercustomize" not in sys.modules,"only_explicit_stdlib_import_paths")
        allowed=set(runtime["files"])|{name for name in self.sources if name.endswith(".py")}
        modules={}
        for name,module in tuple(sys.modules.items()):
            need(not (name in ("numpy","torch","model","reference_graph","numeric_vertex_proposal",
                               "numeric_vertex_work") or name.startswith(("numpy.","torch."))),
                 "no_numpy_Torch_model_or_numeric_proposal_import")
            origin=getattr(module,"__file__",None)
            if origin is None:continue
            path=Path(importlib.util.source_from_cache(origin) if origin.endswith(".pyc") else origin).resolve(strict=True)
            need(str(path) in allowed,"new_runtime_module_outside_frozen_closure:"+name)
            modules[name]=str(path)
        return modules

    def snapshot(self,runtime):
        need(runtime["schema"]=="hepta.hard-mac.stdlib-runtime.v1"
             and len(runtime["files"])==158 and runtime["interpreter"]==sys.executable
             and runtime["python_version"]==list(sys.version_info[:3]),
             "exact_grid_qualified_runtime_profile")
        pins={name:self.book.read(Path(name),pin,16<<20) for name,pin in runtime["files"].items()}
        modules=self.modules(runtime)
        special=self.special;special["maps_read_attempts"]+=1
        need(special["maps_read_attempts"]<=2,"two_bounded_runtime_maps_passes")
        event=dict(bytes_requested=0,bytes_returned=0,read_calls=0,eof_checked=False,
                   complete=False,close_attempted=False,close_returned=False,close_failure=None)
        special["maps_events"].append(event)
        stream=primary=None;raw=b""
        try:
            stream=open("/proc/self/maps","rb",buffering=0)
            pieces=[]
            while True:
                self.book.checkpoint()
                request=min(1<<12,(1<<20)+1-event["bytes_requested"])
                need(request>0,"runtime_maps_request_budget_without_EOF")
                event["read_calls"]+=1;special["maps_read_calls"]+=1
                event["bytes_requested"]+=request;special["maps_bytes_requested"]+=request
                block=stream.read(request)
                event["bytes_returned"]+=len(block);special["maps_bytes_returned"]+=len(block)
                need(len(block)<=request and event["bytes_returned"]<=1<<20
                     and self.book.bytes+special["maps_bytes_returned"]<=512<<20,
                     "runtime_maps_actual_returned_extent")
                if not block:
                    event["eof_checked"]=True;break
                pieces.append(block)
            raw=b"".join(pieces)
            need(raw.endswith(b"\n"),"complete_runtime_maps_last_line")
        except BaseException as error:
            primary=error;event["failure"]=failure(error);raise
        finally:
            if stream is not None:
                event["close_attempted"]=True
                try:
                    stream.close();event["close_returned"]=True
                except BaseException as error:
                    row=failure(error);special["cleanup_failures"].append(row);event["close_failure"]=row
                    if primary is not None:primary.add_note(str(row))
                    else:raise
        mapped=set()
        for line in raw.decode("utf-8",errors="strict").splitlines():
            fields=line.split(None,5)
            if len(fields)==6 and fields[5].startswith("/"):
                need(not fields[5].endswith(" (deleted)"),"no_deleted_mapped_runtime")
                name=str(Path(fields[5]).resolve(strict=True))
                need(name in runtime["files"],"mapped_file_in_frozen_stdlib_runtime")
                mapped.add(name)
        event["complete"]=True
        self.snapshots.append(dict(module_files=modules,mapped_files=sorted(mapped)))
        self.book.checkpoint()
        return dict(schema="hepta.e96.pure-interior.stdlib-runtime-files.v1",
            files=pins,profile=PROFILE,python_version=list(sys.version_info[:3]),
            original_venv_or_numpy_identity_claimed=False)

    def report(self):
        return dict(special_IO=self.special,snapshots=self.snapshots,
            regular_metadata_reads=self.book.report(),
            explicit_returned_bytes=self.book.bytes+self.special["maps_bytes_returned"],
            aggregate_original_byte_cap=512<<20,aggregate_original_read_cap=4000,
            scope="The same 158 regular runtime files are checked before/after. Actual module and mapped-file paths are separately contained, not assumed equal.")
