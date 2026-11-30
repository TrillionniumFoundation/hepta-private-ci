"""Manufactured full-size inputs; no private data, OS entropy or scientific calls."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import cloud_assembly as A

HERE=Path(__file__).resolve().parent


def fixture():
    entropy=b"".join(i.to_bytes(32,"little") for i in range(1,2049))
    history=A.canonical(sorted("f"*48+format(i,"016x") for i in range(4276)))+b"\n"
    parents={11:bytes(172526),23:bytes(172558)}
    headraw=b"".join(bytes([i])*1568 for i in range(6));layout=[];records={};cases={}
    for i,(fit,arm) in enumerate((f,a) for f in (11,23) for a in A.ARMS):
        raw=headraw[i*1568:(i+1)*1568];layout.append(dict(fit=fit,arm=arm,offset=i*1568,**A.pin(raw)))
        records.setdefault(str(fit),{})[arm]=dict(head_sha256=A.digest(raw),model_sha256=A.digest(parents[fit]))
    for fit in (11,23):
        cases[str(fit)]={"parent":A.pin(parents[fit]),"parent_head_sha256":records[str(fit)]["KEEP"]["head_sha256"],
            **{a:dict(bytes=1568,sha256=records[str(fit)][a]["head_sha256"]) for a in A.ARMS[1:]}}
    c=dict(schema="hepta-fixed-upper-owned-cohort-seal-v1",entropy_draws=0,
        expected_pin_sources_authenticated=True,original_cost_records_authenticated=True,
        complete_history=A.pin(history),schedule_fields=["x"],complete_heads=A.pin(headraw),
        head_layout=layout,pure_cohort=dict(parents=records))
    cohort=A.canonical(c)+b"\n"
    source={"cloud_entry.py":b"raise RuntimeError('manufactured source is never executed')\n",
            "padding.txt":b"x"*190000}
    p=dict(status="FROZEN_FOR_ONE_STUDY",cohort=dict(sha256=A.digest(cohort),history_sha256=A.digest(history)),
        resource_admission=dict(sha256="e"*64),schedule_fields=["x"],cases=cases,
        files={name:A.pin(raw) for name,raw in source.items()})
    protocol=A.canonical(p)+b"\n";source["CLOUD_PROTOCOL.json"]=protocol
    bundle=A.canonical({"files":[dict(path=name,content=raw.decode(),**A.pin(raw)) for name,raw in sorted(source.items())]})+b"\n"
    location=dict(commit="a"*40,path="qualification/wsp_renewal_upper_cloud_20261130/SOURCE_BUNDLE.json",**A.pin(bundle))
    rows=[]
    for ordinal in range(2048):
        fit,domain=A.STRATA[ordinal//512];public=dict(x=ordinal)
        rows.append(dict(ordinal=ordinal,fit=fit,domain=domain,index=ordinal%512,seed_offset=ordinal*32,
            seed_sha256=A.digest(entropy[ordinal*32:(ordinal+1)*32]),public=public,
            fingerprint=A.digest(A.canonical(public)),status="FRESHNESS_CONDITIONAL_ON_SUPPLIED_HISTORY"))
    table=dict(schema="hepta-fixed-upper-all-schedules-v1",namespace="hepta-fixed-b-upper-fresh-20261129-v1",
        cohort_sha256=A.digest(cohort),history_sha256=A.digest(history),history_count=4276,
        entropy_sha256=A.digest(entropy),entropy_bytes=65536,schedule_fields=["x"],
        strata=[dict(fit=f,domain=d,n=512) for f,d in A.STRATA],cases=rows)
    worlds=A.canonical(table)+b"\n";parts=[]
    for i,(fit,domain) in enumerate(A.STRATA):
        raw=A.canonical(rows[i*512:(i+1)*512])+b"\n";block=entropy[i*16384:(i+1)*16384]
        parts.append(dict(fit=fit,domain=domain,n=512,seed_table_bytes=16384,seed_table_sha256=A.digest(block),
                          schedule_rows_bytes=len(raw),schedule_rows_sha256=A.digest(raw)))
    draw=A.canonical(dict(schema="hepta-fixed-upper-owned-draw-seal-v1",all_schedules_durably_sealed=True,
        entropy_draws=1,graph_builds=0,model_forwards=0,controller_request_sha256="1"*64,protocol_sha256="2"*64,
        scientific_protocol_sha256=A.digest(protocol),cohort_sha256=A.digest(cohort),history_sha256=A.digest(history),
        entropy=A.pin(entropy),worlds=A.pin(worlds),partitions=parts))+b"\n"
    originals=dict(protocol=protocol,cohort=cohort,history=history,draw=draw,worlds=worlds,entropy=entropy)
    expected=dict(pins={name:A.pin(raw) for name,raw in originals.items()},controller_request_sha256="1"*64,
        draw_protocol_sha256="2"*64,cohort_owner_final_sha256="3"*64,draw_owner_final_sha256="4"*64,
        bootstrap_sha256=A.digest((HERE/"cloud_bootstrap.py").read_bytes()))
    return dict(protocol_raw=protocol,cohort_raw=cohort,history_raw=history,draw_raw=draw,worlds_raw=worlds,
        entropy=entropy,heads_raw=headraw,parents=parents,bundle_raw=bundle,bundle_location=location,expected=expected)


class AssemblyControls(unittest.TestCase):
    def test_complete2048_binding_four_whole_code_sizes_and_no_execution(self):
        args=fixture();work={};report,codes=A.assemble(**args,work=work)
        self.assertEqual(set(codes),{"0","1","2","3"});self.assertEqual(work["families_completed"],1)
        self.assertEqual(work["sealed_rows_checked"],2048)
        self.assertFalse(report["source_provider_and_owner_authority_authenticated"])
        for ordinal,job in enumerate(report["jobs"]):
            self.assertLessEqual(job["code"]["bytes"],262144)
            tree=ast.parse(codes[str(ordinal)])
            assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="P" for t in n.targets))
            payload=json.loads(ast.literal_eval(assignment.value.args[0]))
            self.assertEqual(payload["partition"],A.decode(args["draw_raw"])["partitions"][ordinal])
            self.assertEqual(payload["worlds_sha256"],A.digest(args["worlds_raw"]))
            self.assertEqual(payload["controller_seal_sha256"],A.digest(args["draw_raw"]))
            self.assertEqual(set(payload["blobs"]),{"parent.json.gz","direct_head.f64","bp_head.f64","seeds.bin"})
        print("MANUFACTURED_COMPLETE_CODE_SIZES="+json.dumps([j["code"]["bytes"] for j in report["jobs"]]))

    def test_global_draw_partition_and_owner_mismatch_refuse(self):
        for field in ("worlds","partition","controller"):
            args=fixture()
            if field=="worlds":args["worlds_raw"]+=b" "
            if field=="partition":
                d=A.decode(args["draw_raw"]);d["partitions"][1]["seed_table_sha256"]="5"*64
                args["draw_raw"]=A.canonical(d);args["expected"]["pins"]["draw"]=A.pin(args["draw_raw"])
            if field=="controller":args["expected"]["controller_request_sha256"]="5"*64
            with self.subTest(field=field),self.assertRaises(ValueError):A.assemble(**args,work={})

    def test_whole_head_parent_source_and_family_mismatch_refuse(self):
        for field in ("head","parent","source","family"):
            args=fixture()
            if field=="head":args["heads_raw"]=b"x"+args["heads_raw"][1:]
            if field=="parent":args["parents"][11]=b"x"+args["parents"][11][1:]
            if field=="source":
                b=A.decode(args["bundle_raw"]);b["files"].pop();args["bundle_raw"]=A.canonical(b)
                args["bundle_location"].update(A.pin(args["bundle_raw"]))
            if field=="family":args["parents"].pop(23)
            with self.subTest(field=field),self.assertRaises(ValueError):A.assemble(**args,work={})

    def test_bootstrap_capacity_and_budget_failures_never_return_a_partial_family(self):
        args=fixture();args["expected"]["bootstrap_sha256"]="f"*64
        with self.assertRaises(ValueError):A.assemble(**args,work={})
        work={}
        with mock.patch.object(A,"CODE_CAP",100),self.assertRaises(ValueError):A.assemble(**fixture(),work=work)
        self.assertNotIn("families_completed",work)
        def budget():raise TimeoutError("manufactured budget")
        work={}
        with self.assertRaises(TimeoutError):A.assemble(**fixture(),work=work,budget=budget)
        self.assertEqual(work,{"families_attempted":1})

    def test_draft_bootstrap_records_setup_failure_without_inputs_or_network(self):
        code=(HERE/"cloud_bootstrap.py").read_text().replace("__PAYLOAD__",repr('{"status":"DRAFT"}'))
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"draft.py";p.write_text(code)
            result=subprocess.run([sys.executable,"-B",str(p)],cwd=directory,capture_output=True,timeout=10)
            self.assertNotEqual(result.returncode,0);self.assertFalse((Path(directory)/"inputs").exists())
            line=next(v for v in result.stderr.decode().splitlines() if v.startswith('{"bootstrap_exit_observed"'))
            receipt=json.loads(line);self.assertTrue(receipt["bootstrap_exit_observed"])
            self.assertGreaterEqual(receipt["cpu_seconds"],0);self.assertIn("study remains DRAFT",receipt["error"])
