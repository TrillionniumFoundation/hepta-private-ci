import numpy as np,json,pathlib,hashlib
root=pathlib.Path(__file__).resolve().parent
ev=root.parent/'evidence'
s=np.load(ev/'score.npz');f=np.load(ev/'family.npz')
ix=f['ix'];assert np.array_equal(s['z'][32:],f['score'][113,177:])
a=np.column_stack((ix,s['y'][ix])).astype('<i8')
c=json.load(open(root/'private.json'));c.update(replay=a.tolist(),replay_sha256=hashlib.sha256(a.tobytes()).hexdigest())
(root/'frontier_input.json').write_text(json.dumps(c))
