"""Exercise fixed-hour assignments on synthetic data only."""
from tempfile import TemporaryDirectory
from sample_calendar import META,SITES,Path,prepare,slots,visible,wire
import sys


def run():
    with TemporaryDirectory() as temp:
        d=Path(temp)
        for site in SITES:
            text=["date,"+META[site]["column"]]
            for i in range(3):
                for key,s,ts in slots(i):
                    if s!=site:
                        continue
                    text.extend(t+","+str(y) for t,y in zip(ts,[0,20,41,21]))
                    if i==0 and ts[0].endswith("07:00:00"):
                        text.append(ts[3]+",21")
                    if i==2 and ts[0].endswith("10:00:00"):
                        text.append(ts[0].replace(":00:00",":02:00")+",21")
            (d/(site+".csv")).write_text("\n".join(text)+"\n")
        data=prepare(d)
        panels=visible(data)
        assert all(len(r)==16 for r in panels)
        assert [sum(a is None for _,a in r) for r in panels]==[4,0,4]
        for group in panels:
            for key,a in group:
                if a is not None:
                    assert a==0 and data["rows"][key]["y"]==[0,1,0]
        return [key for r in panels for key,_ in r]


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
