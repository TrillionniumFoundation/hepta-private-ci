"""Numerical/integrity qualification; synthetic inputs here are unit fixtures only."""
import ast
import pathlib
import unittest
from unittest import mock
import numpy as np
import torch
import natural_objectives as objectives
from natural_objectives import statistics,system,direct,pcg,residual_report,CrossEntropy,ridge_value_gradient
from natural_runtime import ParentIdentity,tensor_sha
from prepare_natural_inputs import body_bytes,sample_positions

def fixture():
    rng=np.random.default_rng(71)
    h=rng.normal(size=(11,4))
    p=rng.normal(size=(7,4))
    labels=np.asarray([1,4,6,1,6,4,1,4,6,1,4])
    z=rng.normal(size=(11,9))
    stats=statistics(h,p,labels,z.max(1),z[np.arange(len(z)),labels])
    c=stats["classes"]
    mask=np.ones(z.shape[1],dtype=bool); mask[c]=False
    rest=torch.logsumexp(torch.from_numpy(z[:,mask]),dim=1).numpy()
    return stats,z,CrossEntropy(stats,z[:,c],rest)

class ObjectiveTests(unittest.TestCase):
    def test_compressed_full_vocabulary_value_and_gradient(self):
        stats,z,ce=fixture()
        rng=np.random.default_rng(72)
        for magnitude in (0.0,0.3,20.0):
            delta=rng.normal(size=(4,3))*magnitude
            for rho,beta in ((1e-6,1),(0.1,256)):
                actual,gradient,regularizer=ce.evaluate(delta,rho,beta)
                x=torch.tensor(delta,dtype=torch.float64,requires_grad=True)
                offset=torch.zeros_like(torch.from_numpy(z))
                offset[:,stats["classes"]]=torch.from_numpy(stats["h"])@x
                labels=torch.from_numpy(stats["classes"][stats["columns"]])
                loss=torch.nn.functional.cross_entropy(torch.from_numpy(z)+offset,labels)
                protection=torch.from_numpy(stats["p"])@x
                loss=loss+beta*torch.sum(protection*protection)/(2*len(protection))+regularizer*torch.sum(x*x)/2
                expected,=torch.autograd.grad(loss,x)
                np.testing.assert_allclose(actual,float(loss.detach()),rtol=3e-13,atol=1e-10)
                np.testing.assert_allclose(gradient,expected.detach().numpy(),rtol=2e-12,atol=2e-12)
                centered=ce.optimization_loss(x,regularizer,beta)
                centered_gradient,=torch.autograd.grad(centered,x)
                baseline=ce.loss(torch.zeros_like(x),regularizer,beta)
                np.testing.assert_allclose(float(centered.detach()+baseline),actual,rtol=3e-13,atol=1e-10)
                np.testing.assert_allclose(centered_gradient.detach().numpy(),gradient,rtol=2e-12,atol=2e-12)

    def test_centered_loss_exact_clamp_boundaries_and_adjacent_values(self):
        h=np.ones((2,1)); p=np.zeros((2,1)); labels=np.zeros(2,dtype=np.int64)
        stats=statistics(h,p,labels,np.zeros(2),np.zeros(2))
        ce=CrossEntropy(stats,np.zeros((2,1)),np.zeros(2))
        original_clamp=torch.clamp
        class BoundaryZeroClamp(torch.autograd.Function):
            @staticmethod
            def forward(ctx,value,lower,upper):
                ctx.save_for_backward(value)
                ctx.lower=lower; ctx.upper=upper
                return original_clamp(value,min=lower,max=upper)
            @staticmethod
            def backward(ctx,gradient):
                value,=ctx.saved_tensors
                inside=torch.ones_like(value,dtype=torch.bool)
                if ctx.lower is not None:
                    inside=inside&(value>ctx.lower)
                if ctx.upper is not None:
                    inside=inside&(value<ctx.upper)
                return gradient*inside,None,None
        def boundary_zero(value,min=None,max=None):
            return BoundaryZeroClamp.apply(value,min,max)
        values=(np.nextafter(-40.0,-np.inf),-40.0,np.nextafter(-40.0,0.0),
                np.nextafter(40.0,0.0),40.0,np.nextafter(40.0,np.inf))
        for forced_zero in (False,True):
            with mock.patch.object(torch,"clamp",boundary_zero if forced_zero else original_clamp):
                for value in values:
                    x=torch.tensor([[value]],dtype=torch.float64,requires_grad=True)
                    centered=ce.optimization_loss(x,0.0,0)
                    gc,=torch.autograd.grad(centered,x)
                    full=ce.loss(x,0.0,0)
                    gf,=torch.autograd.grad(full,x)
                    base=ce.loss(torch.zeros_like(x),0.0,0)
                    np.testing.assert_allclose(float(centered.detach()+base),float(full.detach()),rtol=1e-12,atol=1e-12)
                    np.testing.assert_allclose(gc.detach().numpy(),gf.detach().numpy(),rtol=1e-12,atol=1e-12)

    def test_real_lbfgs_accepted_point_matches_external_evaluation(self):
        _,_,ce=fixture()
        delta,report=ce.fit(0.1,16)
        value,gradient,regularizer=ce.evaluate(delta,0.1,16)
        self.assertTrue(report["converged"])
        self.assertAlmostEqual(value,report["final_objective"],places=12)
        self.assertAlmostEqual(float(np.linalg.norm(gradient)),report["gradient_frobenius"],places=12)
        self.assertLessEqual(report["global_fit_evaluations"]+2,10000)
        self.assertLessEqual(report["iterations"],2000)
        self.assertAlmostEqual(float(np.sum(gradient*gradient))/(2*regularizer),
                               report["strong_convexity_suboptimality_bound"],places=12)

    def test_zero_parent_oracle_independent_full_softmax(self):
        stats,z,ce=fixture()
        logits=torch.from_numpy(z)
        logp=torch.log_softmax(logits,dim=1).numpy()
        labels=stats["classes"][stats["columns"]]
        nll=-logp[np.arange(len(z)),labels]
        probabilities=np.exp(logp[:,stats["classes"]])
        probabilities[np.arange(len(z)),stats["columns"]]-=1
        gradient=stats["h"].T@probabilities/len(z)
        ce.verify_parent(nll,gradient)
        with self.assertRaisesRegex(ValueError,"oracle mismatch"):
            ce.verify_parent(nll+1e-4,gradient)

    def test_direct_and_pcg_same_spd_and_zero_rhs_columns(self):
        rng=np.random.default_rng(73)
        m=rng.normal(size=(13,13))
        a=m.T@m+0.3*np.eye(13)
        rhs=rng.normal(size=(13,6)); rhs[:,1]=0
        d,dr=direct(a,rhs)
        c,cr=pcg(a,rhs)
        self.assertTrue(dr["converged"])
        self.assertTrue(cr["converged"])
        np.testing.assert_allclose(c,d,rtol=2e-7,atol=1e-7)
        self.assertEqual(cr["per_column_iterations"][1],0)
        np.testing.assert_array_equal(c[:,1],np.zeros(13))
        expected=np.linalg.norm(a@c-rhs)/max(1.0,np.linalg.norm(rhs))
        self.assertEqual(cr["relative_gradient"],expected)

    def test_tiny_rhs_uses_fixed_zero_initial_gradient_denominator(self):
        a=np.diag([1.0,3.0,5.0])
        r=np.full((3,2),1e-12)
        c,report=pcg(a,r)
        self.assertTrue(report["converged"])
        self.assertEqual(report["relative_gradient"],float(np.linalg.norm(a@c-r)))
        zero=np.zeros_like(r)
        _,report=pcg(a,zero)
        self.assertEqual(report["relative_gradient"],0.0)

    def test_global_closure_cap_survives_optimizer_extra_calls(self):
        _,_,ce=fixture()
        def deliberately_overrun(optimizer,closure):
            # Emulate a line-search trial installed before an exception.
            with torch.no_grad():
                optimizer.param_groups[0]["params"][0].fill_(0.25)
            for _ in range(100):
                closure()
        with mock.patch.object(objectives,"CE_MAX_EVALUATIONS",12),mock.patch.object(torch.optim.LBFGS,"step",deliberately_overrun):
            trial,report=ce.fit(1e-3,16)
        self.assertEqual(report["closure_evaluations"],8)
        self.assertLessEqual(report["global_fit_evaluations"]+report["reserved_postfit_objective_checks"],12)
        self.assertIn("EvaluationBudget",report["failure"])
        np.testing.assert_array_equal(trial,np.full_like(trial,0.25))
        self.assertFalse(report["converged"])
        self.assertFalse(report["accepted_point_recomputed"])
        self.assertTrue(report["terminal_point_recomputed"])
        self.assertEqual(report["terminal_point_status"],"unaccepted_trial_after_optimizer_exception")

    def test_ridge_gradient_and_strong_convexity_bound(self):
        stats,_,_=fixture()
        a,r,regularizer=system(stats,1e-3,16)
        optimum,report=direct(a,r)
        value,gradient,_=ridge_value_gradient(stats,optimum,1e-3,16)
        self.assertTrue(report["converged"])
        rng=np.random.default_rng(74)
        perturbed=optimum+0.1*rng.normal(size=optimum.shape)
        changed,g,_=ridge_value_gradient(stats,perturbed,1e-3,16)
        self.assertGreaterEqual(changed,value-1e-12)
        self.assertLessEqual(changed-value,float(np.sum(g*g))/(2*regularizer)+1e-10)
        direction=rng.normal(size=perturbed.shape)
        epsilon=1e-6
        plus=ridge_value_gradient(stats,perturbed+epsilon*direction,1e-3,16)[0]
        minus=ridge_value_gradient(stats,perturbed-epsilon*direction,1e-3,16)[0]
        self.assertAlmostEqual((plus-minus)/(2*epsilon),float(np.sum(g*direction)),places=6)

    def test_low_gradient_trial_after_exception_is_never_converged(self):
        _,_,ce=fixture()
        optimum,success=ce.fit(0.1,16)
        self.assertTrue(success["converged"])
        def fail_at_stationary_trial(optimizer,closure):
            with torch.no_grad():
                optimizer.param_groups[0]["params"][0].copy_(torch.from_numpy(optimum))
            raise RuntimeError("line-search exception at unaccepted stationary trial")
        with mock.patch.object(torch.optim.LBFGS,"step",fail_at_stationary_trial):
            returned,report=ce.fit(0.1,16)
        np.testing.assert_array_equal(returned,optimum)
        self.assertLessEqual(report["relative_gradient"],1e-7)
        self.assertFalse(report["converged"])
        self.assertFalse(report["accepted_point_recomputed"])
        self.assertTrue(report["terminal_point_recomputed"])

    def test_final_external_evaluation_failure_preserves_budget_account(self):
        _,_,ce=fixture()
        original=ce.evaluate
        evaluations=0
        def failing_final(*args,**kwargs):
            nonlocal evaluations
            evaluations+=1
            if evaluations==2:
                raise RuntimeError("deliberate independent final evaluation failure")
            return original(*args,**kwargs)
        def single_closure(optimizer,closure):
            return closure()
        with mock.patch.object(ce,"evaluate",failing_final),mock.patch.object(torch.optim.LBFGS,"step",single_closure):
            _,report=ce.fit(0.1,16)
        self.assertFalse(report["converged"])
        self.assertEqual(report["closure_evaluations"],1)
        self.assertEqual(report["global_fit_evaluations"],3)
        self.assertFalse(report["terminal_point_recomputed"])
        self.assertFalse(report["accepted_point_recomputed"])
        self.assertIn("independent final",report["final_evaluation_failure"])

    def test_initial_evaluation_failure_is_counted_without_optimizer(self):
        _,_,ce=fixture()
        with mock.patch.object(ce,"evaluate",side_effect=RuntimeError("initial evaluation unavailable")),mock.patch.object(torch.optim.LBFGS,"step") as step:
            _,report=ce.fit(0.1,16)
        step.assert_not_called()
        self.assertFalse(report["converged"])
        self.assertEqual(report["global_fit_evaluations"],1)
        self.assertEqual(report["closure_evaluations"],0)
        self.assertEqual(report["failure_stage"],"initial_evaluation")
        self.assertFalse(report["terminal_evaluation_attempted"])

    def test_nonfinite_exception_trial_keeps_failure_and_call_counts(self):
        _,_,ce=fixture()
        def fail_nonfinite(optimizer,closure):
            with torch.no_grad():
                optimizer.param_groups[0]["params"][0].fill_(float("nan"))
            raise RuntimeError("nonfinite trial")
        with mock.patch.object(torch.optim.LBFGS,"step",fail_nonfinite):
            trial,report=ce.fit(0.1,16)
        self.assertTrue(np.isnan(trial).all())
        self.assertFalse(report["converged"])
        self.assertEqual(report["global_fit_evaluations"],2)
        self.assertFalse(report["terminal_point_recomputed"])
        self.assertIsNone(report["final_objective"])
        self.assertIn("nonfinite terminal",report["final_evaluation_failure"])

class TinyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embed_out=torch.nn.Linear(3,8,bias=False)
        self.backbone=torch.nn.Parameter(torch.arange(6,dtype=torch.float32).reshape(2,3))
    def get_output_embeddings(self):
        return self.embed_out

class InstallationTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(75)
        self.model=TinyModel()
        self.classes=np.asarray([1,3,6])
        self.identity=ParentIdentity(self.model,self.classes)
    def test_actual_fp32_rows_and_exact_finally_restoration(self):
        original=self.model.embed_out.weight.detach().clone()
        delta=np.full((3,3),0.123456789,dtype=np.float64)
        with self.identity.install(delta) as (installed,record):
            expected=np.asarray(original.numpy()[self.classes].astype(np.float64)+delta.T,dtype=np.float32)
            actual=self.model.embed_out.weight.detach().numpy()
            np.testing.assert_array_equal(actual[self.classes].view(np.uint32),expected.view(np.uint32))
            np.testing.assert_array_equal(installed,(expected.astype(np.float64)-original.numpy()[self.classes].astype(np.float64)).T)
            mask=np.ones(8,dtype=bool); mask[self.classes]=False
            np.testing.assert_array_equal(actual[mask],original.numpy()[mask])
        self.assertEqual(tensor_sha(self.model.embed_out.weight),self.identity.head_hash)
        self.assertIn("restored_parent_head_sha256",record)

    def test_exception_restores_parent(self):
        class DeliberateFailure(Exception):
            pass
        with self.assertRaises(DeliberateFailure):
            with self.identity.install(np.ones((3,3))):
                raise DeliberateFailure()
        self.identity.check_parent()

    def test_nonfinite_update_rejected_without_mutation(self):
        with self.assertRaises(ValueError):
            with self.identity.install(np.full((3,3),np.nan)):
                self.fail("invalid update admitted")
        self.identity.check_parent()

    def test_immutable_row_mutation_is_detected(self):
        with self.assertRaisesRegex(ValueError,"parent restoration"):
            with self.identity.install(np.zeros((3,3))):
                with torch.no_grad():
                    self.model.embed_out.weight[0,0]+=1

