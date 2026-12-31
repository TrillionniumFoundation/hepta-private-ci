"""Restore the 1B acoustic prototypes and media weights from one pinned image."""
from hashlib import sha256
from pathlib import Path
import json,shutil,sys
import numpy as np

HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path[:0]=[str(E/'joint_consumers'),str(E)]
from archive import Archive,logical,SHAPE
from confluence_budget.budget import Budget
from confluence_sense.decode import words


def restore(image):
    if not __debug__:
        raise RuntimeError('consumer requires assertions')
    data=Path(image).read_bytes()
    archive=Archive(data)
    flat=logical(np.frombuffer(data,'u1').reshape(SHAPE))
    n=24*1024*28
    b=Budget(flat[:n].reshape(24,1024,28))
    center,radius,labels=b.keys[2]
    start=n+sum(len(c) for c,r,y in b.keys[:2])*384*15
    raw=words(flat[start:start+16*center.size].reshape(-1,16)).reshape(center.shape)
    residual=np.where(raw>=32768,raw-65536,raw)
    assert np.all(abs(residual)<=radius)
    weights=(center+residual).astype('<i4')
    ref=json.loads((E/'joint_scale/RESTORED.json').read_bytes())
    assert sha256(weights.tobytes()).hexdigest()==ref['agreement']['fields']['voice']['parameters']
    assert np.array_equal(labels,np.arange(40)%10)
    return archive,weights,labels


def stage(archive,folder):
    entries={'voice_output':['synthesis.py'],'modal_voice':['source.py'],
             'modal_spelling':['alphabet.py','receiver.py'],'modal_words':['tract.py']}
    if any(name in sys.modules for name in entries):
        raise RuntimeError('use a fresh interpreter for isolated media imports')
    for name,files in entries.items():
        root=folder/name
        root.mkdir()
        for script in ['__init__.py',*files]:
            shutil.copyfile(E/name/script,root/script)
        filename='WEIGHTS.json' if name=='voice_output' else 'HEAD.json'
        (root/filename).write_bytes(archive.parts[name+'/'+filename])
    for name in ('modal_voice','modal_words','modal_spelling','voice_output'):
        sys.path.insert(0,str(folder))
        pkg=__import__(name)
        assert Path(pkg.__file__).parent==folder/name
    from modal_spelling import Organ
    from modal_words import Speaker
    from voice_output import synthesize
    return Organ(),Speaker(),synthesize
