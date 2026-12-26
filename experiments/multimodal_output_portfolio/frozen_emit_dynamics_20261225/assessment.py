"""Full frozen weighted objective; a distinct actually free-controller Emit path."""
from dataclasses import dataclass
import math
import numpy as np
from anchor import parameters_digest, body_words_digest, array_identity, validate_observed
from counting import trace_calls, public_counts
from settings import ETA, PRICE
from deployment import emit_forward
from diagnostics import quality_metrics


def context_ce(values):
    values = [float(x) for x in values]
    if not values or not all(math.isfinite(x) for x in values):
        raise ValueError("A finite nonempty context cohort is required")
    scores = [-ETA*x for x in values]
    maximum = max(scores)
    return -(maximum+math.log(math.fsum(math.exp(x-maximum) for x in scores)/len(scores)))/ETA


class AttemptFailure(RuntimeError):
    def __init__(self,cause,trace,tree=None):
        super().__init__(str(cause))
        self.cause, self.trace, self.tree = cause,trace,tree


@dataclass
class Emit:
    parameters: object
    prepared: object
    state: object
    readout: np.ndarray
    outputs: np.ndarray
    law: object
    leaf: object
    metrics: dict
    calls: dict


def emit_bypass(anchor,reference,parameters,observed):
    anchor.validate(parameters)
    validate_observed(observed,reference)
    law = anchor.provider.bind(observed)
    forward = emit_forward(anchor,reference,parameters,observed)
    prepared,state,readout,outputs = forward.prepared,forward.state,forward.readout,forward.outputs
    with trace_calls(reference,len(observed)) as trace:
        try:
            leaf = reference.dep.terminal.terminal(outputs,observed,law)
        except Exception as error:
            raise AttemptFailure(error,trace) from error
    net = context_ce(leaf.value-3*PRICE)
    metrics = {"candidate_kind":"static_emit_bypass","root_recursive_utility":net,
               "external_root_ce":net,"gross_root_ce":context_ce(leaf.value),
               "emit4_diagnostic_ce":context_ce(leaf.value-4*PRICE),
               "mean_physical_work":3.,"maximum_path_work":3,
               "actual_deployment_ledger":{"encoder_initial_examples":len(observed),
                   "paired_head_examples":len(observed),"actor_examples":0,
                   "innovation_kernel_examples":0,"qvi_tick_examples":0},
               "terminal_score_deployment_charge":0,
               "mean_token_accuracy":float(np.mean(np.sum(law.probabilities*leaf.target_probability,axis=1))),
               "mean_image_quality":float(np.mean(np.sum(law.probabilities*(1-leaf.mse),axis=1)))}
    metrics["mean_gross_reward"] = .5*(metrics["mean_token_accuracy"]+metrics["mean_image_quality"])
    metrics["mean_net_reward"] = metrics["mean_gross_reward"]-3*PRICE
    return Emit(parameters,prepared,state,readout,outputs,law,leaf,metrics,
                {"forward":forward.calls,"offline_terminal_scoring":public_counts(trace)})


@dataclass
class Assessment:
    parameters: object
    tree: object
    objective: object
    paths: list
    metrics: dict
    calls: dict
    free_gradient: object
    full_gradient: object
    input_bar: object
    gradient_diagnostics: object


class Evaluator:
    def __init__(self,anchor,reference,observed):
        anchor.check()
        validate_observed(observed,reference)
        self.anchor,self.reference = anchor,reference
        self.assessment_sequence = 0
        self.operation_records = []
        self.observed = observed.copy()
        self.observed.flags.writeable = False
        self.emit = emit_bypass(anchor,reference,anchor.parameters,self.observed)

    def assess(self,parameters,*,gradient=False,ablation="complete"):
        self.anchor.validate(parameters)
        validate_observed(self.observed,self.reference)
        law = self.anchor.provider.bind(self.observed)
        if law.content_digest != self.emit.law.content_digest:
            raise ValueError("A supposedly frozen conditional law changed before forward")
        tree = objective = None
        assessment_id = self.assessment_sequence
        self.assessment_sequence += 1
        with trace_calls(self.reference,len(self.observed)) as trace:
            try:
                tree = self.reference.core.forward(parameters,self.observed,self.anchor.mean,self.anchor.signal)
                root = tree.nodes[()]
                if (array_identity(root.state.flat()) != array_identity(self.emit.state.flat())
                        or array_identity(root.outputs) != array_identity(self.emit.outputs)
                        or array_identity(tree.encoded) != array_identity(self.emit.prepared.encoded)):
                    raise AssertionError("The immutable Emit state/output changed")
                objective = self.reference.objective.evaluate(tree,law)
                paths = self.reference.support.path_law(tree,objective)
                external = self.reference.support.external_net_ce(paths)
                if abs(external-objective.metrics["root_physical_flat_ce_diagnostic"])>3e-13:
                    raise AssertionError("Independent exact-path CE differs")
                full = input_bar = diagnostics = restricted = None
                if gradient:
                    full,input_bar,diagnostics = self.reference.adjoint.gradients(
                        tree,objective,self.anchor.provider,ablation=ablation)
                    restricted = self.anchor.restricted_gradient(full)
                self.anchor.validate(parameters)
            except Exception as error:
                self.operation_records.append({"assessment_id":assessment_id,"status":"failed",**public_counts(trace)})
                raise AttemptFailure(error,trace,tree) from error
        self.operation_records.append({"assessment_id":assessment_id,"status":"completed",**public_counts(trace)})
        metrics = dict(objective.metrics)
        metrics.update(quality_metrics(tree,objective))
        metrics.update(assessment_id=assessment_id,external_root_ce=external,emit3_external_root_ce=self.emit.metrics["external_root_ce"],
            external_gain_vs_emit3=external-self.emit.metrics["external_root_ce"],
            root_recursive_gain_vs_emit3=-objective.loss-self.emit.metrics["root_recursive_utility"],
            parameters_sha256=parameters_digest(parameters),body76_words_sha256=body_words_digest(parameters),
            fixed_emit_f64_words_equal=True,
            identity_scope="complete nine-block F64 identity and separate body76 words; not native HCSN digest")
        return Assessment(parameters,tree,objective,paths,metrics,
                          {"assessment_id":assessment_id,**public_counts(trace)},
                          restricted,full,input_bar,diagnostics)
