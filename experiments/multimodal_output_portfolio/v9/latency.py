"""Paired execution with the same model, requests, action sequence and payloads."""
from media import np,json,sys,Path,load_cache,sha
from sparse import infer,fit
from crema_stem import Stem
from hia_choice import step
from check_hia_choice import build
from tempfile import TemporaryDirectory
from itertools import chain


def run(base,backend,native,stem):
    data,_ = load_cache(base)
    _,words,_,audio,video=data[-1]
    model=fit(*data[:2],True,full_bank=True)
    names=("sparse_hia","full_hia","sparse_python","sparse_raw")
    order=[[0,1,3,2],[1,2,0,3],[2,3,1,0],[3,0,2,1]]
    report=dict(order=order,counts={},digests={},mp1=sha(native.read_bytes()),
                stem=sha(stem.read_bytes()),seconds={name:[] for name in names})
    ref=None
    with TemporaryDirectory(dir=Path.cwd()) as temp:
        machine=build(backend,Path(temp),report)
        with Stem(stem) as reader:
            for case in chain(range(4),*order):
                key=names[case]
                paths,score,final,record=infer(model,True,words,audio[:,:20],video[:,:5],
                    native,reader.visible,(machine,machine,step,None)[case],
                    readout="all" if case==1 else "selected")
                visible=(paths,score,np.column_stack([np.vstack([x[j] for x in final]) for j in range(4)]))
                if ref is None:
                    ref=visible
                assert paths==ref[0] and np.array_equal(score,ref[1]) and np.array_equal(visible[2],ref[2])
                assert record["transcript"]==report["digests"].setdefault(key,record["transcript"])
                assert record["calls"]==report["counts"].setdefault(key,record["calls"])
                assert not record["hia_fallbacks"]
                report["seconds"][key].append(record["elapsed_s"])
        assert len(set(report["digests"][k] for k in names[:3]))==1
    report["medians_after_first"]={k:float(np.median(v[1:])) for k,v in report["seconds"].items()}
    report["differences_vs_sparse_hia"]={k:(np.array(v[1:])-report["seconds"][names[0]][1:]).tolist()
                                           for k,v in report["seconds"].items()}
    return report


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:5])),allow_nan=False))
