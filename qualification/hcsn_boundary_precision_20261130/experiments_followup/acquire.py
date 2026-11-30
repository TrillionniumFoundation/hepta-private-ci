"""Fetch or verify the six publicly released PenDigits views and labels."""
import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

PIN="3f59924cbf248a0cfb2ba093da6111e8a62bf46d"
HASHES={
"dyn_train":"b778bdc57a2542c84996c54cf43139c6a652aa97dd1b5015ce89d40caea90a28",
"dyn_test":"5f4e6fed0c6db84ba517afdf1dbef62849c0c8a4e99bfbb5212d3f4f81673730",
"label_train":"6a94a2ab1cb33a0579f689ef27a36a38846bc3fde87df1a23ccb6ffad6414048",
"label_test":"1916b7252565f84c459045397077c3fd492d52e467afc1831f3d01356360b10e",
"sta8_train":"4c4ab2eea74feed5193b904b50a9cc7bcdb7c50eb83985e966dac1bcdb699be2",
"sta8_test":"ef7c782451297521fbfac6aa023f43e509631cf8c692d493033ac05f5b42cef4"}


def obtain(root):
    root.mkdir(parents=True,exist_ok=True)
    for name,target in HASHES.items():
        dest=root/(name+".csv")
        if not dest.exists():
            url=f"https://raw.githubusercontent.com/bschlief/pendigits/{PIN}/pendigits_{name}.csv"
            raw=urlopen(url,timeout=60).read()
            if hashlib.sha256(raw).hexdigest()!=target: raise ValueError(name)
            dest.write_bytes(raw)
        if hashlib.sha256(dest.read_bytes()).hexdigest()!=target: raise ValueError(name)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    obtain(parser.parse_args().directory)
