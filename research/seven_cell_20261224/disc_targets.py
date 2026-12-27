"""Format handlers kept outside the prelocked feature and fitting logic."""
import subprocess

from disc_data import lines,check


def parse(z,name):
    if name=="wifi":
        return [s.split() for s in lines(z,"wifi_localization.txt")],-1,(2000,7)
    if name=="image":
        result=[]
        for k in ("segmentation.data","segmentation.test"):
            rows=lines(z,k)
            check(len(rows[2].split(","))==19,"attribute header")
            result.extend(s.split(",") for s in rows[3:])
        return result,0,(2310,19)
    if name=="wave":
        plain=subprocess.run(["gzip","-dc"],input=z.read("waveform.data.Z"),capture_output=True,
                             check=True,timeout=15).stdout.decode("ascii")
        return [s.strip().split(",") for s in plain.splitlines() if s.strip()],-1,(5000,21)
    if name=="drive":
        return [s.split() for s in lines(z,"Sensorless_drive_diagnosis.txt")],-1,(58509,48)
    raise ValueError(name)
