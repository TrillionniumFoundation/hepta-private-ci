"""One fresh explicit ROG role; no cloud provider or attestation claim."""
import nir_entry
def handler(source,mf_sha,review,writer):
    import nir_model
    return nir_model.run(source,writer)
if __name__=="__main__":raise SystemExit(nir_entry.main('producer',handler))
