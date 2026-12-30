import base64, hashlib, json, lzma, subprocess, sys
from pathlib import Path
DATA=__DATA__
RAW_SHA="__RAW_SHA__"
PACKET_SHA="__PACKET_SHA__"

def main():
    decoder=lzma.LZMADecompressor(memlimit=67108864)
    raw=decoder.decompress(base64.b85decode(DATA),max_length=2097152)
    if not decoder.eof or decoder.unused_data or hashlib.sha256(raw).hexdigest()!=RAW_SHA:
        raise ValueError("pool identity")
    size=int.from_bytes(raw[:4],"big")
    if size>16384:
        raise ValueError("pool index")
    index=json.loads(raw[4:4+size])
    pos=4+size
    pool=[]
    for size in index["lengths"]:
        pool.append(raw[pos:pos+size])
        pos+=size
    if pos!=len(raw):
        raise ValueError("pool length")
    run_raw=pool[index["run"]]
    run=json.loads(run_raw)
    packet={"schema":"hepta.compute-prefix-public-packet.v1",
        "run_b64":base64.b64encode(run_raw).decode(),
        "run_sha256":hashlib.sha256(run_raw).hexdigest(),
        "files":[{"relative_path":row["relative_path"],"data_b64":base64.b64encode(pool[i]).decode()}
                 for row,i in zip(run["packet_files"],index["files"])]}
    packet_raw=(json.dumps(packet,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    if hashlib.sha256(packet_raw).hexdigest()!=PACKET_SHA:
        raise ValueError("packet identity")
    names=["TRANSPORT_DRIVER.py","transport_io.py","SCIENCE_CHILD.py","baseline_setup_supervisor_v1.py"]
    work=Path.cwd()/"compute_choice_prefix_work"
    control=work/"control"
    work.mkdir(mode=0o700)
    control.mkdir(mode=0o700)
    for name,i in zip(names,index["controls"]):
        data=pool[i]
        expected=next(r for r in run["executed_transport_files"] if r["name"]==name)
        if len(data)!=expected["bytes"] or hashlib.sha256(data).hexdigest()!=expected["sha256"]:
            raise ValueError("control identity")
        with (control/name).open("xb") as stream:
            stream.write(data)
    with (control/"PACKET.json").open("xb") as stream:
        stream.write(packet_raw)
    child=subprocess.Popen([sys.executable,"-I","-S","-B",str(control/names[0]),
        "--packet",str(control/"PACKET.json"),"--packet-sha256",PACKET_SHA,"--work",str(work)],
        cwd=work,stdin=subprocess.DEVNULL)
    if child.wait():
        raise RuntimeError("driver failed; originals retained")

if __name__=="__main__":main()
