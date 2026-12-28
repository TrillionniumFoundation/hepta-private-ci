"""Fault-inject ordinary owned-shadow errors; no scientific model inputs."""
from pathlib import Path
import errno,hashlib,json,os,struct,sys,tempfile,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from shadow_cycle import cycle,ShadowRecoveryError,digest
def main():
    start=time.monotonic();rows=[]
    base=bytes(range(128));candidate=base[:-8]+bytes(range(1,9))
    names=("normal","after_write","after_fsync","known_partial","unknown_offmask","unknown_size")
    with tempfile.TemporaryDirectory(prefix="wsp-r22-owned-shadow-") as d:
        for name in names:
            path=Path(d)/name
            with path.open("xb") as f:f.write(base)
            fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW)
            expected_unknown=name.startswith("unknown")
            def hook(stage,handle,original,new):
                if name==stage:raise OSError(errno.ENOSPC,"injected ordinary post-write error")
                if stage=="after_write" and name=="known_partial":
                    os.pwrite(handle,original[-5:],len(original)-5)
                    raise OSError(errno.ENOSPC,"injected known prefix image")
                if stage=="after_write" and name=="unknown_offmask":
                    os.pwrite(handle,b"\xff",0)
                    raise OSError(errno.EIO,"injected unrelated off-mask write")
                if stage=="after_write" and name=="unknown_size":
                    os.ftruncate(handle,len(original)+1)
                    raise OSError(errno.EIO,"injected unrelated length change")
            result=None;error=None;recovery=None
            try:
                try:result=cycle(fd,base,candidate,hook)
                except BaseException as exc:
                    error=type(exc).__name__;recovery=getattr(exc,"shadow_recovery",None)
                    if expected_unknown:assert isinstance(exc,ShadowRecoveryError)
                    else:assert name!="normal" and isinstance(exc,OSError)
                final=os.pread(fd,len(base)+2,0)
                if name=="normal":assert result["restored"] and error is None and final==base
                elif expected_unknown:
                    assert error=="ShadowRecoveryError" and final!=base
                    if name=="unknown_offmask":assert len(final)==128 and final[0]==255
                    else:assert len(final)==129
                else:assert final==base and recovery["restored"]
                rows.append({"case":name,"error":error,"recovery":recovery,"result":result,
                    "final_image":digest(final),"exact_base_restored":final==base,
                    "unknown_image_preserved":expected_unknown and final!=base})
            finally:os.close(fd)
    result={"schema":"hepta.wsp.r22.owned-shadow-qualification.v1","status":"PASS",
            "cases":rows,"count":6,"normal_and_ordinary_failure_restore":4,
            "unknown_image_refusals":2,"fault_injection":True,"original_data_reads":0,
            "model_calls":0,"training_steps":0,"seconds":time.monotonic()-start}
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
    out=HERE/"SHADOW_QUALIFICATION.json"
    with out.open("xb") as f:f.write(raw)
    print(json.dumps({"status":"PASS","result":digest(raw),"cases":6}))
if __name__=="__main__":main()
