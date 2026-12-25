#!/usr/bin/env python3
"""Four-process neighboring-ring sufficient-statistics research prototype.

No central training server: each process generates local non-IID data, exchanges
blocks only with its two ring neighbors, and solves independently. The parent
only starts workers, receives final records, and audits their results afterward.

This is not a WAN, authenticated, private, Byzantine-safe, or production system.
Run with OPENBLAS_NUM_THREADS=1 python peer_stats_ring.py --seed 0
"""
import argparse
import copy
import hashlib
import json
import multiprocessing as mp
import os
import platform
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


N_PEERS = 4
DIM = 12
COUNTS = (48, 72, 96, 144)
CENTERS = (-2.0, -0.5, 0.75, 2.5)
LAM = 0.005
POISON_OWNER = 0
POISON_LABEL_SHIFT = 12.0
# Chosen before executing either candidate; no tuning on candidate results.
VALIDATION_MAX_MSE = 0.25
FEATURE_SCHEMA = {
    "version": "fixed12-v1", "inputs": ["s", "c"],
    "ordered_features": ["1", "s/3", "c/2", "(s/3)^2", "(c/2)^2",
                         "s*c/6", "tanh(.8*s+.4*c)", "tanh(-.3*s+.9*c)",
                         "sin(.7*s)", "cos(.6*c)", "sin(.4*s+.5*c)",
                         "tanh(1.2*s-.6*c)"],
    "numeric_dtype": "float64", "dimension": DIM,
}
OBJECTIVE = {"loss": "global_mean_squared_error", "ridge_lambda": LAM,
             "regularize_intercept": True, "regularizer": "squared_l2",
             "aggregation": "sum_raw_gram_cross_count", "output_dimension": 1}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


EXPECTED = {
    "protocol": "peer-stats-ring-research-v1", "epoch": 1,
    "base_model_sha256": digest({"feature_schema": FEATURE_SCHEMA,
                                  "initial_readout": [0.0]*DIM}),
    "feature_schema_sha256": digest(FEATURE_SCHEMA),
    "objective_sha256": digest(OBJECTIVE),
}


def features(x):
    s, c = x[:, 0], x[:, 1]
    return np.column_stack([np.ones(len(x)), s/3, c/2, (s/3)**2, (c/2)**2,
                            s*c/6, np.tanh(.8*s+.4*c), np.tanh(-.3*s+.9*c),
                            np.sin(.7*s), np.cos(.6*c), np.sin(.4*s+.5*c),
                            np.tanh(1.2*s-.6*c)])


def target(x):
    s, c = x[:, 0], x[:, 1]
    return (np.sin(1.2*s)+.45*c**2-.3*s*c
            +.16*np.maximum(s+.5*c,0)**2+.18*np.cos(1.7*c))


def local_data(owner, seed):
    # Each process owns its generation; no examples arrive from the parent.
    rng = np.random.default_rng(47000+seed*101+owner)
    n = COUNTS[owner]
    s = rng.normal(CENTERS[owner], .55, n)
    c = .25*s+rng.normal(0,.8,n)
    x = np.column_stack([s,c])
    return x, target(x)+rng.normal(0,.1,n)


def validation_data(seed):
    # Independent, noise-free synthetic evaluator. Every peer can reproduce it.
    # Its public reproducibility is NOT a defense against adaptive adversaries.
    rng = np.random.default_rng(890000+seed)
    xx=[]
    for center in CENTERS:
        s=rng.normal(center,.55,1000)
        c=.25*s+rng.normal(0,.8,len(s))
        xx.append(np.column_stack([s,c]))
    x=np.vstack(xx)
    return features(x), target(x)


def wrap(body):
    return canonical({"payload":body,"payload_sha256":digest(body)})


def make_local_packet(owner, seed, scenario):
    x,y=local_data(owner,seed)
    phi=features(x)
    if scenario=="poison" and owner==POISON_OWNER:
        # A coherent forged label set: G is unchanged PSD; b and y2 correspond
        # to shifted labels, so the full augmented moment matrix remains PSD.
        y=y+POISON_LABEL_SHIFT
    body={**EXPECTED,"owner":owner,"block_id":f"epoch/1/owner/{owner}",
          "n":len(y),"gram":(phi.T@phi).tolist(),
          "cross":(phi.T@y).tolist(),"label_square_sum":float(y@y)}
    return wrap(body)


class Reject(ValueError):
    pass


