"""Run new synthetic solver tests and frozen v5 Torch compatibility; no natural-data IO."""
import argparse
import hashlib
import io
import json
import pathlib
import platform
import sys
import time
import unittest
import numpy as np

FREEZE = "ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91"

def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()

class FrozenTorchCompatibility(unittest.TestCase):
    def test_original_torch_objective_gradient_and_full_hessian_vector(self):
        import torch
        from natural_objectives import statistics,CrossEntropy
        from ce_newton_reference import FullVocabularyNewton
        from test_ce_newton_reference import fixture
        h,p,z,labels,classes,columns,rest,gp=fixture()
        stats=statistics(h,p,labels,z.max(1),z[np.arange(len(z)),labels])
        ce=CrossEntropy(stats,z[:,classes],rest)
        rng=np.random.default_rng(91)
        for rho,beta in ((1e-6,1),(.1,256)):
            regularizer=rho*stats["variance_scale"]
            solver=FullVocabularyNewton(h,z[:,classes],rest,columns,gp,regularizer,beta)
            for magnitude in (0.,.1,20.):
                delta=rng.normal(size=(4,3))*magnitude
                direction=rng.normal(size=(4,3))
                x=torch.tensor(delta,dtype=torch.float64,requires_grad=True)
                value=ce.loss(x,regularizer,beta)
                gradient,=torch.autograd.grad(value,x,create_graph=True)
                hvp,=torch.autograd.grad(torch.sum(gradient*torch.from_numpy(direction)),x)
                state=solver.state(delta)
                np.testing.assert_allclose(state["objective"],float(value.detach()),rtol=2e-12,atol=2e-12)
                np.testing.assert_allclose(state["gradient"],gradient.detach().numpy(),rtol=2e-12,atol=2e-12)
                np.testing.assert_allclose(solver.hvp(state,direction),hvp.detach().numpy(),rtol=2e-11,atol=2e-11)

    def test_accepted_update_passes_original_torch_frobenius_gate(self):
        from natural_objectives import statistics,CrossEntropy
        from ce_newton_reference import FullVocabularyNewton
        from test_ce_newton_reference import fixture
        for rho,beta,scales in ((.1,16,None),(1e-6,256,[.01,.1,10.,100.])):
            h,p,z,labels,classes,columns,rest,gp=fixture(scales=scales)
            stats=statistics(h,p,labels,z.max(1),z[np.arange(len(z)),labels])
            ce=CrossEntropy(stats,z[:,classes],rest)
            regularizer=rho*stats["variance_scale"]
            solver=FullVocabularyNewton(h,z[:,classes],rest,columns,gp,regularizer,beta)
            delta,report=solver.fit()
            initial,initial_gradient,_=ce.evaluate(np.zeros_like(delta),rho,beta)
            value,gradient,_=ce.evaluate(delta,rho,beta)
            self.assertTrue(report["converged"],report)
            self.assertLessEqual(np.linalg.norm(gradient)/max(1.,np.linalg.norm(initial_gradient)),1e-7)
            np.testing.assert_allclose(value,report["final_objective"],rtol=1e-12,atol=1e-12)
            self.assertLessEqual(report["core_oracle_calls"]+2,10000)

def run(args):
    from natural_newton_training import source_check
    manifest=source_check(args.supplement_manifest,args.supplement_manifest_sha256)
    if sha(args.original_source_freeze)!=FREEZE:
        raise ValueError("v5 freeze mismatch")
    frozen=json.loads(pathlib.Path(args.original_source_freeze).read_text())
    worker=pathlib.Path(args.worker_source).resolve()
    for name,pin in frozen["files"].items():
        if sha(worker/name)!=pin["sha256"]:
            raise ValueError("original source mismatch: "+name)
    sys.path.insert(0,str(worker))
    from natural_runtime import set_threads,verify_sources
    set_threads()
    original_sources=verify_sources(args.original_source_freeze)
    import torch
    root=pathlib.Path(__file__).resolve().parent
    names=("ce_newton_reference.py","natural_newton_training.py",
           "test_ce_newton_reference.py","qualify_newton_against_v5.py")
    if set(manifest["qualification_files"])!={"test_ce_newton_reference.py","qualify_newton_against_v5.py"}:
        raise ValueError("qualification source list differs")
    for name,pin in manifest["qualification_files"].items():
        if sha(root/name)!=pin["sha256"]:
            raise ValueError("qualification source pin mismatch: "+name)
    before={name:sha(root/name) for name in names}
    output=pathlib.Path(args.out)
    output.mkdir(parents=True,exist_ok=False)
    stream=io.StringIO()
    started=time.perf_counter()
    suite=unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromName("test_ce_newton_reference"))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(FrozenTorchCompatibility))
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    seconds=time.perf_counter()-started
    after={name:sha(root/name) for name in names}
    same=(before==after and original_sources==verify_sources(args.original_source_freeze)
          and manifest==source_check(args.supplement_manifest,args.supplement_manifest_sha256))
    receipt={"schema":"pft.newton-reference.qualified-with-frozen-v5.v1",
        "before":before,"after":after,"sources_unchanged":same,
        "original_sources":original_sources,"supplement_manifest_sha256":args.supplement_manifest_sha256,
        "python":platform.python_version(),"numpy":np.__version__,"torch":torch.__version__,
        "tests_run":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "skipped":len(result.skipped),"successful":result.wasSuccessful() and same,
        "seconds":seconds,"test_log":stream.getvalue(),"natural_training_cache_loaded":False,
        "model_loaded":False,"new_model_forward":False,"calibration_or_test_loaded":False}
    with open(output/"QUALIFICATION.json","x") as handle:
        json.dump(receipt,handle,sort_keys=True,indent=2,allow_nan=False);handle.write("\n")
    print(stream.getvalue())
    print(json.dumps({"successful":receipt["successful"],"tests_run":result.testsRun,
                      "receipt_sha256":sha(output/"QUALIFICATION.json")},sort_keys=True))
    if not receipt["successful"]:
        raise SystemExit(1)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("worker-source","original-source-freeze","supplement-manifest",
                 "supplement-manifest-sha256","out"):
        parser.add_argument("--"+name,required=True)
    run(parser.parse_args())
