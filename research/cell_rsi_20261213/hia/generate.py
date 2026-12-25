"""Authoring-only emitter for the finite Q24 HIA arithmetic kernel."""
from pathlib import Path


class Function:
    def __init__(self, name, parameters, result="u64"):
        self.name, self.result, self.next = name, result, 0
        self.lines, self.vars = [], {}
        self.block("start", parameters)
        self.parameters = self.lines[0][len("block start("):-1]

    def block(self, name, parameters=()):
        self.vars = {}
        args = []
        for local, kind in parameters:
            reg = f"v{self.next}"
            self.next += 1
            self.vars[local] = reg
            args.append(f"{reg}:{kind}")
        self.lines.append(f"block {name}({','.join(args)})")

    def op(self, name, kind, opcode, args=(), metadata=""):
        reg = f"v{self.next}"
        self.next += 1
        values = ','.join(self.vars[a] for a in args)
        self.lines.append(f"  {reg}:{kind} = {opcode}({values}){metadata}")
        self.vars[name] = reg

    def const(self, name, value, kind="u64"):
        self.op(name, kind, "const", metadata=' {"value":' + str(value) + '}')

    def call(self, name, kind, target, *args):
        self.op(name, kind, "call", args, ' {"function":"' + target + '"}')

    def cast(self, name, kind, source):
        self.op(name, kind, "int.cast", [source], ' {"mode":"wrap"}')

    def jump(self, name, *args):
        self.lines.append(f"  jump {name}({','.join(self.vars[a] for a in args)})")

    def branch(self, condition, yes, no):
        def target(t):
            return f"{t[0]}({','.join(self.vars[a] for a in t[1:])})"
        self.lines.append(f"  branch {self.vars[condition]} {target(yes)} {target(no)}")

    def ret(self, value):
        self.lines.append(f"  ret({self.vars[value]})")

    def source(self):
        return (f"fn {self.name}({self.parameters}) -> ({self.result}) "
                "effects(read,write,trap) entry(start)\n" + '\n'.join(self.lines) + "\nend\n")


def p(names, kinds):
    return list(zip(names.split(), kinds.split()))


functions = []
f = Function("word", p("b offset", "mutbuf u64")); functions.append(f)
f.const("i", 0); f.const("acc", 0); f.jump("loop", "b", "offset", "i", "acc")
f.block("loop", p("b offset i acc", "mutbuf u64 u64 u64"))
f.const("eight", 8); f.op("more", "bool", "compare.lt", ["i", "eight"])
f.branch("more", ("byte", "b", "offset", "i", "acc"), ("done", "acc"))
f.block("byte", p("b offset i acc", "mutbuf u64 u64 u64"))
f.op("pos", "u64", "int.add.checked", ["offset", "i"]); f.cast("posn", "usize", "pos")
f.op("byte", "u8", "buffer.load", ["b", "posn"]); f.cast("value", "u64", "byte")
f.const("eight", 8); f.op("shift", "u64", "int.mul.checked", ["i", "eight"])
f.op("shifted", "u64", "int.shl.checked", ["value", "shift"])
f.op("acc2", "u64", "bit.or", ["acc", "shifted"])
f.const("one", 1); f.op("next", "u64", "int.add.checked", ["i", "one"])
f.jump("loop", "b", "offset", "next", "acc2")
f.block("done", p("x", "u64")); f.ret("x")

f = Function("put", p("b offset value", "mutbuf u64 u64")); functions.append(f)
f.const("i", 0); f.jump("loop", "b", "offset", "value", "i")
f.block("loop", p("b offset value i", "mutbuf u64 u64 u64"))
f.const("eight", 8); f.op("more", "bool", "compare.lt", ["i", "eight"])
f.branch("more", ("byte", "b", "offset", "value", "i"), ("done",))
f.block("byte", p("b offset value i", "mutbuf u64 u64 u64"))
f.op("pos", "u64", "int.add.checked", ["offset", "i"]); f.cast("posn", "usize", "pos")
f.const("eight", 8); f.op("shift", "u64", "int.mul.checked", ["i", "eight"])
f.op("shifted", "u64", "int.shr.checked", ["value", "shift"]); f.cast("byte", "u8", "shifted")
f.lines.append(f"  _ = buffer.store({f.vars['b']},{f.vars['posn']},{f.vars['byte']})")
f.const("one", 1); f.op("next", "u64", "int.add.checked", ["i", "one"])
f.jump("loop", "b", "offset", "value", "next")
f.block("done"); f.const("z", 0); f.ret("z")

f = Function("abs64", p("x", "i64"), "i64"); functions.append(f)
f.const("z", 0, "i64"); f.op("neg", "bool", "compare.lt", ["x", "z"])
f.branch("neg", ("negative", "x"), ("positive", "x"))
f.block("negative", p("x", "i64")); f.op("r", "i64", "int.neg.checked", ["x"]); f.ret("r")
f.block("positive", p("x", "i64")); f.ret("x")

