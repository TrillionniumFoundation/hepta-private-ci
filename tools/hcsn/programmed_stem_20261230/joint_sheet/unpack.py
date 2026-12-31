"""Materialize the two audited example sheets using only the Python standard library."""
from pathlib import Path
from tempfile import mkdtemp
import base64,hashlib,json,shutil

HERE=Path(__file__).resolve().parent
EXPECTED={
    'indigo.ods':'0318a64dfd351941a50089080c845560727f9866db8bdf8de4f748924ec68ef8',
    'fern.ods':'db07af6b3ef9a2bad7e00709ab1853c149b349bd66813bab794c3aa1c3d5608f',
}


def unpack():
    archive=json.loads((HERE/'BOOKS.json').read_text())
    files={}
    for name,digest in EXPECTED.items():
        data=base64.b64decode(archive[name],validate=True)
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('changed workbook')
        files[name]=data
    scratch=HERE/'.scratch'
    scratch.mkdir(mode=0o700,exist_ok=True)
    out=Path(mkdtemp(dir=scratch,prefix='books-'))
    try:
        for name,raw in files.items():
            with (out/name).open('xb') as f:
                f.write(raw)
    except BaseException:
        shutil.rmtree(out)
        raise
    return out


if __name__=='__main__':
    print(unpack().relative_to(HERE))
