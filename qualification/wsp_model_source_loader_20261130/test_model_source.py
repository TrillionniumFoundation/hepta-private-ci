"""Definition and exact preprocessing selection controls; no torch/model calls."""
import ast
import base64
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
import model_source as S


class SourceControls(unittest.TestCase):
    def test_unselected_top_level_never_runs_and_original_decorator_is_preserved(self):
        source = b"raise AssertionError('top level')\n@torch.no_grad()\ndef chosen(x):\n return x+1\ndef omitted():\n raise AssertionError('omitted')\n"
        calls = []
        def no_grad():
            calls.append("decorator")
            def decorate(function):
                function.decorated = True
                return function
            return decorate
        namespace = dict(torch=SimpleNamespace(no_grad=no_grad), __name__="fixture")
        receipt = S.execute_definitions(source,S.pin(source),namespace,("chosen",))
        self.assertEqual(calls,["decorator"]); self.assertTrue(namespace["chosen"].decorated)
        self.assertEqual(namespace["chosen"](3),4); self.assertNotIn("omitted",namespace)
        self.assertFalse(receipt["original_top_level_executed"])
        self.assertEqual(receipt["definitions"][0]["decorators"],1)

    def test_duplicate_executable_class_body_and_changed_source_reject(self):
        for text in ("def f():pass\ndef f():pass\n",
                     "class f(nn.Module):\n raise AssertionError('class side effect')\n",
                     "def f(x=print('default side effect')):pass\n"):
            raw=text.encode()
            with self.assertRaises((ValueError,TypeError)):
                S.selected_definitions(raw,S.pin(raw),("f",))
        raw=b"def f():pass\n"
        with self.assertRaises(ValueError):
            S.selected_definitions(raw,dict(bytes=len(raw),sha256="0"*64),("f",))

    def test_static_data_and_financial_literals_are_not_executed(self):
        wire=b"original compressed transport bytes"
        literal="raise AssertionError('module was executed')\n"
        text=("fin=types.ModuleType('fin')\nexec("+repr(literal)+",fin.__dict__)\n"
              "blob,a=decode_transport(base64.b85decode("+repr(base64.b85encode(wire).decode())+"))\n")
        raw=text.encode()
        got,receipt=S.data_wire(raw,S.pin(raw))
        self.assertEqual(got,wire);self.assertFalse(receipt["transport_decompressed_here"])
        self.assertEqual(S.financial_literal(raw,S.pin(raw),S.pin(literal.encode())),literal.encode())
        with self.assertRaises(ValueError):
            S.financial_literal(raw,S.pin(raw),dict(bytes=len(literal),sha256="0"*64))

    def test_original_semicolon_order_and_normalization_loop_without_main(self):
        raw=b"""assert set(a)=={'x'}
assert a['x']==42
def frame(c,tab):return a[c]
bits=21;codes=bits*5/7-2.5
valid=1;masktext=1;codes*=masktext;B=[codes];M=[None]
def main():
 raise AssertionError('main prefix')
 for j,b in enumerate(B):
  B[j]=b+1
 raise AssertionError('main suffix')
"""
        (data,norm),receipt=S.preprocessing_nodes(raw,S.pin(raw))
        namespace=dict(a={"x":42})
        exec(data,namespace);self.assertEqual(namespace["B"],[12.5])
        exec(norm,namespace);self.assertEqual(namespace["B"],[13.5])
        self.assertFalse(receipt["original_main_executed"])
        self.assertTrue(receipt["original_expression_order_preserved"])
        changed=raw.replace(b"M=[None]",b"N=[None]")
        with self.assertRaises(ValueError):S.preprocessing_nodes(changed,S.pin(changed))

    def test_actual_public_original_classes_define_without_construction(self):
        raw=Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
        expected=dict(bytes=5293,sha256=os.environ["WSP_PUBLIC_CLASS_EXCERPT_SHA256"])
        namespace=dict(nn=SimpleNamespace(Module=object),__name__="original_class_control")
        receipt=S.execute_definitions(raw,expected,namespace,("Mix","ScaleNet"))
        self.assertTrue(callable(namespace["Mix"].series))
        self.assertTrue(callable(namespace["ScaleNet"].feat))
        self.assertEqual([x["name"] for x in receipt["definitions"]],["Mix","ScaleNet"])
        self.assertFalse(receipt["original_top_level_executed"])


if __name__=="__main__":unittest.main()
