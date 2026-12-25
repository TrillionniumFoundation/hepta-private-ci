"""Installed RECORD checks against fixed wheel RECORDs; no package import."""
import base64
import csv
import email.parser
import io
import os
from pathlib import Path, PurePosixPath
import re
import zipfile
from recovery_install_io import ARCHIVES, SITE, VENV, inventory, need, pin, same_stat


def canonical_name(value):
    return re.sub("[-_.]+","-",value).lower()


def record_rows(raw):
    rows={}
    for row in csv.reader(io.StringIO(raw.decode("utf-8")),strict=True):
        need(len(row)==3 and row[0] not in rows and 0<len(row[0])<=1024,"unique_three_column_RECORD")
        rows[row[0]]=(row[1],row[2])
        need(len(rows)<=32768,"RECORD_row_cap")
    return rows


def matches(value, digest, size):
    need(digest.startswith("sha256=") and len(digest)==50 and size.isdecimal(),"SHA256_RECORD_entry")
    encoded=base64.urlsafe_b64encode(bytes.fromhex(value["sha256"])).decode("ascii").rstrip("=")
    need(digest=="sha256="+encoded and int(size)==value["bytes"],"RECORD_full_file_match")


def target(relative):
    need(type(relative) is str and relative and "\\" not in relative and "\x00" not in relative
         and not PurePosixPath(relative).is_absolute(),"relative_RECORD_target")
    path=(SITE/relative).resolve(strict=True)
    need(path.is_relative_to(VENV) and not path.is_symlink(),"RECORD_inside_new_venv")
    return path.relative_to(VENV).as_posix()


def installed_files(stage):
    initial=inventory(VENV,stage.check)
    result={}
    for relative in sorted(initial["files"]):
        need(not any(p.startswith(".hepta") for p in Path(relative).parts),"no_tool_control_payload_in_venv")
        result[relative]=stage.files.hashed(VENV/relative)
    final=inventory(VENV,stage.check)
    need(initial==final,"stable_complete_venv_inventory")
    need(final["bytes"]<=(2<<30)+(128<<20),"installed_expansion_headroom")
    return result,final


class CountedZIP:
    def __init__(self,stream,files):
        self.stream=stream; self.files=files
    def read(self,n=-1):
        if n==-1:
            n=os.fstat(self.stream.fileno()).st_size-self.stream.tell()
        return self.files.read(self.stream,n)
    def seek(self,offset,whence=0):
        return self.stream.seek(offset,whence)
    def tell(self):
        return self.stream.tell()
    def seekable(self):
        return True


def member(stage,archive,name,cap):
    info=archive.getinfo(name)
    need(0<=info.file_size<=cap,"wheel_metadata_member_cap")
    stream=None; primary=None; raw=b""
    try:
        stream=archive.open(info)
        while True:
            block=stage.files.read(stream,min(1048576,info.file_size-len(raw)+1))
            raw+=block
            need(len(raw)<=info.file_size,"wheel_metadata_return_bound")
            if not block:
                break
        need(len(raw)==info.file_size,"complete_wheel_metadata")
    except BaseException as exc:
        primary=exc
    primary=stage.files.close(stream,primary)
    if primary is not None:
        raise primary
    return raw


def wheel_target(name,dist_info):
    parts=PurePosixPath(name).parts
    need(parts and name==PurePosixPath(name).as_posix() and not name.startswith("/")
         and "\\" not in name and all(p not in (".","..") for p in parts),"canonical_wheel_record_name")
    if parts[0].endswith(".data"):
        need(parts[0]==dist_info[:-10]+".data" and len(parts)>=3,"matching_wheel_data_directory")
        scheme=parts[1]; suffix=Path(*parts[2:])
        if scheme in ("purelib","platlib"):
            return SITE/suffix,False
        if scheme=="scripts":
            return VENV/"bin"/suffix,True
        if scheme=="data":
            return VENV/suffix,False
        raise ValueError("unsupported_fixed_wheel_data_scheme")
    return SITE/name,False

