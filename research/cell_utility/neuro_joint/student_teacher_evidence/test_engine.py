from unittest import TestCase

from . import engine as e


class Increments(TestCase):
    def test_layout(self):
        self.assertEqual((e.HEAD.size,e.TAIL.size,e.STEP.size,e.ANSWER.size,e.STATE.size),(20,8,21,9,24))
        for bits in e.s.SCALES:
            single = e.STEP.pack(e.tag(bits),1,512-1,41,1)
            self.assertEqual(single,e.frame(bits,b"\x01",511,41))

    def test_source(self):
        for bits in e.s.SCALES:
            layer = e.s.create(bits)
            program = e.render(bits)
            self.assertTrue(program.startswith(b"hia-asm.v1"))
            self.assertNotIn(b"$",program)
            for weight in layer.bias:
                self.assertIn(str(weight).encode(),program)
        self.assertRaises(ArithmeticError,e.render,55)

    def test_extremes(self):
        for bits in e.s.SCALES:
            layer = e.s.create(bits)
            for code in (0,6):
                full = e.reference(layer,bytes([code])*512,0,0)
                self.assertEqual(e.TAIL.unpack_from(full,512)[0],layer.bias[code]*512)
                self.assertEqual(full[511],int(code==0))
                self.assertEqual(full[:64],bytes(64))
