"""Single local copy of the five already adopted files. Never creates or rewrites authorization."""
from pathlib import Path
import json, os, stat, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checks import (CODE,FILES,INBOX,sha,enc,require,direct,read,st,environment,
                    storage_observation,safe_failure,source_pins,base_observation)

def main():
    os.umask(0o077)
    environment()
    require(not INBOX.exists() and not INBOX.is_symlink(),"fresh_inbox")
    source_pins()
    rebuilt=base_observation()
    original=CODE/"results_0p1b_v2"/"adopt"/"race_1"
    direct(original)
    require(INBOX!=original and sum(FILES.values())==239985,"fixed_delivery")
    sig={name:st(original/name) for name in FILES}
    INBOX.mkdir(mode=0o700,exist_ok=False)
    copy_digests={}
    for name,n in FILES.items():
        raw=read(original/name,exact=n)
        target=INBOX/name
        fd=os.open(target,os.O_NOFOLLOW|os.O_WRONLY|os.O_EXCL|os.O_CREAT,0o400)
        with os.fdopen(fd,"wb") as stream:
            require(stream.write(raw)==n,"write_size")
            stream.flush()
            os.fsync(stream.fileno())
        require(read(target,exact=n)==raw and not os.path.samefile(target,original/name),"independent_copy")
        copy_digests[name]=sha(raw)
    for folder in (INBOX,INBOX.parent):
        fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    require(sig=={name:st(original/name) for name in FILES},"original_signatures")
    require(rebuilt==base_observation(),"base_signatures")
    require(storage_observation()==sha(enc(copy_digests)),"packet_bytes")
    return {"status":"copied","same_device_experiment":True,"packet_sha256":sha(enc(copy_digests)),
            "file_sizes":FILES,"bytes":sum(FILES.values()),"files":len(FILES),"separate_inodes":True,
            "original_unchanged":True,"caller_report_in_packet":False,"output_reference_in_packet":False,
            "permission_created":False,"ran_model":False,"base_observation_sha256":rebuilt}

if __name__=="__main__":
    try:
        print(enc(main()).decode(),flush=True)
    except Exception as e:
        safe_failure(e,"five_file_delivery")
        raise SystemExit(1)
