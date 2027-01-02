"""Validate the hardened proposal interface against retained exact reference bytes."""
import argparse
import ast
from dataclasses import fields, replace
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile

from tools.hcsn.clock_memory_20261231.model import Gene, canonical


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fraction(pair):
    return Fraction(pair[0],pair[1])


def function_tree(text,name):
    module=ast.parse(text)
    nodes=[node for node in module.body if isinstance(node,ast.FunctionDef) and node.name==name]
    if len(nodes)!=1:raise ValueError("one named algorithm required")
    return ast.dump(nodes[0],include_attributes=False)


def main(source,protocol_path,prior_archive,output):
    source_path=Path(source)
    source_bytes=source_path.read_bytes()
    protocol_bytes=Path(protocol_path).read_bytes()
    protocol=json.loads(protocol_bytes)
    archive_bytes=Path(prior_archive).read_bytes()
    prior=protocol["prior_archive"]
    if len(archive_bytes)!=prior["bytes"] or digest(archive_bytes)!=prior["sha256"]:
        raise ValueError("prior complete archive identity")
    with zipfile.ZipFile(prior_archive) as archive:
        manifest=json.loads(archive.read("MANIFEST.json"))
        if set(archive.namelist())!=set(manifest["files"])|{"MANIFEST.json"}:
            raise ValueError("prior archive extent")
        original={}
        for name,row in manifest["files"].items():
            data=archive.read(name)
            if len(data)!=row["bytes"] or digest(data)!=row["sha256"]:
                raise ValueError("prior member identity")
            original[name]=data
    old_source=original["code/tools/hcsn/clock_memory_capacity_20261231/field.py"]
    old_result_bytes=original["output/RESULT.json"]
    if digest(old_source)!=prior["source_sha256"] or digest(old_result_bytes)!=prior["result_sha256"]:
        raise ValueError("prior source or result binding")
    old_result=json.loads(old_result_bytes)
    old_protocol=json.loads(original["code/research/hcsn_clock_memory_capacity_20261231/PROTOCOL.json"])
    if old_result["status"]!="passed" or old_result["objective_intervals"]!=4803:
        raise ValueError("prior qualification state")
    for name in protocol["unchanged_algorithms"]:
        if function_tree(old_source.decode(),name)!=function_tree(source_bytes.decode(),name):
            raise ValueError("changed selection algorithm needs new reference qualification")
    name="clock_memory_capacity_hardened"
    spec=importlib.util.spec_from_file_location(name,source_path)
    candidate=importlib.util.module_from_spec(spec)
    sys.modules[name]=candidate
    spec.loader.exec_module(candidate)
    if candidate.MAX_RATIONAL_BITS!=protocol["rational_bit_limit"]:
        raise ValueError("bit-bound identity")
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    saved={row["name"]:row for row in old_result["algebra_cases"]}
    selections=[]
    for row in old_protocol["cases"]:
        selected=candidate.select_intervals(fraction(row["a"]),fraction(row["beta"]),*row["bounds"])
        if selected!=row["expected"] or selected!=saved[row["name"]]["selected"]:
            raise AssertionError("retained exact optimum changed")
        selections.append(dict(name=row["name"],selected=selected))
    if len(selections)!=protocol["selection_regression_conditions"]:
        raise AssertionError("selection coverage")
    common=dict(lipschitz=Fraction(1),channels=2,window=Fraction(1,2),lower=1,
        clock=old_protocol["proposal_common"]["clock"],unit=old_protocol["proposal_common"]["unit"],
        task_contract=hashlib.sha256(b"illustrative-bound-contract; not empirical task evidence").hexdigest())
    proposals=[]
    base=None
    for row in old_protocol["proposals"]:
        proposal=candidate.propose(**common,beta=fraction(row["beta"]),upper=row["upper"],profile=row["profile"])
        if base is None:base=proposal
        gene_data=proposal.gene.dumps()
        proposal_data=proposal.dumps()
        if gene_data!=original["output/gene-"+row["name"]+".json"]:
            raise AssertionError("changed authored weight bytes")
        if proposal_data!=original["output/proposal-"+row["name"]+".json"]:
            raise AssertionError("changed accepted proposal bytes")
        values={field.name:getattr(proposal,field.name) for field in fields(proposal)}
        direct=candidate.CapacityProposal(**values)
        copied=replace(proposal)
        if direct.dumps()!=proposal_data or copied.dumps()!=proposal_data:
            raise AssertionError("direct or replace round trip")
        if direct.initial().rows or copied.initial().rows:
            raise AssertionError("new grid acquired fabricated history")
        (root/("gene-"+row["name"]+".json")).write_bytes(gene_data)
        (root/("proposal-"+row["name"]+".json")).write_bytes(proposal_data)
        proposals.append(dict(name=row["name"],gene_sha256=digest(gene_data),
            proposal_sha256=digest(proposal_data),direct_and_replace_roundtrip=True))
    if len(proposals)!=protocol["factory_proposals"]:
        raise AssertionError("proposal coverage")

    g=base.gene
    def gene(slots=g.slots,channels=g.channels,step=None):
        step=step if step is not None else Fraction(g.step_numerator,g.step_denominator)
        return Gene(slots,channels,g.clock,step.numerator,step.denominator,g.unit)
    defaults=dict(common,beta=Fraction(1,50),upper=32,profile="hia-ingest-v1")
    def factory(**updates):
        args=dict(defaults);args.update(updates)
        return candidate.propose(**args)
    rejects={
        "boolean-intervals":lambda:replace(base,intervals=True),
        "inconsistent-intervals":lambda:replace(base,intervals=8),
        "gene-slots":lambda:replace(base,gene=gene(slots=9)),
        "gene-step":lambda:replace(base,gene=gene(step=Fraction(1,15))),
        "alpha-coefficient":lambda:replace(base,alpha_squared=base.alpha_squared+1),
        "lipschitz-coefficient":lambda:replace(base,lipschitz=2),
        "window-coefficient":lambda:replace(base,window=1),
        "coherent-nonminimum":lambda:replace(base,intervals=8,gene=gene(slots=9,step=Fraction(1,16))),
        "lower-excludes-choice":lambda:replace(base,lower=8),
        "upper-exceeds-profile":lambda:replace(base,upper=33),
        "unknown-profile":lambda:replace(base,profile="unknown"),
        "nonstring-profile":lambda:replace(base,profile=True),
        "noncanonical-contract":lambda:replace(base,task_contract="F"*64),
        "nongene":lambda:replace(base,gene={}),
        "float-beta":lambda:replace(base,beta=0.02),
        "select-numerator-overflow":lambda:candidate.select_intervals(Fraction(1<<4096),Fraction(1),1,32),
        "select-denominator-overflow":lambda:candidate.select_intervals(Fraction(1),Fraction(1,1<<4096),1,32),
        "object-numerator-overflow":lambda:replace(base,alpha_squared=Fraction(1<<4096)),
        "object-denominator-overflow":lambda:replace(base,beta=Fraction(1,1<<4096)),
        "derived-coefficient-overflow":lambda:factory(lipschitz=Fraction(1<<2048)),
        "negative-alpha":lambda:replace(base,alpha_squared=-1),
        "zero-window":lambda:replace(base,window=0),
        "boolean-upper":lambda:replace(base,upper=True),
        "changed-channel-coefficient":lambda:replace(base,gene=gene(channels=3)),
        "cpu-word-budget":lambda:replace(base,gene=gene(channels=1024),upper=64,profile="cpu-v1"),
        "hia-channel-budget":lambda:replace(base,gene=gene(channels=9)),
        "changed-beta-nonminimum":lambda:replace(base,beta=1),
    }
    if list(rejects)!=protocol["rejections"]:
        raise AssertionError("changed negative plan")
    rejected=[]
    for label,fn in rejects.items():
        try:fn()
        except ValueError:rejected.append(label)
        else:raise AssertionError(("missing rejection",label))
    boundary_a=candidate.select_intervals(Fraction(1<<4095),Fraction(0),1,2)
    boundary_b=candidate.select_intervals(Fraction(0),Fraction(1,1<<4095),1,2)
    if (boundary_a,boundary_b)!=(2,1):
        raise AssertionError("4096-bit boundary unexpectedly rejected")
    normalized=candidate.CapacityProposal(gene=gene(slots=2,step=Fraction(1,2)),
        intervals=1,alpha_squared=0,beta=1,window=Fraction(1,2),lipschitz=0,
        task_contract=base.task_contract,profile="hia-ingest-v1",lower=1,upper=32)
    if any(type(getattr(normalized,key)) is not Fraction for key in ("alpha_squared","beta","window","lipschitz")):
        raise AssertionError("canonical exact rational normalization")
    normalized.dumps()
    result=dict(schema="hepta.clock-memory-capacity-field-result.v2",status="passed",
        source_sha256=digest(source_bytes),protocol_sha256=digest(protocol_bytes),
        prior_archive_sha256=digest(archive_bytes),prior_member_count=len(original),
        selection_regressions=selections,prior_objective_intervals_reused=4803,
        new_objective_reference_intervals=0,proposals=proposals,
        direct_constructor_roundtrips=4,replace_roundtrips=4,
        rational_bit_boundary_accepts=[boundary_a,boundary_b],
        integer_normalization_accepts=1,rejections=rejected,
        old_interface_defect_preserved_in_v1=True,
        new_model_ingests=0,new_model_forward_calls=0,new_native_calls=0,
        new_natural_observations=0,new_gpu_calls=0,production_adoption=False)
    (root/"RESULT.json").write_bytes(canonical(result))
    print(json.dumps(dict(status="passed",selection_conditions=len(selections),
        prior_objectives_reused=4803,new_objective_references=0,genes=len(proposals),
        direct_constructor_roundtrips=4,replace_roundtrips=4,rejects=len(rejected),
        bit_boundary_accepts=2,normalization_accepts=1,model_forward=0,native=0)),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    parser.add_argument("--protocol",required=True)
    parser.add_argument("--prior-evidence",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    main(args.source,args.protocol,args.prior_evidence,args.output)

