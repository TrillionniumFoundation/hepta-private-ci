import ast
import base64
import io
import json
import unittest
import zipfile
import inline_capacity as c
import grouping as g


def payload(code):
    node=next(n for n in ast.parse(code).body if isinstance(n,ast.Assign)
              and any(isinstance(t,ast.Name) and t.id=="P" for t in n.targets))
    return json.loads(ast.literal_eval(node.value.args[0]))


class Capacity(unittest.TestCase):
    def make(self,fit=23,domain="OOD",extra=None):
        m=c.synthetic_metadata(fit,domain)
        if extra:m.update(extra)
        return c.assemble(m,bytes(c.PARENT_SIZES[fit]),bytes(c.HEAD_BYTES),
                          bytes(c.HEAD_BYTES),bytes(c.SEED_BYTES))

    def test_all_four_complete_templates(self):
        cases=c.measure()
        self.assertEqual([(r["fit"],r["domain"]) for r in cases],
                         [(11,"IID"),(11,"OOD"),(23,"IID"),(23,"OOD")])
        self.assertTrue(all(0<r["remaining_bytes"]<2048 for r in cases))
        for row in cases:
            self.assertEqual(len(self.make(row["fit"],row["domain"])),row["complete_code_bytes"])

    def test_complete_files_and_independent_seed_slots(self):
        p=payload(self.make())
        self.assertEqual([len(base64.b64decode(p["blobs"][n]["base64"],validate=True))
                          for n in ("parent.json.gz","direct_head.f64","bp_head.f64","seeds.bin")],
                         [172558,1568,1568,16384])
        self.assertEqual(p["first_global_world"],1536)
        self.assertEqual(p["status"],"DRAFT_NOT_EXECUTABLE_CAPACITY_ONLY")
        self.assertEqual(c.SEED_BYTES,512*32)

    def test_code_overflow_refused_before_submission(self):
        with self.assertRaises(ValueError):self.make(extra={"unbounded_note":"x"*4096})

    def test_capacity_builder_cannot_freeze_science(self):
        with self.assertRaises(ValueError):self.make(extra={"status":"FROZEN_FOR_ONE_STUDY"})

    def test_wrong_whole_file_not_sliced(self):
        m=c.synthetic_metadata(11,"IID")
        with self.assertRaises(ValueError):
            c.assemble(m,bytes(c.PARENT_SIZES[11]+1),bytes(c.HEAD_BYTES),
                       bytes(c.HEAD_BYTES),bytes(c.SEED_BYTES))

    def test_public_commit_is_full_identity(self):
        m=c.synthetic_metadata(11,"IID")
        m["source_bundle"]["commit"]="main"
        with self.assertRaises(ValueError):
            c.assemble(m,bytes(c.PARENT_SIZES[11]),bytes(c.HEAD_BYTES),
                       bytes(c.HEAD_BYTES),bytes(c.SEED_BYTES))


class Packing(unittest.TestCase):
    def test_exact_real_zip_header_arithmetic(self):
        sink=io.BytesIO()
        sizes=[0,3,127]
        with zipfile.ZipFile(sink,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for i,n in enumerate(sizes):
                zi=zipfile.ZipInfo(g.member_name(i),(1980,1,1,0,0,0))
                z.writestr(zi,bytes(n))
        self.assertEqual(len(sink.getvalue()),22+sum(g.member_bytes(i,n) for i,n in enumerate(sizes)))
        with zipfile.ZipFile(io.BytesIO(sink.getvalue())) as z:
            self.assertEqual([len(z.read(n)) for n in z.namelist()],sizes)

    def test_exact_boundary_includes_headers(self):
        n=(g.GROUP_LIMIT-22-2*(76+2*len(g.member_name(0))))//2
        self.assertLessEqual(n,g.WORLD_LIMIT)
        self.assertEqual(len(g.layout([n,n])["groups"]),1)
        self.assertEqual(len(g.layout([n,n+1])["groups"]),2)

    def test_whole_worlds_never_split(self):
        r=g.layout([g.WORLD_LIMIT]*13)
        self.assertEqual(r["groups"],[[i] for i in range(13)])
        self.assertEqual(sum(r["groups"],[]),list(range(13)))
        self.assertTrue(all(n<=g.GROUP_LIMIT for n in r["sizes"]))

    def test_retention_overflow_keeps_previous_prefix_contract(self):
        self.assertLess(g.layout([g.WORLD_LIMIT]*13)["all_declared_group_bytes"],g.GROUP_TOTAL_LIMIT)
        with self.assertRaises(ValueError):g.layout([g.WORLD_LIMIT]*14)

    def test_individual_world_limit_not_fragments(self):
        with self.assertRaises(ValueError):g.layout([g.WORLD_LIMIT+1])

    def test_all_512_records_and_32_artifacts(self):
        r=g.layout([4096]*512)
        self.assertEqual(sum(r["groups"],[]),list(range(512)))
        self.assertEqual(len(g.ARTIFACTS),len(set(g.ARTIFACTS)))
        self.assertEqual(len(g.ARTIFACTS),32)
        with self.assertRaises(ValueError):g.layout([1]*513)

    def test_transient_duplicate_is_not_collection_size(self):
        b=g.bounds()
        self.assertEqual(b["declared_retention_bytes"],488*g.MIB)
        self.assertEqual(b["named_data_peak_bytes"],552*g.MIB)
        self.assertEqual(b["whole_job_retained_bytes"],512*g.MIB)
        self.assertEqual(b["retention_plus_replacement_peak_bytes"],576*g.MIB)
        self.assertGreater(b["scientific_workspace_minimum_bytes"],b["named_data_peak_bytes"])
        self.assertLessEqual(b["conservative_nonempty_group_bound"],17)
        self.assertLess(b["declared_retention_bytes"],b["external_collect_limit_bytes"])


if __name__=="__main__":unittest.main()
