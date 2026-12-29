"""Prepare private support packets. No label manifest, transcript, prediction or audio access."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import tempfile
import numpy as np
from tools.hcsn.spoken_digits_20261229 import front
from tools.hcsn.spoken_digits_20261229 import native

PINS = {
    "0.1B": {
        "base": "d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66",
        "stream": "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
        "out": "8c59c736690e826442eddc3434be14344e1d60f0d2213da715db2d252e253694",
        "head": "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635",
        "last": "678046774f6418e9dcb043c496c90bcd9b719a8f82e293a5b0c9a281afd74f91",
        "inputs": "1c22b68fafb54c73b3cc0fdf601a87c3edacaab01f77558695f1429880d0827a",
        "streamfile": "b0ccb691d6d30463459a52fcbbf9212bb0c00d8d5fdac52248207a1a89966fc3"
    },
    "0.5B": {
        "base": "926795d0a9d531885b2dcce9ab1598a4a5b6fe4155bc153e0a9edc6e9aee2be6",
        "stream": "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
        "out": "1b10b9188ec2ec31a988c48d1290c573b28f37485b0607ef6de5ffc361397232",
        "head": "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612",
        "last": "a94b2bfd52907546acdfb5364b01c3ee97173b4522518f7a2a44c30972075cc4",
        "inputs": "85ecd856381a4bb399895ecc098e7938f070325c49a1616c04ad0708535923c8",
        "streamfile": "77eacff1fa3fccb6b5ca709b9dbe9a6337b654fb9c3160cb47eb2029f516a7a5"
    },
    "1B": {
        "base": "63d28cdb5316bd98f942b9cd0a9619130d3e473733ea17a0f5805d1dc8364700",
        "stream": "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
        "out": "748450f16dd2df0315bc63fa71a05bd8179d7cc813f0ef92e8b56e881d393549",
        "head": "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23",
        "last": "183725a223326c350e54ee445f96e0f318a2325fe3b66b6d8957827217a7bd26",
        "inputs": "0d3cad835fac4f2bc777fd1c4e71fa9f03dadb36fdb1d14e65f0cf95de244bd2",
        "streamfile": "eeb2db8b806ae3a79c3ca0924b6a36fbb02dea530a75280417a77a20584a7278"
    }
}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def put(dest, data):
    with dest.open('xb') as f:
        f.write(data)


def read(src):
    need(src.resolve() == src and src.is_file(), 'immutable source')
    return src.read_bytes()


def prepare(hidden, projected, out):
    need(digest(read(Path(front.__file__))) == 'f748d2a8d105838552139e439b3924e48d26b35bdf1d304fe8ce3a689221180f','projector')
    need(digest(read(Path(native.__file__))) == 'e1c57f9c7c987837281f4f493ee467fab2e68ffb61c00ab3bcf1493905d3275d','distance source')
    os.umask(0o077)
    out.mkdir(mode=0o700)
    # Frozen front.index/slots schedule without opening any labeled index.
    # Rows ordered by prototype, each with the six support slots in record order.
    support = np.array([120 * (r % 4) + 12 * (r // 4) + k
                        for r in range(40) for k in range(6)],dtype=np.int64)
    need(len(set(support)) == 240 and all(i % 12 < 6 and i < 480 for i in support),'support only')
    report = {}
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        reader = native.Reader(Path(tmp))
        need(reader.info['implementation_sha256'] == 'd9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437','HIA implementation')
        for tag, lock in PINS.items():
            here = out/tag
            here.mkdir(mode=0o700)
            codes = np.load(hidden/tag/'codes.npy', allow_pickle=False)
            need(codes.shape == (600,32,32) and digest(codes.data)==lock['out'],'physical hidden stream')
            # The legacy projector's batch size is 600. Pad exclusively by repeating support slots.
            subset = np.ascontiguousarray(codes[support])
            encoded = front.project(np.tile(subset,(3,1,1))[:600])[:240].reshape(40,6,256)
            table = np.frombuffer(read(projected/tag/'head.bin'),'<i8').reshape(40,256)
            need(digest(table.data)==lock['head'] and np.array_equal(encoded.sum(axis=1),table),'support sums')
            source = read(projected/tag/'stream.bin')
            need(source.hex()==lock['stream'] and digest(source)==lock['streamfile'],'model stream')
            packet = encoded[0].tobytes()
            put(here/'support.bin',packet)
            put(here/'packet.digest',sha256(packet).digest())
            put(here/'head.bin',table.tobytes())
            put(here/'stream.bin',source)
            # Fix the edit before loading any unlabeled evaluation observations.
            child=table.copy()
            child[0]=((child[0]-encoded[0,0])*6+2)//5
            need(np.array_equal(child[1:],table[1:]) and np.any(child[0]!=table[0]),'one edited row')
            backup=table[0].tobytes()
            recovered=child.copy()
            recovered[0]=np.frombuffer(backup,'<i8')
            need(recovered.tobytes()==table.tobytes(),'exact recovery')
            observed = read(projected/tag/'inputs.bin')
            need(digest(observed)==lock['inputs'],'unlabeled projections')
            put(here/'inputs.bin',observed)
            queries = np.frombuffer(observed,'<u4').reshape(1440,256).astype('<i8') * 6
            base, edited, restored = [np.stack([reader.distances(q,w) for q in queries])
                                      for w in (table,child,recovered)]
            need(digest(base[3::4].tobytes())==lock['last'],'sealed final distances')
            need(np.array_equal(base[:,1:],edited[:,1:]) and np.array_equal(base,restored),'locality')
            changes=int(np.count_nonzero(base[:,0]!=edited[:,0]))
            need(changes>0,'real effect')
            report[tag] = dict(parent=digest(table.data), child=digest(child.data),
                restored=digest(recovered.data), modified_words=int(np.count_nonzero(child!=table)),
                parent_distances=digest(base.data), child_distances=digest(edited.data),
                restored_distances=digest(restored.data), modified_distances=changes,
                protected_distances=1440*39, changed_nearest=int(np.count_nonzero(base.argmin(1)!=edited.argmin(1))),
                changed_class=int(np.count_nonzero(base.argmin(1)//4!=edited.argmin(1)//4)),
                terminal_class_changes=int(np.count_nonzero(base[3::4].argmin(1)//4!=edited[3::4].argmin(1)//4)))
        need(reader.n==518400,'HIA calls')
        return dict(tables=report,hia=reader.info,hia_calls=reader.n,supports=240,
                    edited_row=0, omitted_slot=0, test_labels_read=False, quality_claim=False)


if __name__=='__main__':
    print(json.dumps(prepare(*[Path(s).resolve() for s in sys.argv[1:]]),sort_keys=True,indent=2))
