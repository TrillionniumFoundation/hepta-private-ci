"""Binary stdin/stdout. Each three successive input bytes produce one output byte."""
from pathlib import Path
import sys
import tempfile

from program import compiler,source,exchange


def serve(repo,reader,writer):
    if not __debug__:
        raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        native,_ = compiler(repo,tmp)(tmp/'multiply.so',source(True))
        while frame:=reader.read(3):
            result = exchange(native,frame)
            if writer.write(result)!=1:
                raise OSError('short reply')
            writer.flush()


if __name__=='__main__':
    serve(sys.argv[1],sys.stdin.buffer,sys.stdout.buffer)