def unpack_and_accept(packet, accepted):
    try:
        env=json.loads(packet)
        body=env["payload"]
        got_hash=env["payload_sha256"]
        expected_hash=digest(body)
    except Exception as exc:
        raise Reject("malformed_packet") from exc
    if got_hash != expected_hash:
        raise Reject("payload_hash_mismatch")
    for key,val in EXPECTED.items():
        if body.get(key)!=val:
            raise Reject("binding_mismatch:"+key)
    owner=body.get("owner")
    if type(owner) is not int or not 0<=owner<N_PEERS:
        raise Reject("invalid_owner")
    block_id=f"epoch/{EXPECTED['epoch']}/owner/{owner}"
    if body.get("block_id")!=block_id:
        raise Reject("block_id_mismatch")
    if owner in accepted:
        if accepted[owner]["payload_sha256"]==got_hash:
            raise Reject("duplicate_block")
        raise Reject("conflicting_block")
    n=body.get("n")
    if type(n) is not int or not 1<=n<=1000000:
        raise Reject("invalid_sample_count")
    try:
        g=np.asarray(body["gram"],dtype=float)
        b=np.asarray(body["cross"],dtype=float)
        y2=float(body["label_square_sum"])
    except Exception as exc:
        raise Reject("malformed_statistics") from exc
    if g.shape!=(DIM,DIM) or b.shape!=(DIM,):
        raise Reject("statistics_shape_mismatch")
    if not (np.isfinite(g).all() and np.isfinite(b).all() and np.isfinite(y2)):
        raise Reject("nonfinite_statistics")
    tol=1e-9*max(1.0,float(np.linalg.norm(g,2)),abs(y2))
    if not np.allclose(g,g.T,atol=tol,rtol=1e-10):
        raise Reject("nonsymmetric_gram")
    if np.linalg.eigvalsh(g).min() < -tol:
        raise Reject("non_psd_gram")
    joint=np.block([[g,b[:,None]],[b[None,:],np.array([[y2]])]])
    if np.linalg.eigvalsh(joint).min() < -tol:
        raise Reject("inconsistent_augmented_moments")
    accepted[owner]={"payload":body,"payload_sha256":got_hash}
    return owner


def finalize(accepted):
    missing=sorted(set(range(N_PEERS))-set(accepted))
    if missing:
        raise Reject("incomplete_epoch:"+",".join(map(str,missing)))
    # Same order at every node: numerical addition order does not depend on
    # message arrival order. All raw cross terms are retained.
    g=np.zeros((DIM,DIM));b=np.zeros(DIM);n=0
    for owner in range(N_PEERS):
        body=accepted[owner]["payload"]
        g+=np.asarray(body["gram"])
        b+=np.asarray(body["cross"])
        n+=body["n"]
    w=np.linalg.solve(g+n*LAM*np.eye(DIM),b)
    return w,g,b,n


def rejection_checks(packet):
    own={}
    unpack_and_accept(packet,own)
    original=json.loads(packet)
    tests={}

    def attempt(name,pkt,registry,expected_prefix):
        try:
            unpack_and_accept(pkt,dict(registry))
            result="ACCEPTED_UNEXPECTEDLY"
        except Reject as exc:
            result=str(exc)
        if not result.startswith(expected_prefix):
            raise AssertionError((name,result,expected_prefix))
        tests[name]=result

    attempt("duplicate",packet,own,"duplicate_block")
    changed=copy.deepcopy(original["payload"])
    changed["cross"][0]+=1.
    attempt("conflicting_same_id",wrap(changed),own,"conflicting_block")
    for name,field,newval in [
        ("stale_epoch","epoch",0),
        ("wrong_base","base_model_sha256","0"*64),
        ("wrong_feature_schema","feature_schema_sha256","1"*64),
        ("wrong_objective","objective_sha256","2"*64),
        ("wrong_block_id","block_id","epoch/1/owner/999"),
    ]:
        altered=copy.deepcopy(original["payload"]);altered[field]=newval
        prefix="block_id_mismatch" if field=="block_id" else "binding_mismatch:"+field
        attempt(name,wrap(altered),{},prefix)
    corrupted=copy.deepcopy(original)
    corrupted["payload"]["cross"][0]+=1.
    attempt("corrupted_hash",canonical(corrupted),{},"payload_hash_mismatch")
    try:
        finalize(own)
    except Reject as exc:
        tests["incomplete_epoch"]=str(exc)
    else:
        raise AssertionError("incomplete epoch was accepted")
    return tests


