"""Read-only consumer of the frozen study, with a separately pinned entrypoint."""
import hashlib
from pathlib import Path
import sys
import numpy as np

SOURCE_PIN="5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331"
REL="research/seven_cell_audit_20261220_continuation/learning_regularization"
BASE="research/seven_cell_audit_20261220_continuation/learning_method"
CAL="research/seven_cell_audit_20261219/calibrated_fresh"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def require(ok,message):
    if not ok:
        raise ValueError(message)

def inventory(root):
    result={}
    for path in sorted(Path(root).rglob("*")):
        require(not path.is_symlink(),"symlink in retained study")
        if path.is_file():
            result[str(path.relative_to(root))]={"bytes":path.stat().st_size,"sha256":sha(path)}
    return result

class StudyInputs:
    def __init__(self,root,fit_pin,calibration_pin,result_pin):
        self.root=Path(root).resolve()
        self.pins={"source":SOURCE_PIN,"fit":fit_pin,"calibration":calibration_pin,"result":result_pin}
        self.before=inventory(self.root)
        require(sha(self.root/"SOURCE_MANIFEST.json")==SOURCE_PIN,"external source pin")
        for path in ("scripts",CAL,BASE,REL):
            sys.path.insert(0,str(self.root/"source"/path))
        from reg_io import load
        from reg_study import load_fits
        from reg_calibrate import load_profiles
        from reg_barriers import require_final
        self.protocol,self.manifest=load(self.root,SOURCE_PIN)
        self.models,self.fit=load_fits(self.root,self.protocol,SOURCE_PIN,fit_pin)
        self.profiles,self.calibration=load_profiles(self.root,self.protocol,SOURCE_PIN,fit_pin,calibration_pin,self.models)
        self.result=require_final(self.root,"RESULT.json",result_pin,"confirm",SOURCE_PIN)
        require(self.result["fit_pin"]==fit_pin and self.result["calibration_pin"]==calibration_pin,"confirmation binding")
        require(len(self.result["cases"])==24,"24 confirmation cases")
        self.origins()

    def origins(self):
        # The qualification has its own pinned __main__; do not impersonate the original runner.
        expected=self.manifest["modules"]
        source=self.root/"source"
        result={}
        for name,module in sorted(sys.modules.items()):
            path=getattr(module,"__file__",None)
            path=Path(path).resolve() if path else None
            inside=path is not None and path.is_relative_to(source)
            if name=="__main__":
                continue
            relevant=inside or name in expected or name.split(".")[0] in ("hepta_cells","hepta_pred1")
            if not relevant:
                continue
            require(name in expected and path==source/expected[name],"foreign imported project module: "+name)
            spec=getattr(module,"__spec__",None)
            require(spec is None or Path(spec.origin).resolve()==path,"foreign module loader")
            require(sha(path)==self.manifest["files"][expected[name]]["sha256"],"imported bytes changed")
            result[name]={"path":expected[name],"sha256":sha(path)}
        return result

    def panels(self):
        from reg_io import cases,verify,read
        from learning_core import public_features
        require([x["case"] for x in self.result["cases"]]==cases(self.protocol),"exact case registry")
        for entry in self.result["cases"]:
            case=entry["case"];name=case["name"]
            directory=self.root/"confirmation"/name
            verify(directory,entry["index_pin"])
            record=read(directory/"RECORD.json")
            require(record["case"]==case and record["source_pin"]==SOURCE_PIN and
                record["fit_pin"]==self.pins["fit"] and record["calibration_pin"]==self.pins["calibration"],"panel record binding")
            names=[f"task{t}-family{f}" for t in (0,1) for f in (0,1)]
            require([r["input"]["name"] for r in record["panels"]]==names,"complete balanced panel registry")
            beta=self.models[name]["ordinary26"]
            alpha=self.profiles[name]["ordinary26"]["alpha"]
            require(beta.shape==(26,) and beta.dtype==np.float64 and np.isfinite(beta).all(),"frozen ordinary head")
            require(0<=alpha<=1 and np.isfinite(alpha),"original alpha")
            for row in record["panels"]:
                desc=row["input"];panel_name=desc["name"]
                pp=directory/"panels"/(panel_name+".npz")
                pr=directory/"predictions"/(panel_name+".npz")
                require(sha(pp)==desc["sha256"] and sha(pr)==row["predictions_sha256"],"panel/prediction identity")
                with np.load(pp,allow_pickle=False) as saved:
                    require(set(saved.files)=={"episodes","features","labels"},"public panel fields")
                    episodes=saved["episodes"].copy();labels=saved["labels"].copy();mem=saved["features"].copy()
                tasks,features,phi=public_features(episodes)
                require(phi.shape==(64,26) and np.array_equal(features,mem),"frozen public features")
                require(desc["rows"]==64 and desc["metadata"]["role"]=="confirmation","confirmation role")
                require(np.all(tasks==desc["metadata"]["task"]) and labels.shape==(64,) and np.isin(labels,[0,1]).all(),"panel task/labels")
                with np.load(pr,allow_pickle=False) as saved:
                    raw=saved["ordinary26__raw"].copy()
                    calibrated=saved["ordinary26__calibrated"].copy()
                    require(np.array_equal(saved["labels"],labels),"prediction labels")
                require(raw.shape==(64,) and np.isfinite(raw).all() and np.isfinite(calibrated).all(),"saved finite margins")
                require(np.array_equal(phi@beta,raw) and np.array_equal(alpha*raw,calibrated),"saved prediction/profile replay")
                yield {"case":case,"name":panel_name,"task":desc["metadata"]["task"],"family":desc["metadata"]["family"],
                    "beta":beta,"alpha":float(alpha),"phi":phi,"labels":labels,"raw":raw,"calibrated":calibrated,"scores":row["scores"],
                    "input_sha256":desc["sha256"],"predictions_sha256":row["predictions_sha256"]}

    def final_checks(self):
        from reg_io import load
        load(self.root,SOURCE_PIN)
        require(inventory(self.root)==self.before,"retained study changed")
        return self.origins()
