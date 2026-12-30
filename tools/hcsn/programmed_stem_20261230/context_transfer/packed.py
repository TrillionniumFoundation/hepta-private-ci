"""Transport-only retry adapter for short reads. Original checks still verify all blobs."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, build_opener
from http.client import IncompleteRead
from io import BytesIO
import argparse
import gzip
import json
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_transfer import run as R
from context_transfer import source as S

PIN='2317df31f50be562b1db0a3207a043c1d3ee78537253be33079d7a3c68444b3a'
CTRL='e67a372e395453648ff51408764dd9933b8aed7d862488401501a73e0ba4ae8d'
ALLOWED={S.ROOT+p:size for batch in S.manifest().values() for p,size,h in batch}


class Transfer:
    def __init__(self,policy):
        if policy is not S.Static:
            raise ValueError('unexpected policies')

    @contextmanager
    def open(self,url,timeout):
        size=ALLOWED[url]
        headers={'Accept-Encoding':'gzip'}
        try:
            with build_opener(S.Static).open(Request(url,headers=headers),timeout=max(75,timeout)) as resp:
                if resp.status!=200:
                    raise OSError('bad response')
                encoding=resp.headers.get('Content-Encoding','identity')
                if encoding=='gzip':
                    with gzip.GzipFile(fileobj=resp) as stream:
                        data=stream.read(size+1)
                elif encoding=='identity':
                    data=resp.read(size+1)
                else:
                    raise OSError('unrecognized encoding')
                if len(data)!=size:
                    print('incomplete',url.rsplit('/',1)[1],len(data),size,flush=True)
                    raise OSError('incomplete transport')
        except (IncompleteRead,EOFError) as e:
            raise OSError('short transfer') from e
        yield BytesIO(data)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('data',type=Path)
    parser.add_argument('--adapter',required=True)
    parser.add_argument('--collect',action='store_true')
    args=parser.parse_args()
    if sha256(Path(__file__).read_bytes()).hexdigest()!=args.adapter:
        raise ValueError('adapter mismatch')
    # Adapt HTTP framing only. S.load retains its original length and blob checks.
    original,fetch=S.build_opener,S.load
    def progress(item):
        value=fetch(item)
        print('verified',item[0],flush=True)
        return value
    S.build_opener,S.load=Transfer,progress
    try:
        R.run(args.data,PIN,CTRL,'collect' if args.collect else 'verify')
    finally:
        S.build_opener,S.load=original,fetch


if __name__=='__main__':
    main()
