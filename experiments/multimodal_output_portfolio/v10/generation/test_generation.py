"""Offline tests for the archived controller, decisions, delivered files and downstream speech checks."""
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import json,hashlib,wave
from request import ROOT,restore,read_packet,infer,observation,TE,np,Image
from final_media import requests,items
from end_to_end import compare,score,load
from review import evaluate,tokens
from language import parse
from deliver import cases
from sensors import TR,COUNT
from replay import selected
from spelling import PICKS,posterior,sketch
from native import source,quant
import verify


class Generation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=restore(ROOT/"controller.npz")

    def test_sources(self):
        self.assertEqual(len(set(map(tuple,TR)) & set(map(tuple,TE))),0)
        self.assertEqual(len(TE),64)
        self.assertEqual(len(TR),192)
        self.assertTrue(np.all(TE.sum(1)%4==0))
        for bank in (cases,selected,items):
            rows=list(bank())
            self.assertEqual(len(rows),64)
            for j,(i,key,s) in enumerate(rows):
                self.assertEqual(i,j)
                self.assertEqual(parse(s),list(key))

    def test_serial_decisions(self):
        h=hashlib.sha256()
        for k,(y,r) in enumerate(zip(TE,requests(),strict=True)):
            raw=observation(y,40000000+k)
            for t in raw:
                h.update(t.encode() if isinstance(t,str) else t.tobytes())
            self.assertEqual(r["input_sha_chain"],h.hexdigest())
            out=infer(raw,self.cfg)
            self.assertEqual(out["reads"],r["reads"])
            self.assertEqual(len(set(out["reads"])),2)
            self.assertEqual(out["inferred"],r["inferred"])
            self.assertEqual(r["requested"],list(y))

    def test_stratified(self):
        from stratified import data,items as last
        model=restore(ROOT/"stratified.npz")
        control=load("stratified_native")
        for split in ("test","shift"):
            self.assertEqual(load("spelling_results")[split]["stratified"]["sha"],control[split])
        for i,entry in enumerate(data()):
            pred=infer(observation(TE[i],40000000+i),model)
            self.assertEqual(pred["inferred"],entry["inferred"])
            self.assertEqual(pred["reads"],entry["reads"])
        result=score(data(),last(),load("stratified_checked"),load("stratified_asr"))
        self.assertEqual(result,load("stratified_scores"))
        self.assertEqual(result["totals"],[64,63,59,58])

    def test_charge(self):
        from request import encode,extract
        for k in (0,3,6,23,47):
            raw=observation(TE[k],40000000+k)
            with patch("request.encode",wraps=encode) as a,patch("request.extract",wraps=extract) as b:
                p=infer(raw,self.cfg)
                self.assertEqual(a.call_count+b.call_count,2)
                self.assertEqual(b.call_count,int(1 in p["reads"]))
                self.assertEqual([r.args[1] for r in a.call_args_list],[j for j in p["reads"] if j!=1])

    def test_raw_input(self):
        r=observation(TE[47],40000047)
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            (d/"count.txt").write_text(r[0])
            with wave.open(str(d/"color.wav"),"wb") as f:
                f.setparams((1,2,16000,8192,"NONE","NONE"))
                f.writeframes(r[1].tobytes())
            Image.fromarray(r[2]).save(d/"shape.png")
            np.save(d/"motion.npy",r[3])
            loaded=read_packet(d)
            for x,y in zip(r,loaded,strict=True):
                np.testing.assert_array_equal(x,y)
            (d/"count.txt").write_text("one")
            with self.assertRaises(ValueError):
                read_packet(d)

    def test_speech(self):
        self.assertEqual(tokens("3 gold stars, left!"),["three","gold","stars","left"])
        self.assertEqual(evaluate(),load("review_results"))
        self.assertEqual(compare(),load("end_to_end"))
        result=score(requests(),items(),load("last_checked"),load("last_asr"))
        self.assertEqual(result,load("last_scores"))
        self.assertEqual(result["totals"],[64,63,55,54])

    def test_native(self):
        self.assertEqual(source(),(ROOT/"dot6.hia").read_bytes())
        self.assertRaises(ValueError,quant,np.array([1.e25]))
        for label,filename in [("native","sampling_results"),("deployment","acoustic_results")]:
            data=load(label)
            self.assertEqual(data["machine"],8320)
            for key in ("test","shift"):
                ref=load(filename)
                digest=ref[key+"_live_sha"] if label=="native" else ref[key]["sha256"]
                self.assertEqual(data[key]["sha256"],digest)
        self.assertLessEqual(load("deployment")["dot6"]["switches"],load("deployment")["dot6"]["near_tie"])

    def test_bound_guard(self):
        raw=observation(TE[23],40000023)
        def almost_tie(x,m,exclude,dot,pick,measure):
            measure["near_tie"]+=1
            return -1
        with patch("request.decide",side_effect=almost_tie):
            actual=infer(raw,self.cfg,(None,None,dict(near_tie=0)))
        self.assertEqual(actual["reads"],infer(raw,self.cfg)["reads"])

    def test_spell(self):
        self.assertEqual(PICKS,[1,6,11,2,7])
        for j,name in enumerate(COUNT):
            x=" ".join(["".join(name)]*3)
            self.assertEqual(sketch(x).argmax(),j)
            self.assertEqual(posterior(x).argmax(),j)
            self.assertAlmostEqual(posterior(x).sum(),1.)

    def test_media(self):
        folder=ROOT/"example"
        record=json.loads((folder/"receipt.json").read_text())
        for key,sha in record["render"][3].items():
            self.assertEqual(hashlib.sha256((folder/key).read_bytes()).hexdigest(),sha)
        self.assertEqual(hashlib.sha256((ROOT/"controller.npz").read_bytes()).hexdigest(),record["weights_sha256"])
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"47"
            path.symlink_to(folder,target_is_directory=True)
            result=verify.audit(path)
        self.assertTrue(result["valid"])
        self.assertEqual(result["decoded"],[2,3,3,0])
        self.assertEqual(result["decoded"],requests()[47]["requested"])


if __name__=="__main__":
    unittest.main()