def worker(owner,seed,scenario,incoming,outgoing,results):
    began=time.perf_counter()
    try:
        packet=make_local_packet(owner,seed,scenario)
        local_hash=json.loads(packet)["payload_sha256"]
        guard_tests=rejection_checks(packet)
        accepted={}
        unpack_and_accept(packet,accepted)
        sent_bytes=received_bytes=0
        incoming_owners=[]
        for round_index in range(N_PEERS-1):
            # Breaking the cycle's send-first symmetry avoids pipe-capacity
            # deadlocks; packets can exceed an OS pipe buffer.
            if owner==0:
                received=incoming.recv_bytes()
                outgoing.send_bytes(packet)
            else:
                outgoing.send_bytes(packet)
                received=incoming.recv_bytes()
            sent_bytes+=len(packet);received_bytes+=len(received)
            incoming_owners.append(unpack_and_accept(received,accepted))
            packet=received
        w,g,b,n=finalize(accepted)
        vphi,vy=validation_data(seed)
        loss=float(np.mean((vphi@w-vy)**2))
        # Explicitly discard all cross terms only as an ablation; this is no
        # longer the shared ridge objective's exact solution.
        diagonal_w=b/(np.diag(g)+n*LAM)
        diagonal_loss=float(np.mean((vphi@diagonal_w-vy)**2))
        results.send({
            "owner":owner,"pid":os.getpid(),"parent_pid":os.getppid(),
            "scenario":scenario,"rounds":N_PEERS-1,
            "incoming_owner_order":incoming_owners,
            "accepted_owners":sorted(accepted),"sum_owner_order":list(range(N_PEERS)),
            "sent_payload_bytes":sent_bytes,"received_payload_bytes":received_bytes,
            "transport_messages_sent":N_PEERS-1,"transport_messages_received":N_PEERS-1,
            "transport_framing_bytes_not_counted":True,
            "local_sample_count":COUNTS[owner],"global_sample_count":n,
            "local_block_sha256":local_hash,
            "accepted_block_hashes":{str(k):accepted[k]["payload_sha256"] for k in sorted(accepted)},
            "readout":w.tolist(),"validation_mse":loss,
            "candidate_gate_accepted":loss<=VALIDATION_MAX_MSE,
            "diagonal_cross_terms_dropped_validation_mse":diagonal_loss,
            "diagonal_readout_distance":float(np.linalg.norm(w-diagonal_w)),
            "rejection_checks":guard_tests,
            "elapsed_worker_seconds":time.perf_counter()-began,
            "training_data_received_from_parent":False,
            "intermediate_statistics_sent_to_parent":False,
        })
    except Exception:
        results.send({"owner":owner,"pid":os.getpid(),"error":traceback.format_exc()})
    finally:
        incoming.close();outgoing.close();results.close()


