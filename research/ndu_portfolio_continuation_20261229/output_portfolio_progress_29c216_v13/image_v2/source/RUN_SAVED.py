"""One fresh explicit ROG role; no cloud provider or attestation claim."""
import nir_entry
def handler(source,mf_sha,review,writer):
    import nir_saved
    import nir_contract as C
    return nir_saved.verify(source,mf_sha,C.TASK_ROOT/"producer_once",review,writer)
if __name__=="__main__":raise SystemExit(nir_entry.main('reader',handler))
