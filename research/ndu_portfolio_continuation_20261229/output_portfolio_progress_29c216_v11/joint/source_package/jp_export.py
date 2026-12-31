"""Complete stored ZIP of bounded encoded originals; never a third whole archive file."""
import hashlib
import io
import os
from pathlib import Path
import stat
import zipfile
import jp_role_io as I

PART,COUNT=3<<20,24
LIMIT=PART*COUNT


class Split:
    def __init__(self,work):
        self.work=work;self.position=0;self.hasher=hashlib.sha256();self.fds=[]
        self.names=["JOINT.part%02d"%i for i in range(COUNT)]
        for n in self.names:
            self.fds.append(os.open(work/n,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600))
        I.sync(work)
    def tell(self):return self.position
    def seek(self,*_):raise OSError("Append-only whole ZIP")
    def write(self,value):
        raw=bytes(value);I.need(self.position+len(raw)<=LIMIT,"Nonrefundable archive byte cap")
        offset=0
        while offset<len(raw):
            j,local=divmod(self.position,PART);size=min(len(raw)-offset,PART-local)
            block=raw[offset:offset+size];view=memoryview(block)
            while view:
                n=os.write(self.fds[j],view);I.need(n>0,"Full archive write");view=view[n:]
            self.hasher.update(block);self.position+=size;offset+=size
        return len(raw)
    def flush(self):
        for fd in self.fds:os.fsync(fd)
        I.sync(self.work)
    def close(self):
        errors=[]
        for fd in self.fds:
            try:os.fsync(fd)
            except OSError as e:errors.append(str(e))
            try:os.close(fd)
            except OSError as e:errors.append(str(e))
        self.fds=[]
        return errors


def artifact(work,name,value):
    raw=I.encode(value);I.need(len(raw)<=256<<10,"Complete bounded export metadata")
    fd=os.open(work/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);I.need(n>0,"Full export metadata");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    I.sync(work);I.need(I.read(work/name,256<<10)[0]==raw,"Complete metadata readback")
    return I.pin(raw)


def export(work,out,owner_passed,errors,carrier_mf):
    sink=None;complete=False;rows={};manifest=None;archive_errors=[]
    try:
        I.need(out is not None,"Owner output admitted before archive")
        out=I.canonical(out)
        rows=I.inventory(out,PART,66<<20,640)
        I.need(all(len(n.encode())<=256 for n in rows),"Finite ZIP filename overhead")
        sink=Split(work)
        with zipfile.ZipFile(sink,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for name,row in sorted(rows.items()):
                body,t=I.read(out/name,PART)
                I.need(I.same({"pin":I.pin(body),"token":t},row),"Unchanged source of complete archive")
                info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
                info.external_attr=(stat.S_IFREG|0o600)<<16
                z.writestr(info,body)
        sink.flush()
        I.need(I.same(rows,I.inventory(out,PART,66<<20,640)),"Whole archived original tree stable")
        parts=[];body_parts=[]
        for i,name in enumerate(sink.names):
            raw,t=I.read(work/name,PART)
            I.need(len(raw)==min(PART,max(0,sink.position-i*PART)),"Continuous parts including zero tails")
            parts.append({"ordinal":i,"name":name,"offset":i*PART,"pin":I.pin(raw),"token":t})
            body_parts.append(raw)
        whole=b"".join(body_parts)
        I.need(len(whole)==sink.position and I.pin(whole)["sha256"]==sink.hasher.hexdigest(),"Complete ZIP stream identity")
        with zipfile.ZipFile(io.BytesIO(whole)) as z:
            I.need(z.namelist()==sorted(rows) and not z.comment,"Exact full ZIP member set")
            for info in z.infolist():
                I.need(info.compress_type==zipfile.ZIP_STORED and not info.flag_bits&1 and
                       I.same(I.pin(z.read(info)),rows[info.filename]["pin"]),"Full member CRC/SHA/EOF")
        complete=True
        manifest={"schema":"ndu.q4.joint-cloud-parts.v1","complete":True,"logical":I.pin(whole),
            "parts":parts,"members":rows,"raw_total_bytes":sum(v["pin"]["bytes"] for v in rows.values()),
            "split_bytes":PART,"split_count":COUNT,"logical_cap":LIMIT,"zip_codec":"STORED",
            "math_inner_codec":"zlib-level1-per-raw-chunk","uncompressed_math_cap":512<<20,
            "encoded_math_cap":48<<20,"third_full_archive_file_created":False}
    except BaseException as e:
        archive_errors.append({"type":type(e).__name__,"message":str(e)})
    finally:
        if sink is not None:archive_errors.extend({"type":"close","message":x} for x in sink.close())
    if not complete:
        pieces=[]
        for i in range(COUNT):
            path=work/("JOINT.part%02d"%i)
            if not path.exists():
                fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.fsync(fd);os.close(fd)
            raw,t=I.read(path,PART)
            pieces.append({"ordinal":i,"name":path.name,"offset":i*PART,"pin":I.pin(raw),"token":t})
        manifest={"schema":"ndu.q4.joint-cloud-parts.v1","complete":False,"parts":pieces,
                  "logical":None,"errors":archive_errors,"failed_prefix_only":True}
    m_pin=artifact(work,"JOINT.manifest.json",manifest)
    passed=owner_passed is True and complete and not archive_errors and not errors
    state={"schema":"ndu.q4.joint-cloud-state.v1","task":I.TASK,"passed":passed,
        "carrier_manifest_sha256":carrier_mf,"math_manifest_sha256":I.MATH_MF,
        "archive":{"manifest":m_pin,"logical":manifest["logical"]},
        "owner_passed":owner_passed,"errors":errors,"archive_errors":archive_errors,
        "cloud_release_claimed":False,"root_actual_admission":None,
        "all_originals_preserved":complete,"failed_prefix_only":not passed}
    s_pin=artifact(work,"JOINT.STATE.json",state)
    return {"passed":passed,"manifest":m_pin,"state":s_pin,"archive":manifest["logical"]}
