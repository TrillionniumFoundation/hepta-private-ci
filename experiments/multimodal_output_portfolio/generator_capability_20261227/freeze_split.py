"""Create a data-independent draft MNIST-train allocation; no image I/O."""
import hashlib
import json
from pathlib import Path
import numpy as np

def main():
    out = Path(__file__).parent/'split_draft'
    out.mkdir(exist_ok=False)
    rng = np.random.Generator(np.random.PCG64(2026122711))
    order = rng.permutation(60000).astype('<i4')
    assert np.array_equal(np.sort(order),np.arange(60000))
    path = out/'mnist_train_row_order.npy'
    np.save(path,order,allow_pickle=False)
    roles = {'fit':(0,50000),'development':(50000,55000),'sealed':(55000,60000)}
    record = {'schema':'hepta.ndu.data-independent-train-pool-split-draft.v1',
      'dataset':'MNIST official train split, nominal 60000 rows','data_downloaded':False,
      'images_or_labels_read':False,'registered_as_published_protocol':False,
      'numpy_version':np.__version__,'rng':'PCG64','seed':2026122711,
      'permutation_file':path.name,'bytes':path.stat().st_size,
      'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
      'roles':{k:{'permutation_start':a,'permutation_stop':b,'nominal_rows':b-a,
                   'row_ids_sha256':hashlib.sha256(order[a:b].tobytes()).hexdigest()}
               for k,(a,b) in roles.items()},
      'deduplication':'Predeclared blinded quarantine before training; final eligible rows may decrease, never refill from outcome inspection.',
      'not_a_writer_disjointness_claim':True}
    (out/'SPLIT_DRAFT.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    print(json.dumps(record))

if __name__=='__main__':
    main()
