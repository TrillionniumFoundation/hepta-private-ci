"""Cold-start a private synthetic test in an isolated process or use answer() directly."""
from contextlib import contextmanager
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from acoustic import Hearing
from image import restore,stage
from reply import Reply

PIN='10a9d445f71286ed9d31fa0190ae9bd6ca3a6443b68e6e571bc0b1de152430da'


@contextmanager
def open_hearing(image):
    """One session per fresh interpreter. Callable consumes 8 kHz mono int16 arrays."""
    archive,old,labels=restore(image)
    hearing=Hearing.load(old,labels,(HERE/'ENROLLED.json').read_bytes(),PIN)
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        reply=Reply(*stage(archive,Path(folder)),old,labels)
        yield lambda pcm:reply.answer(hearing,pcm)


if __name__=='__main__':
    from source import synth
    with open_hearing(sys.argv[1]) as answer:
        for phrase in ('six nine','cedar nine','please help'):
            result=answer(synth('kal16',phrase))
            pcm=result.pop('pcm8k')
            tracks=result.pop('tracks')
            print(json.dumps(dict(result,prompt=phrase,samples=len(pcm),channels=list(tracks))))