class PreparationTests(unittest.TestCase):
    def test_partition_context_bounds(self):
        for start,end,count in ((0,10000,2048),(10000,14000,512),(14000,18000,512)):
            positions=sample_positions(start,end,count)
            self.assertEqual(len(set(map(int,positions))),count)
            self.assertGreaterEqual(int(positions.min())-128,start)
            self.assertLess(int(positions.max()),end)
        with self.assertRaises(ValueError):
            sample_positions(0,200,100)

    def test_wrapper_ambiguity_rejected(self):
        start=b"*** START OF THE PROJECT GUTENBERG EBOOK EXAMPLE ***\n"
        end=b"\n*** END OF THE PROJECT GUTENBERG EBOOK EXAMPLE ***\n"
        self.assertEqual(body_bytes(b"header\n"+start+b"Hello\n"+end+b"footer").strip(),b"Hello")
        for raw in (b"no markers",start+start+b"Hello"+end,end+b"Hello"+start):
            with self.assertRaises(ValueError):
                body_bytes(raw)

    def test_repeated_context_fails_without_resampling(self):
        import argparse
        import hashlib
        import tempfile
        from types import SimpleNamespace
        import tokenizers
        import prepare_natural_inputs as prepare
        text=b"*** START OF THE PROJECT GUTENBERG EBOOK EXAMPLE ***\nNatural text.\n*** END OF THE PROJECT GUTENBERG EBOOK EXAMPLE ***\n"
        class RepeatedTokenizer:
            def no_padding(self): pass
            def no_truncation(self): pass
            def encode(self,*args,**kwargs):
                return SimpleNamespace(ids=[1]*10000)
        with tempfile.TemporaryDirectory() as root:
            root=pathlib.Path(root)
            tokenizer=root/"tokenizer.json"; tokenizer.write_bytes(b"{}")
            book=root/"book.txt"; book.write_bytes(text)
            pins={"tokenizer.json":hashlib.sha256(b"{}").hexdigest(),
                  "frankenstein.txt":hashlib.sha256(text).hexdigest(),
                  "time_machine.txt":hashlib.sha256(text).hexdigest()}
            args=argparse.Namespace(tokenizer=str(tokenizer),frankenstein=str(book),
              time_machine=str(book),out=str(root/"out"))
            fake=SimpleNamespace(from_file=lambda path:RepeatedTokenizer())
            with mock.patch.object(prepare,"PINS",pins),mock.patch.object(tokenizers,"Tokenizer",fake):
                with self.assertRaisesRegex(ValueError,"duplicate context"):
                    prepare.prepare(args)
            self.assertFalse((root/"out"/"INPUT_MANIFEST.json").exists())

    def test_evaluation_entry_has_no_fit_or_objective_import(self):
        path=pathlib.Path(__file__).with_name("natural_evaluate.py")
        tree=ast.parse(path.read_text())
        imported=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom):
                imported.append(node.module)
            elif isinstance(node,ast.Import):
                imported.extend(alias.name for alias in node.names)
        self.assertNotIn("natural_fit",imported)
        self.assertNotIn("natural_objectives",imported)

if __name__=="__main__":
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    unittest.main(verbosity=2)
