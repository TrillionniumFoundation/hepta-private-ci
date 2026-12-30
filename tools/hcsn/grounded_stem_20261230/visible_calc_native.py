"""Minimal isolated LibreOfficeKit 2c87e51e Calc loader. Exports a new ODS or PDF in a private test folder."""
import ctypes as c
import os
from pathlib import Path
import resource
import sys


def need(ok,message):
    if not ok:
        raise ValueError(message)


def main(src,dst):
    root=Path.cwd()
    need(root.name.startswith('kit-') and root.parent.name.startswith('visible-calc-') and root.parent.stat().st_mode&0o777==0o700,'private profile')
    base=Path(os.environ['LD_LIBRARY_PATH'])
    need('buildid=2c87e51eeaa2b413ff4ae097b2705eea1995d8e5' in (base/'versionrc').read_text(),'version')
    for path in (src,dst):
        need(path.is_absolute() and path==path.resolve() and path.is_relative_to(root.parent),'path')
    need((src.name,dst.name) in (('new.fods','drafts.ods'),('drafts.ods','drafts.pdf')) and src.is_file()
         and not dst.exists(),'controlled input')
    cap=1536*1024*1024
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
    lib=c.CDLL(str(base/'libsofficeapp.so'))
    ptr=c.c_void_p
    string=c.c_char_p
    destroy=c.CFUNCTYPE(None,ptr)
    class Office(c.Structure):
        _fields_=[('size',c.c_size_t),('destroy',destroy),
                  ('load',c.CFUNCTYPE(ptr,ptr,string)),('error',c.CFUNCTYPE(string,ptr))]
    class Doc(c.Structure):
        _fields_=[('size',c.c_size_t),('destroy',destroy),
                  ('save',c.CFUNCTYPE(c.c_int,ptr,string,string,string)),('kind',c.CFUNCTYPE(c.c_int,ptr))]
    def table(obj,layout):
        need(obj,'load')
        cls=c.cast(obj,c.POINTER(c.POINTER(layout))).contents.contents
        need(cls.size>=c.sizeof(layout),'Kit ABI')
        return cls
    lib.libreofficekit_hook_2.argtypes=[string,string]
    lib.libreofficekit_hook_2.restype=ptr
    office=lib.libreofficekit_hook_2(os.fsencode(base),root.as_uri().encode())
    o=table(office,Office)
    try:
        doc=o.load(office,src.as_uri().encode())
        obj=table(doc,Doc)
        try:
            need(obj.kind(doc)==1,'not a spreadsheet')
            need(obj.save(doc,dst.as_uri().encode(),dst.suffix[1:].encode(),None)==1 and dst.is_file(),'Calc export')
        finally:
            obj.destroy(doc)
    finally:
        o.destroy(office)
    print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)


if __name__=='__main__':
    here=Path(__file__).resolve().parent
    sys.path.insert(0,str(here if (here/'booking_desk_office.py').exists() else here.parent/'booking_desk_lab'))
    from booking_desk_office import offline
    offline()
    main(Path(sys.argv[1]),Path(sys.argv[2]))