f = Function("rounded", p("x", "i64"), "i64"); functions.append(f)
f.call("mag", "i64", "abs64", "x"); f.const("q", 16777216, "i64")
f.op("whole", "i64", "int.div.checked", ["mag", "q"])
f.op("rem", "i64", "int.rem.checked", ["mag", "q"])
f.const("two", 2, "i64"); f.op("twice", "i64", "int.mul.checked", ["rem", "two"])
f.op("over", "bool", "compare.gt", ["twice", "q"])
f.branch("over", ("up", "x", "whole"), ("tie", "x", "whole", "twice", "q"))
f.block("tie", p("x whole twice q", "i64 i64 i64 i64"))
f.op("equal", "bool", "compare.eq", ["twice", "q"])
f.branch("equal", ("parity", "x", "whole"), ("sign", "x", "whole"))
f.block("parity", p("x whole", "i64 i64")); f.const("two", 2, "i64"); f.const("zero", 0, "i64")
f.op("rem", "i64", "int.rem.checked", ["whole", "two"]); f.op("odd", "bool", "compare.ne", ["rem", "zero"])
f.branch("odd", ("up", "x", "whole"), ("sign", "x", "whole"))
f.block("up", p("x whole", "i64 i64")); f.const("one", 1, "i64")
f.op("r", "i64", "int.add.checked", ["whole", "one"]); f.jump("sign", "x", "r")
f.block("sign", p("x whole", "i64 i64")); f.const("z", 0, "i64")
f.op("neg", "bool", "compare.lt", ["x", "z"]); f.branch("neg", ("negative", "whole"), ("positive", "whole"))
f.block("negative", p("x", "i64")); f.op("r", "i64", "int.neg.checked", ["x"]); f.ret("r")
f.block("positive", p("x", "i64")); f.ret("x")

f = Function("clip", p("x cap", "i64 i64"), "i64"); functions.append(f)
f.op("lo", "i64", "int.neg.checked", ["cap"]); f.op("below", "bool", "compare.lt", ["x", "lo"])
f.branch("below", ("done", "lo"), ("upper", "x", "cap"))
f.block("upper", p("x cap", "i64 i64")); f.op("above", "bool", "compare.gt", ["x", "cap"])
f.branch("above", ("done", "cap"), ("done", "x"))
f.block("done", p("x", "i64")); f.ret("x")

f = Function("raw_delta", p("e m lr", "i64 i64 i64"), "i64"); functions.append(f)
f.op("a", "i64", "int.mul.checked", ["lr", "m"]); f.call("first", "i64", "rounded", "a")
f.op("b", "i64", "int.mul.checked", ["first", "e"]); f.call("r", "i64", "rounded", "b"); f.ret("r")

f = Function("count_change", p("a b", "i64 i64")); functions.append(f)
f.op("different", "bool", "compare.ne", ["a", "b"])
f.branch("different", ("changed",), ("same",))
f.block("changed"); f.const("one", 1); f.ret("one")
f.block("same"); f.const("zero", 0); f.ret("zero")

f = Function("plasticity_step", p("b", "mutbuf")); functions.append(f)
f.op("len", "usize", "buffer.len", ["b"]); f.const("min", 64, "usize")
f.op("short", "bool", "compare.lt", ["len", "min"]); f.branch("short", ("invalid",), ("version", "b"))
checks = [("version",0,"compare.ne",1),("countlo",8,"compare.lt",1),("counthi",8,"compare.gt",256),
          ("rate",16,"compare.gt",16777216),("caplo",24,"compare.lt",1),
          ("caphi",24,"compare.gt",67108864),("globlo",32,"compare.lt",1),
          ("globhi",32,"compare.gt",67108864),("reserved",40,"compare.ne",0)]
for i,(name,off,op,bound) in enumerate(checks):
    f.block(name,p("b","mutbuf")); f.const("p",off); f.call("v","u64","word","b","p")
    f.const("bound",bound); f.op("bad","bool",op,["v","bound"])
    f.branch("bad",("invalid",),(checks[i+1][0] if i+1<len(checks) else "length","b"))