def run_ring(seed,scenario):
    ctx=mp.get_context("spawn")
    incoming=[None]*N_PEERS;outgoing=[None]*N_PEERS
    for owner in range(N_PEERS):
        rx,tx=ctx.Pipe(duplex=False)
        incoming[(owner+1)%N_PEERS]=rx;outgoing[owner]=tx
    result_readers=[];result_writers=[];processes=[]
    start=time.perf_counter()
    for owner in range(N_PEERS):
        rx,tx=ctx.Pipe(duplex=False)
        result_readers.append(rx);result_writers.append(tx)
        proc=ctx.Process(target=worker,args=(owner,seed,scenario,incoming[owner],outgoing[owner],tx))
        proc.start();processes.append(proc)
    for conn in incoming+outgoing+result_writers:
        conn.close()
    records=[]
    try:
        for conn in result_readers:
            if not conn.poll(8.):
                raise RuntimeError("ring worker timed out")
            record=conn.recv()
            if "error" in record:
                raise RuntimeError(record["error"])
            records.append(record)
        for proc in processes:
            proc.join(timeout=2.)
            if proc.exitcode!=0:
                raise RuntimeError(f"worker exit code {proc.exitcode}")
    finally:
        for conn in result_readers:
            conn.close()
        for proc in processes:
            if proc.is_alive():
                proc.terminate();proc.join()
    records.sort(key=lambda r:r["owner"])
    pids=[r["pid"] for r in records]
    assert len(set(pids))==N_PEERS
    assert os.getpid() not in pids
    weights=np.asarray([r["readout"] for r in records])
    max_peer_diff=float(np.max(np.abs(weights-weights[0])))
    assert max_peer_diff<1e-12
    assert all(r["accepted_owners"]==list(range(N_PEERS)) for r in records)
    assert sum(r["sent_payload_bytes"] for r in records)==sum(r["received_payload_bytes"] for r in records)

    # Post-run audit only: independently regenerate the same examples and solve
    # an augmented least-squares reference. This model is never sent to peers.
    phis=[];ys=[]
    for owner in range(N_PEERS):
        xx,yy=local_data(owner,seed)
        if scenario=="poison" and owner==POISON_OWNER:
            yy=yy+POISON_LABEL_SHIFT
        phis.append(features(xx));ys.append(yy)
    phi=np.vstack(phis);y=np.concatenate(ys);n=len(y)
    augmented=np.vstack([phi,np.sqrt(n*LAM)*np.eye(DIM)])
    augmented_y=np.concatenate([y,np.zeros(DIM)])
    reference=np.linalg.lstsq(augmented,augmented_y,rcond=None)[0]
    central_diff=float(np.max(np.abs(weights[0]-reference)))
    assert central_diff<1e-10
    return {
        "scenario":scenario,"seed":seed,"started_processes":N_PEERS,
        "unique_worker_pids":pids,"parent_pid":os.getpid(),
        "multiprocessing_start_method":"spawn","neighbor_topology":[[i,(i+1)%N_PEERS] for i in range(N_PEERS)],
        "neighbor_rounds_per_peer":N_PEERS-1,"total_ring_messages":N_PEERS*(N_PEERS-1),
        "total_application_payload_bytes":sum(r["sent_payload_bytes"] for r in records),
        "peer_readouts_max_absolute_difference":max_peer_diff,
        "central_augmented_svd_max_weight_difference":central_diff,
        "validation_mse":records[0]["validation_mse"],
        "candidate_gate_accepted":records[0]["candidate_gate_accepted"],
        "diagonal_cross_terms_dropped_validation_mse":records[0]["diagonal_cross_terms_dropped_validation_mse"],
        "all_packet_guards_passed":True,
        "wall_seconds_including_spawn_and_postrun_audit":time.perf_counter()-start,
        "workers":records,
    }


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--seed",type=int,default=0)
    parser.add_argument("--output",type=Path,default=Path(__file__).with_name("peer_stats_results.json"))
    args=parser.parse_args()
    start=time.perf_counter()
    begun=datetime.now(timezone.utc).isoformat()
    clean=run_ring(args.seed,"clean")
    poison=run_ring(args.seed,"poison")
    assert clean["candidate_gate_accepted"],"predeclared clean validation gate failed"
    assert not poison["candidate_gate_accepted"],"this poisoning example escaped the gate"
    assert poison["validation_mse"]>clean["validation_mse"]
    assert clean["diagonal_cross_terms_dropped_validation_mse"]>clean["validation_mse"]
    result={
        "scope":"Local four-process neighbor-ring research prototype; no central training server, but no WAN, privacy, authentication, or Byzantine safety.",
        "metadata":{"started_utc":begun,"ended_utc":datetime.now(timezone.utc).isoformat(),
                    "wall_seconds":time.perf_counter()-start,"python":sys.version,"numpy":np.__version__,
                    "platform":platform.platform(),"script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "thread_env":{k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}},
        "binding_contract":EXPECTED,"feature_schema":FEATURE_SCHEMA,"objective":OBJECTIVE,
        "candidate_gate":{"predeclared_maximum_mse":VALIDATION_MAX_MSE,
                          "independent_samples":4000,"public_reproducible_synthetic_labels":True,
                          "not_a_byzantine_security_guarantee":True},
        "clean":clean,"poison":poison,
        "poison_construction":{"owner":POISON_OWNER,"label_shift":POISON_LABEL_SHIFT,
                               "gram_unchanged_psd":True,"augmented_moments_also_psd":True,
                               "envelope_hash_recomputed_correctly":True,
                               "metadata_matches_honest_contract":True,
                               "algebraic_checks_establish_label_truth":False},
        "conclusions":[
            "Four independent processes reproduce the common frozen-feature ridge solution using only neighbor training-statistic exchanges.",
            "Fixed owner-order summation makes peer outputs identical in this local run.",
            "Missing cross terms destroy exact equivalence even though diagonal Gram entries are nonnegative.",
            "Valid hashes, metadata, Gram PSD, and even augmented-moment PSD do not establish that a client used truthful labels.",
            "An independent holdout rejects this specific poisoned candidate; an adaptive attack, data poisoning, collusion, or WAN failure is not solved.",
            "The parent computes its centralized SVD reference only after workers finish and does not provide training data, aggregate statistics, or weights to workers."
        ],
        "open_limitations":["No process crashes or message-loss recovery protocol.",
                            "No cryptographic peer authentication or trusted data provenance.",
                            "No secure aggregation, differential privacy, or leakage guarantee.",
                            "A publicly known holdout can be targeted; this gate is only a diagnostic.",
                            "No large model, evolving nonlinear feature basis, real device, WAN, or blockchain integration.",
                            "Traffic counts exclude OS framing and setup; all pipes run on one host."]}
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(args.output),"metadata":result["metadata"],
                      "clean":{k:v for k,v in clean.items() if k!="workers"},
                      "poison":{k:v for k,v in poison.items() if k!="workers"}},indent=2))


if __name__=="__main__":
    main()
