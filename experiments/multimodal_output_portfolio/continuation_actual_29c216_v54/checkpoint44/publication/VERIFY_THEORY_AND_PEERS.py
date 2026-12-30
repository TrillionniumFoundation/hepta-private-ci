from pathlib import Path
import ast,hashlib,json,zipfile
B=Path(__file__).resolve().parent.parent
O=B/'ndu_root/finite_state_euler_implicit_error_review_v1'
def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,v):
    raw=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if p.exists(): assert p.read_bytes()==raw
    else: p.write_bytes(raw)
    return pin(raw)
def audit(base,mname,zpath,mexpected,zexpected):
    mr=(base/mname).read_bytes(); assert pin(mr)==mexpected
    m=json.loads(mr); rows=m['files']
    files=rows if type(rows)is dict else {r['path']:{k:r[k] for k in ('bytes','sha256')} for r in rows}
    assert len(files)==len(rows)
    zr=zpath.read_bytes();assert pin(zr)==zexpected
    with zipfile.ZipFile(zpath) as z:
        ns=z.namelist();assert len(ns)==len(set(ns)) and set(ns)==set(files)|{mname}
        for n in ns:
            b=z.read(n);assert b==(base/n).read_bytes()
            assert pin(b)==(mexpected if n==mname else files[n])
            if n.endswith('.py'): ast.parse(b,filename=n)
    return {'manifest':mexpected,'whole_zip':zexpected,'members':len(files)+1,'full_member_bytes_SHA_CRC_EOF_checked':True}
T=B/'ndu_theory/finite_state_euler_implicit_error_v1'
t=audit(T,'SOURCE_MANIFEST.json',T.parent/'finite_state_euler_implicit_error_v1_delivery/SOURCE_ORIGINALS.zip',
 {'bytes':5886,'sha256':'5bb608d6b42ae9dad3c7ceb07167bf8ebc21a8386f85903a205a5bd3130afeec'},
 {'bytes':182650,'sha256':'394a72a432e2fb301930ea6874faf488e49a7157f1978d7ccbf4a16dacec58e1'})
raw=(T/'THEORY_ZH.md').read_bytes()
old=b'\\end{aligned}\n'
needle=old+'第二步是'.encode()
assert raw.count(needle)==1
fixed=raw.replace(needle,old+b'\\]\n\n'+'第二步是'.encode())
target=O/'THEORY_REVIEWED_ZH.md'
if target.exists():assert target.read_bytes()==fixed
else:target.write_bytes(fixed)
t.update({'passed':True,'root_math_review_complete':True,'new_active_comparison_module_fully_read':True,
 'full_protocol_read':True,'original_theory':pin(raw),'rendering_only_corrected_copy':pin(fixed),
 'proof_scope':'fixed two-state control examples only','new_project_calls':0,'new_actual_comparison':None,
 'original_HOLD_or_negative_controls_changed':False})
save(O/'ROOT_SOURCE_AND_MATH_ADMISSION.json',t)
P=B/'repo_audit/dynamic_share_outer_peer_v1'
d=audit(P,'REVIEW_MANIFEST.json',P/'_delivery/COMPLETE_REVIEW.zip',
 {'bytes':25518,'sha256':'e13ff8c289bc67e43d2a6d08cb2b1217a38fb5c2a94f0dd41d3355197f04ed4c'},
 {'bytes':3045843,'sha256':'a34469d11c51d71ac23135b48901fbeebaef5b35a7cfce68652bbc1c5501543d'})
d.update({'complete_report_read':True,'old_19_outer_snapshot_only':True,'final_DS_saved_reader_or_revised_installer_admitted':False,'DS_actual':None})
C=B/'repo_audit/implicit_colab_original_request_reconciliation_v1'
c=audit(C,'REVIEW_MANIFEST.json',C/'_delivery/COMPLETE_REVIEW.zip',
 {'bytes':17362,'sha256':'43f8520ec9cbbf2784e2ea00ba186cdb45c034ddf8da2862e3634327b3080a43'},
 {'bytes':252415,'sha256':'e7c92f837e52806586ae496fd42882c04f1579a9ac22674e2bec056cb304fb21'})
c.update({'complete_report_read':True,'original_allocation_outcome':'UNKNOWN','original_science_actual':None,'root_cause':None,'original_replayed':False})
result={'schema':'ndu.cp44.root-paper-and-peer-admissions.v1','theory':t,'dynamic_outer_peer':d,'colab_reconciliation_peer':c,'project_calls':0}
print(json.dumps({'root_admissions':save(B/'root_publication_v54_checkpoint44/ROOT_THEORY_AND_PEER_ADMISSIONS.json',result)},sort_keys=True))

