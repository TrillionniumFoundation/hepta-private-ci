"""No external data. Build small TensorFlow Example and Android forest messages."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

import android_control_records as reader


def integer(n):
    n &= (1 << 64)-1
    if n < 128:
        return bytes([n])
    return bytes([128 | (n & 127)]) + integer(n >> 7)


def field(k, value):
    if type(value) is int:
        return integer(k << 3) + integer(value)
    return integer((k << 3) | 2) + integer(len(value)) + value


def feature(name, values, numeric=False):
    data = field(1, b"".join(map(integer, values))) if numeric else b"".join(field(1, v) for v in values)
    return field(1, field(1, name.encode()) + field(2, field(3 if numeric else 1, data)))


def framed(payload):
    length = struct.pack("<Q", len(payload))
    return length + struct.pack("<I",reader.masked(length)) + payload + struct.pack("<I",reader.masked(payload))


def make_forest():
    def node(n, coords, visible, extra=b""):
        box = b"".join(field(i, v) for i,v in enumerate(coords,1))
        return field(1, field(1,n)+field(2,box)+field(23,visible)+extra)
    win0 = node(0,(-3,-7,450,300),1,field(3,b"Root")+field(25,integer(71)+integer(31)))
    win0 += node(71,(20,20,70,70),1,field(7,b"Visible")+field(14,1)+field(16,1)+field(24,b"omit"))
    win0 += node(31,(30,30,50,50),0,field(7,b"hidden"))
    win0 += node(5,(401,60,410,100),1,field(7,b"offscreen"))
    win1 = node(0,(2,10,200,50),1,field(25,99))
    win1 += node(99,(2,10,99,40),1,field(7,b"password")+field(20,1)+field(4,b"secret"))
    return field(1,field(11,win0))+field(1,field(11,win1))


def sample(n=2, pixels=400, action=b'{"action_type":"wait"}', instruction=b"inspect"):
    png = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II",pixels,250)
    values = [
        feature("episode_id", [456789], True),
        feature("goal", [b"not_for_model"]),
        feature("step_instructions", [instruction]*n),
        feature("screenshots", [png]*(n+1)),
        feature("screenshot_widths",[400]*(n+1),True),
        feature("screenshot_heights",[250]*(n+1),True),
        feature("accessibility_trees", [make_forest()]*n+[b"unused"]),
        feature("actions",[action]*n),
    ]
    return framed(field(1,b"".join(values)))


class Tests(unittest.TestCase):
    def setUp(self):
        reader._scan.cache_clear()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "raw.gz"

    def source(self, payload):
        self.path.write_bytes(gzip.compress(payload))
        return self.path

    def test_crc_and_protobuf(self):
        self.assertEqual(reader.crc32c(b"123456789"), 0xe3069283)
        with self.assertRaises(ValueError):
            list(reader.fields(b"\x0a\x02A"))
        with self.assertRaises(ValueError):
            reader.varint(b"\xff"*10,0)

    def test_single_step_visibility_and_alignment(self):
        p = self.source(sample(2, instruction=b"one")+sample(1,instruction=b"two"))
        obs = list(reader.observations(p))
        self.assertEqual([row["instruction"] for row in obs], ["one","one","two"])
        self.assertEqual(list(reader.task_lengths(p)), [2,1])
        self.assertEqual(set(obs[0]), {"instruction","width","height","nodes"})
        nodes = obs[0]["nodes"]
        self.assertEqual(len(nodes),4)
        self.assertEqual(nodes[0]["bounds"],[0,0,400,250])
        self.assertEqual(nodes[0]["children"],[1])
        self.assertEqual(nodes[2]["children"],[3])
        self.assertEqual(nodes[1]["text"],"Visible")
        self.assertTrue(nodes[1]["clickable"] and nodes[1]["enabled"])
        self.assertEqual(nodes[-1]["text"],"")
        for hidden in ("offscreen","hidden","omit","secret","password","not_for_model","action_type","456789"):
            self.assertNotIn(hidden,json.dumps(obs))
        obs[0]["nodes"].clear()
        self.assertEqual(len(next(reader.observations(p))["nodes"]),4)
        self.assertEqual(reader._scan.cache_info().misses,1)

    def test_labels_are_opaque_to_preparation(self):
        p = self.source(sample(action=b"\xffnot-json"))
        self.assertEqual(len(list(reader.observations(p))),2)

    def test_seal_and_count(self):
        p = self.source(sample())
        pred = self.path.with_name("predictions")
        pred.write_bytes(b"[{}]")
        with self.assertRaisesRegex(ValueError,"prediction count"):
            list(reader.references(p,pred,sha256(pred.read_bytes()).hexdigest()))
        pred.write_bytes(b"[{},{}]")
        seal = sha256(pred.read_bytes()).hexdigest()
        self.assertEqual(list(reader.references(p,pred,seal)),[{"action_type":"wait"}]*2)
        pred.write_bytes(b"[{},{}]\n")
        with self.assertRaisesRegex(ValueError,"unsealed"):
            list(reader.references(p,pred,seal))

    def test_complete_or_partial_crc_failure(self):
        for place in (0, 8, 20, -1):
            damaged = bytearray(sample())
            damaged[place] ^= 1
            p = self.source(damaged)
            with self.assertRaisesRegex(ValueError,"CRC32C"):
                list(reader.observations(p,allow_prefix=True))

    def test_prefix_control(self):
        z = zlib.compressobj(wbits=31)
        chunk = z.compress(sample(1)+sample(2)[:100]) + z.flush(zlib.Z_SYNC_FLUSH)
        self.path.write_bytes(chunk)
        stats = reader.collect(self.path,allow_prefix=True)
        self.assertEqual((stats["steps"],stats["incomplete_frame_bytes"]),(1,100))
        self.assertFalse(stats["gzip_complete"])
        with self.assertRaisesRegex(ValueError,"incomplete gzip"):
            reader.collect(self.path)
        with self.assertRaisesRegex(ValueError,"incomplete TFRecord"):
            reader.collect(self.source(sample(1)+sample(2)[:100]),allow_prefix=True)

    def test_bad_png_and_trailing_data(self):
        with self.assertRaisesRegex(ValueError,"PNG"):
            reader.collect(self.source(sample(pixels=401)))
        self.path.write_bytes(gzip.compress(sample())+b"trailing")
        with self.assertRaisesRegex(ValueError,"trailing"):
            reader.collect(self.path,allow_prefix=True)

    def test_private_export(self):
        p = self.source(sample())
        out = self.path.with_name("observations")
        reader.export_observations(p,out)
        self.assertEqual(out.stat().st_mode & 0o777,0o600)
        self.assertEqual(json.loads(out.read_bytes()),list(reader.observations(p)))
        with self.assertRaises(FileExistsError):
            reader.export_observations(p,out)


if __name__ == "__main__":
    unittest.main()