def validate_records(stage,wheels,files,base):
    claimed={}; report=[]
    for wheel in wheels:
        stage.check()
        raw_stream=None; archive=None; primary=None
        try:
            raw_stream,before=stage.files.open(ARCHIVES/wheel["filename"])
            archive=zipfile.ZipFile(CountedZIP(raw_stream,stage.files))
            infos={info.filename:info for info in archive.infolist() if not info.is_dir()}
            need(len(infos)<=32768,"wheel_member_count")
            records=[name for name in infos if len(PurePosixPath(name).parts)==2
                     and PurePosixPath(name).parts[0].endswith(".dist-info") and PurePosixPath(name).parts[1]=="RECORD"]
            need(len(records)==1,"one_wheel_RECORD")
            record_name=records[0]; dist_info=record_name.split("/")[0]
            meta=email.parser.BytesParser().parsebytes(member(stage,archive,dist_info+"/METADATA",1<<20))
            need(canonical_name(meta["Name"])==canonical_name(wheel["name"])
                 and meta["Version"]==wheel["version"],"fixed_wheel_name_version")
            wheel_record=member(stage,archive,record_name,8<<20)
            rows=record_rows(wheel_record)
            need(set(rows)==set(infos),"complete_original_wheel_RECORD_set")
            installed_record=SITE/record_name
            installed_raw=stage.files.content(installed_record,files[installed_record.relative_to(VENV).as_posix()])
            installed=record_rows(installed_raw)
            for name,(digest,size) in installed.items():
                key=target(name)
                need(key in files and key not in claimed,"installed_RECORD_no_duplicate_owner")
                claimed[key]=wheel["name"]
                if name==record_name:
                    need(digest==size=="","installed_RECORD_self_entry")
                else:
                    matches(files[key],digest,size)
            for name,(digest,size) in rows.items():
                path,script=wheel_target(name,dist_info)
                need(path.is_relative_to(VENV),"mapped_wheel_inside_venv")
                key=path.relative_to(VENV).as_posix()
                need(key in files and claimed.get(key)==wheel["name"],"all_original_wheel_payload_installed")
                if name==record_name:
                    need(digest==size=="","wheel_RECORD_self_entry")
                elif script:
                    original=member(stage,archive,name,1<<20)
                    matches(pin(original),digest,size)
                    first,separator,rest=original.partition(b"\n")
                    expected=original
                    if first in (b"#!python",b"#!pythonw"):
                        expected=("#!"+str(VENV/"bin/python")+"\n").encode()+rest
                    need(files[key]==pin(expected),"only_fixed_script_shebang_rewrite")
                else:
                    matches(files[key],digest,size)
            need(same_stat(before)==same_stat(os.fstat(raw_stream.fileno())),"stable_archive_during_RECORD")
            report.append(dict(name=wheel["name"],version=wheel["version"],
                 source_RECORD=pin(wheel_record),installed_RECORD=pin(installed_raw),
                 original_entries=len(rows),installed_entries=len(installed)))
        except BaseException as exc:
            primary=exc
        primary=stage.files.close(archive,primary)
        primary=stage.files.close(raw_stream,primary)
        if primary is not None:
            raise primary
    need(set(base).isdisjoint(claimed) and set(files)==set(base)|set(claimed),"complete_venv_base_plus_RECORD_coverage")
    need(all(files[key]==value for key,value in base.items()),"unchanged_created_venv_base")
    dists={p.split("/")[3] for p in files if p.startswith("lib/python3.14/site-packages/")
           and len(p.split("/"))>4 and p.split("/")[3].endswith(".dist-info")}
    need(len(dists)==len(wheels)==11,"exact_eleven_installed_distributions_no_pip")
    return dict(passed=True,distributions=report,claimed_payload_files=len(claimed),
                venv_base_files=len(base),all_files=len(files),package_imports=0)