f.block("length",p("b","mutbuf")); f.const("p",8); f.call("n","u64","word","b","p")
f.const("width",24); f.const("base",64); f.op("bytes","u64","int.mul.checked",["n","width"])
f.op("need","u64","int.add.checked",["base","bytes"]); f.op("len","usize","buffer.len",["b"])
f.cast("actual","u64","len"); f.op("bad","bool","compare.ne",["need","actual"])
f.branch("bad",("invalid",),("check_start","b","n"))
f.block("check_start",p("b n","mutbuf u64")); f.const("i",0); f.jump("check","b","n","i")
f.block("check",p("b n i","mutbuf u64 u64")); f.op("more","bool","compare.lt",["i","n"])
f.branch("more",("check_e","b","n","i"),("compute_start","b","n"))
for label,offset,bound,next_label in [("check_e",64,67108864,"check_m"),("check_m",72,16777216,"check_next")]:
    f.block(label,p("b n i","mutbuf u64 u64")); f.const("width",24); f.const("base",offset)
    f.op("delta","u64","int.mul.checked",["i","width"]); f.op("off","u64","int.add.checked",["base","delta"])
    f.call("bits","u64","word","b","off"); f.cast("x","i64","bits"); f.const("cap",bound,"i64")
    f.call("clipped","i64","clip","x","cap"); f.op("bad","bool","compare.ne",["x","clipped"])
    f.branch("bad",("invalid",),(next_label,"b","n","i"))
f.block("check_next",p("b n i","mutbuf u64 u64")); f.const("one",1); f.op("ni","u64","int.add.checked",["i","one"])
f.jump("check","b","n","ni")
f.block("compute_start",p("b n","mutbuf u64"))
for name,off in [("lr",16),("cap",24),("glob",32)]:
    f.const("p",off); f.call("bits","u64","word","b","p"); f.cast(name,"i64","bits")
f.const("zero",0); f.const("l1",0,"i64"); f.jump("compute","b","n","lr","cap","glob","zero","zero","l1")
params=p("b n lr cap glob i clips l1","mutbuf u64 i64 i64 i64 u64 u64 i64")
f.block("compute",params); f.op("more","bool","compare.lt",["i","n"])
f.branch("more",("row","b","n","lr","cap","glob","i","clips","l1"),("scale_start","b","n","glob","clips","l1"))
f.block("row",params)
f.const("width",24); f.const("base",64); f.op("d","u64","int.mul.checked",["i","width"]); f.op("off","u64","int.add.checked",["base","d"])
f.const("eight",8); f.op("mo","u64","int.add.checked",["off","eight"])
f.call("eb","u64","word","b","off"); f.call("mb","u64","word","b","mo"); f.cast("e","i64","eb"); f.cast("m","i64","mb")
f.call("raw","i64","raw_delta","e","m","lr"); f.call("value","i64","clip","raw","cap")
f.call("addclip","u64","count_change","raw","value")
f.op("nc","u64","int.add.checked",["clips","addclip"]); f.call("av","i64","abs64","value"); f.op("nl","i64","int.add.checked",["l1","av"])
f.const("sixteen",16); f.op("out","u64","int.add.checked",["off","sixteen"]); f.cast("valuebits","u64","value")
f.call("ignored","u64","put","b","out","valuebits"); f.const("one",1); f.op("ni","u64","int.add.checked",["i","one"])
f.jump("compute","b","n","lr","cap","glob","ni","nc","nl")
f.block("scale_start",p("b n glob clips l1","mutbuf u64 i64 u64 i64")); f.op("needed","bool","compare.gt",["l1","glob"])
f.branch("needed",("scale_init","b","n","glob","clips","l1"),("finish","b","clips","l1"))
f.block("scale_init",p("b n glob clips l1","mutbuf u64 i64 u64 i64")); f.const("one",1); f.op("nc","u64","int.add.checked",["clips","one"])
f.const("i",0); f.jump("scale","b","n","glob","nc","l1","i")
params=p("b n glob clips l1 i","mutbuf u64 i64 u64 i64 u64")
f.block("scale",params); f.op("more","bool","compare.lt",["i","n"])
f.branch("more",("scale_row","b","n","glob","clips","l1","i"),("finish","b","clips","l1"))
f.block("scale_row",params); f.const("width",24); f.const("base",80)
f.op("d","u64","int.mul.checked",["i","width"]); f.op("off","u64","int.add.checked",["base","d"])
f.call("bits","u64","word","b","off"); f.cast("value","i64","bits")
f.op("product","i64","int.mul.checked",["value","glob"]); f.op("scaled","i64","int.div.checked",["product","l1"])
f.cast("newbits","u64","scaled"); f.call("ignored","u64","put","b","off","newbits")
f.const("one",1); f.op("ni","u64","int.add.checked",["i","one"]); f.jump("scale","b","n","glob","clips","l1","ni")
f.block("finish",p("b clips l1","mutbuf u64 i64")); f.const("pc",48); f.const("pl",56); f.cast("bits","u64","l1")
f.call("unused1","u64","put","b","pc","clips"); f.call("unused2","u64","put","b","pl","bits"); f.const("z",0); f.ret("z")
f.block("invalid"); f.const("error",1); f.ret("error")

if __name__ == "__main__":
    source = "hia-asm.v1 hepta.hia.program.v8 cell_plasticity_q24\nexports(plasticity_step)\n"
    source += ''.join(f.source() for f in functions)
    Path(__file__).with_name("plasticity_q24.hepta").write_text(source)
