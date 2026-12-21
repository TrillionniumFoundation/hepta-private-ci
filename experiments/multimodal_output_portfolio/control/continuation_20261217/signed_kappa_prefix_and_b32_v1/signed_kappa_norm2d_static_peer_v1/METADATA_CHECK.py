import pathlib,hashlib,difflib,json
new=pathlib.Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_signed_kappa_norm2d_design_v1/signed_kappa_restoration_2d_candidate.py").read_bytes()
old=pathlib.Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_signed_kappa_receiver_core_peer_v1/context/signed_kappa_restoration.original.py').read_bytes()
patch=pathlib.Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_signed_kappa_norm2d_design_v1/SOURCE_DELTA.patch").read_bytes()
assert hashlib.sha256(old).hexdigest()=='bc65c67f68368a440798675d5e8281269acdb09bf27e6e71429379d497960a03'
assert hashlib.sha256(new).hexdigest()=='ec984b6cfe797d5f186171d297df79bdd628b38763eca3a56a4cc7af0534799f'
expected=''.join(difflib.unified_diff(old.decode().splitlines(keepends=True),new.decode().splitlines(keepends=True),fromfile='frozen-v1/signed_kappa_restoration.py',tofile='static-candidate/signed_kappa_restoration_2d_candidate.py')).encode()
assert expected==patch
hunks=[x for x in patch.decode().splitlines() if x.startswith('@@')]
assert len(hunks)==2
out={}
for name,b in [('old',old),('new',new),('patch',patch)]:
 out[name]={'bytes':len(b),'lines':len(b.splitlines()),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest()}
out.update(normal=True,checks=4,hunks=hunks,added_lines=sum(x.startswith('+') and not x.startswith('+++') for x in patch.decode().splitlines()),deleted_lines=sum(x.startswith('-') and not x.startswith('---') for x in patch.decode().splitlines()),execution='metadata byte identity and text difference only; no source import/AST/model/solver')
print(json.dumps(out))
