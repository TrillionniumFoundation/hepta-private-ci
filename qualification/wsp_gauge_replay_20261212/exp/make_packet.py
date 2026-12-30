import gzip,io,base64,numpy as np,json,pathlib
root=pathlib.Path(__file__).resolve().parent
d=np.load(root.parent/'evidence/sample.npz')
b=io.BytesIO();np.savez(b,**{k:d[k]for k in ['A_t','A_ix','A_cost','A_z','A_pay','V','M','alpha','beta']})
c=json.load(open(root/'private.json'));c['aux']=base64.b64encode(gzip.compress(b.getvalue(),mtime=0)).decode()
(root/'packet_input.json').write_text(json.dumps(c))
