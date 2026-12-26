"""Rerun the published construction from pinned files, verify every delta and count rows."""
import tarfile,contextlib
from common import *
OFF='c11c0c826335042e9c246a26bec8ef373fe93f16eda33ee55a2c14c9c8a38fa8'
SRC='b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320'
def run():
    raw=ROOT/'scanraw/WEIGHTCODE_OFFICIAL_COMPLETE.tar.gz'
    require(digest(raw)==OFF,'official')
    with tarfile.open(raw) as z:
        def get(name,h):
            data=z.extractfile('runs/20261209T104907.371236Z/replay/'+name).read()
            require(sha256(data).hexdigest()==h,name)
            return data
        layout=json.loads(get('student/model_spec.json','56eb5731efa40b492230f8a81c3cbaa6abdb6ce1ac35acb3f32006c5daded4da'))
        expected=npz(io.BytesIO(get('run/out/deltas.npz','8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005')))
    p=I/'downloads/hf/records/sessions/s9be29c2c302e4daa/final/centroid_meanrow_floor.py'
    require(digest(p)==SRC,'edit')
    spec=importlib.util.spec_from_file_location('official_edit',p)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(digest(W/'evidence.npz')=='decf54ed4c76def059ae5c8482383476a34d86937a7e69db1fe74445f305e0eb','experience')
    base,edit=models()
    d=npz(W/'evidence.npz')
    ref=reference()
    a,h=split()
    overlap={k:set() for k in PART}
    pos={v.tobytes():(k,j) for k in PART for j,v in enumerate(a[k]['x'])}
    sizes=[]
    def forward(m,x):
        sizes.append(len(x))
        for row in x:
            key=row.tobytes()
            if key in pos:
                k,j=pos[key]
                overlap[k].add(j)
        return ref.forward(m,x)
    output=io.StringIO()
    start=time.perf_counter()
    cpu=time.process_time()
    with contextlib.redirect_stdout(output):
        result=module.update({'params':base,'layout':layout,'forward':forward},d)
    info={'cpu':time.process_time()-cpu,'elapsed':time.perf_counter()-start,'archive':OFF,'program':SRC,
          'calls':sizes,'rows':sum(sizes),'sealed_inputs_also_queried':{k:len(v) for k,v in overlap.items()},
          'canonical_delta':canonical(result),'canonical_original_delta':canonical(expected),
          'canonical_model':canonical(restore(base,result))}
    require(canonical(result)==canonical(expected) and canonical(restore(base,result))==canonical(edit),'synthesis')
    print(info)
    (DIR/'synthesis.json').write_text(json.dumps(info,indent=1)+'\n')
if __name__=='__main__':run()
