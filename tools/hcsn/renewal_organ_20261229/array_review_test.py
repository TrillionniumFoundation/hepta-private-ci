"""Offline checks for array_review.py. All fixtures are constructed in memory."""
from io import BytesIO
import unittest
import zipfile
import numpy as np
import array_review as ar


def numeric(v):
    out=BytesIO()
    np.save(out,v,allow_pickle=False)
    return out.getvalue()


def header(shape,descr):
    buf=BytesIO()
    np.lib.format.write_array_header_1_0(buf,dict(shape=shape,fortran_order=False,descr=descr))
    return buf.getvalue()


def archive(name,body):
    buf=BytesIO()
    with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_STORED) as z:
        z.writestr(name,body)
    return buf.getvalue()


class Review(unittest.TestCase):
    def test_object_header_only(self):
        self.assertEqual(ar.load_npy(header((1,),"|O")),(None,"object_not_loaded"))

    def test_text_does_not_load(self):
        self.assertEqual(ar.load_npy(numeric(np.array(["a"]))),(None,"nonnumeric_not_loaded"))

    def test_shape_cap_before_allocation(self):
        with self.assertRaisesRegex(ValueError,"cap"):
            ar.load_npy(header((ar.LIMIT["elements"]+1,),"<f4"))

    def test_numeric_extent(self):
        raw=numeric(np.arange(5,dtype="<f4"))
        for changed in (raw[:-1],raw+b"x"):
            with self.assertRaisesRegex(ValueError,"payload"):
                ar.load_npy(changed)

    def test_byte_order_and_layout(self):
        x=np.arange(16,dtype="<f4").reshape(4,4)
        y=np.asfortranarray(x.astype(">f4"))
        self.assertEqual(ar.analyze(x)[0],ar.analyze(y)[0])
        self.assertNotEqual(ar.analyze(x)[0],ar.analyze(x.reshape(-1))[0])

    def test_signed_zero_and_nonfinite(self):
        a=np.array([0.,-0.,np.nan,np.inf],dtype="<f8")
        row=ar.analyze(a)[1]
        self.assertEqual((row["zeros"],row["nonfinite"],row["distinct_words"]),(2,2,4))

    def test_crc_exclusion(self):
        raw=numeric(np.arange(7,dtype="<f4"))
        packed=archive("entry.npy",raw)
        damaged=packed.replace(raw,raw[:-1]+bytes([raw[-1]^1]))
        self.assertEqual(list(ar.members(damaged,".npz",[0])),[("entry.npy",None)])

    def test_expansion_cap(self):
        data=archive("entry.npy",numeric(np.zeros(1)))
        with self.assertRaisesRegex(ValueError,"global cap"):
            list(ar.members(data,".npz",[ar.LIMIT["expanded_unique"]]))

    def test_no_external_paths(self):
        with self.assertRaisesRegex(ValueError,"member path"):
            list(ar.members(archive("../entry.npy",numeric(np.zeros(1))),".npz",[0]))

    def test_numeric_rank_and_aligned_bias(self):
        w0=np.ones((4,64),dtype="<f4")
        w=w0.copy()
        w[2]+=1
        b0=np.zeros(4,dtype="<f4")
        b=b0.copy()
        b[2]=1
        arrays={"weight.npy":w,"old_weight.npy":w0,"bias.npy":b,"old_bias.npy":b0}
        self.assertEqual(ar.head_change(arrays)["delta_affine_rank_f64"],1)
        arrays["bias.npy"]=np.roll(b,1)
        self.assertEqual(ar.head_change(arrays)["delta_affine_rank_f64"],2)

    def test_protocol_manifest(self):
        self.assertEqual(len(ar.index()["files"]),202)


if __name__=="__main__":
    unittest.main()
