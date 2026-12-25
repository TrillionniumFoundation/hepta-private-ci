"""Select the first independent perturbation per held-out tuple before inspecting correctness."""
from policy import encoders,dataset,lock,observation,live,np,Path,json,hashlib
from sensors import TE


def run():
    models=encoders(dataset("fit"))
    paid=lock(models,dataset("policy"),dataset("dev"))["ndu"]["ctl"]
    receipt=hashlib.sha256()
    out=[]
    for r,y in enumerate(TE):
        raw=observation(y,400*100000+r,False)
        for v in raw:
            receipt.update(v.encode() if isinstance(v,str) else v.tobytes())
        pred,act,seq=live(models,paid,raw)
        out.append(dict(case=r,input_sha_chain=receipt.hexdigest(),requested=y.tolist(),
                 inferred=pred.tolist(),reads=[int(i) for i in seq]))
    return out


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
