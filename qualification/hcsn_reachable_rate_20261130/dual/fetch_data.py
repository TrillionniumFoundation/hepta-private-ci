"""Prepare immutable UCI archives in a local data directory."""
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen


def main():
    data=Path(__file__).resolve().parent/'data'
    data.mkdir(exist_ok=True)
    sources={
       'optdigits.zip':('80/optical+recognition+of+handwritten+digits.zip','0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0'),
       'spoken_arabic_digit.zip':('195/spoken+arabic+digit.zip','3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d')}
    for filename,(suffix,expected) in sources.items():
        path=data/filename
        if path.exists():
            assert hashlib.sha256(path.read_bytes()).hexdigest()==expected
            continue
        url='https://archive.ics.uci.edu/static/public/'+suffix.replace('+','%2B')
        with urlopen(url,timeout=120) as stream:raw=stream.read(40000001)
        if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError(filename+' archive digest mismatch')
        with NamedTemporaryFile(dir=data,delete=False) as dst:dst.write(raw)
        os.replace(dst.name,path)


if __name__=='__main__':main()
