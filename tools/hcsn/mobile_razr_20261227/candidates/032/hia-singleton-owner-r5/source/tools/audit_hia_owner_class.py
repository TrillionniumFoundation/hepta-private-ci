"""Independent class-file audit. No ASM or transformer implementation."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

P = 'org/trillionnium/hepta/local/'
MAIN, BRIDGE = P + 'MainActivity', P + 'HiaManualOwnerAdmission'
B = 'Lorg/trillionnium/hepta/background/GeneralAppBudget;'
S, R = 'L' + P + 'GeneralAppPreferences$Selection;', 'L' + P + 'HiaRuntimeTaskAdmission$Prepared;'
START = '(' + S + 'Ljava/lang/String;L' + P + 'GeneralAppPermissionPreparation$Start;' + B + 'L' + P + 'GeneralAppStartAttempt;)V'
PREPARE = '(Ljava/lang/String;' + B + S + ')' + R
HANDOFF = '(L' + P + 'GeneralAppSession;' + START[1:-2] + R + ')V'
TARGET = ('beginGeneralTask', '(Ljava/lang/String;Ljava/lang/String;)Z')


def need(ok, why):
    if not ok:
        raise ValueError(why)


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, n):
        value = self.data[self.pos:self.pos + n]
        need(len(value) == n, 'truncated class')
        self.pos += n
        return value

    def u1(self): return int.from_bytes(self.take(1), 'big')
    def u2(self): return int.from_bytes(self.take(2), 'big')
    def u4(self): return int.from_bytes(self.take(4), 'big')


class ClassFile:
    def __init__(self, raw):
        r = Reader(raw)
        self.preamble = r.take(8)
        need(self.preamble[:4] == b'\xca\xfe\xba\xbe', 'class magic')
        count, cp, i = r.u2(), [None], 1
        sizes = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4, 11: 4,
                 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}
        while i < count:
            tag = r.u1()
            value = r.take(r.u2()) if tag == 1 else r.take(sizes[tag])
            cp.append((tag, value)); i += 1
            if tag in (5, 6): cp.append(None); i += 1
        self.cp = cp
        start = r.pos
        r.take(6); r.take(2 * r.u2())
        self.header = raw[start:r.pos]
        self.fields, self.methods = self.members(r, raw), self.members(r, raw)
        self.attributes = self.attrs(r)
        need(r.pos == len(raw), 'trailing class bytes')

    def utf(self, i):
        tag, raw = self.cp[i]
        need(tag == 1, 'UTF8 constant required')
        return raw.decode('utf-8')

    def ref(self, i):
        tag, raw = self.cp[i]
        if tag in (9, 10, 11):
            cls, nt = struct.unpack('>HH', raw)
            owner = self.utf(int.from_bytes(self.cp[cls][1], 'big'))
            name, desc = struct.unpack('>HH', self.cp[nt][1])
            return owner, self.utf(name), self.utf(desc)
        return tag, raw.hex()

    def attrs(self, r):
        out = []
        for _ in range(r.u2()):
            name, size = self.utf(r.u2()), r.u4()
            out.append((name, r.take(size)))
        need(len({n for n, _ in out}) == len(out), 'duplicate attribute')
        return dict(out)

    def members(self, r, raw):
        out = {}
        for _ in range(r.u2()):
            start = r.pos
            access, name, desc = r.u2(), self.utf(r.u2()), self.utf(r.u2())
            attrs = self.attrs(r); key = (name, desc)
            need(key not in out, 'duplicate member')
            out[key] = {'access': access, 'attrs': attrs, 'raw': raw[start:r.pos]}
        return out


def code_attribute(cf, raw):
    r = Reader(raw)
    stack, locals_ = r.u2(), r.u2()
    code = r.take(r.u4())
    exceptions = [struct.unpack('>HHHH', r.take(8)) for _ in range(r.u2())]
    attrs = cf.attrs(r)
    need(r.pos == len(raw), 'Code trailing bytes')
    return stack, locals_, code, exceptions, attrs


def decode(code, cf):
    rows, p = [], 0
    one = {0x10, 0x12, 0xa9, 0xbc} | set(range(0x15, 0x1a)) | set(range(0x36, 0x3b))
    two = {0x11, 0x13, 0x14, 0x84, 0xbb, 0xbd, 0xc0, 0xc1} | set(range(0xb2, 0xb9))
    while p < len(code):
        start, op = p, code[p]; p += 1
        if 0x99 <= op <= 0xa8 or op in (0xc6, 0xc7):
            args = ('branch', start + int.from_bytes(code[p:p + 2], 'big', signed=True)); p += 2
        elif op in (0xc8, 0xc9):
            args = ('branch', start + int.from_bytes(code[p:p + 4], 'big', signed=True)); p += 4
        elif op in (0xaa, 0xab):
            raise ValueError('unexpected switch in exact MainActivity method')
        elif op == 0xc4:
            sub, var = code[p], int.from_bytes(code[p + 1:p + 3], 'big'); p += 3
            if sub == 0x84:
                args = ('wide_iinc', var, int.from_bytes(code[p:p + 2], 'big', signed=True)); p += 2
            else: op, args = sub, ('var', var)
        elif 0x1a <= op <= 0x2d:
            category, var = divmod(op - 0x1a, 4); op, args = 0x15 + category, ('var', var)
        elif 0x3b <= op <= 0x4e:
            category, var = divmod(op - 0x3b, 4); op, args = 0x36 + category, ('var', var)
        else:
            size = 1 if op in one else 2 if op in two else 4 if op in (0xb9, 0xba) else 3 if op == 0xc5 else 0
            raw = code[p:p + size]; need(len(raw) == size, 'instruction operands truncated'); p += size
            if op in range(0x15, 0x1a) or op in range(0x36, 0x3b): args = ('var', raw[0])
            elif op in range(0xb2, 0xba): args = ('ref', cf.ref(int.from_bytes(raw[:2], 'big')), raw[2:].hex())
            else: args = ('raw', raw.hex())
        rows.append((start, op, args))
    need(p == len(code), 'instruction boundary')
    return rows


def audit(before_raw, after_raw):
    need(hashlib.sha256(before_raw).hexdigest() == '685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16', 'actual032 MainActivity identity')
    a, b = ClassFile(before_raw), ClassFile(after_raw)
    need(a.preamble == b.preamble and b.cp[:len(a.cp)] == a.cp, 'original constant pool or version changed')
    need(a.header == b.header and a.fields == b.fields and a.attributes == b.attributes, 'class header, fields or attributes changed')
    need(list(a.methods) == list(b.methods) and TARGET in a.methods, 'method set or order changed')
    for key in a.methods:
        if key != TARGET: need(a.methods[key]['raw'] == b.methods[key]['raw'], 'other method bytes changed: ' + str(key))
    old, new = a.methods[TARGET], b.methods[TARGET]
    need(old['access'] == new['access'], 'target access changed')
    need({k: v for k, v in old['attrs'].items() if k != 'Code'} == {k: v for k, v in new['attrs'].items() if k != 'Code'}, 'target non-Code metadata changed')
    x, y = code_attribute(a, old['attrs']['Code']), code_attribute(b, new['attrs']['Code'])
    need(y[1] == x[1] + 1, 'exactly one fresh local required')
    oi, ni = decode(x[2], a), decode(y[2], b)
    fresh = x[1]
    need(ni[0][1:] == (0x01, ('raw', '')) and ni[1][1:] == (0x3a, ('var', fresh)), 'fresh local initialization differs')
    positions = [i for i, n in enumerate(ni) if n[1:] == (0xb8, ('ref', (BRIDGE, 'prepare', PREPARE), ''))]
    need(len(positions) == 1, 'single preparation required')
    prep = positions[0]; first = prep - 7
    want = [(0x15, ('var', 5)), (0x9a, ('branch', ni[prep + 2][0])),
            (0x19, ('var', 1)), (0x19, ('var', 0)),
            (0xb7, ('ref', (MAIN, 'selectedGeneralBudget', '()' + B), '')),
            (0x19, ('var', 0)), (0xb4, ('ref', (MAIN, 'generalSelection', S), '')),
            (0xb8, ('ref', (BRIDGE, 'prepare', PREPARE), '')), (0x3a, ('var', fresh))]
    need([n[1:] for n in ni[first:prep + 2]] == want, 'preparation block differs')
    need(ni[first - 1][1:] == (0x3a, ('var', 6)), 'preparation must follow original UI budget read')
    positions = [i for i, n in enumerate(ni) if n[1:] == (0xb8, ('ref', (BRIDGE, 'handoff', HANDOFF), ''))]
    need(len(positions) == 1, 'single manual handoff required')
    handoff = positions[0]
    need(ni[handoff - 1][1:] == (0x19, ('var', fresh)), 'prepared result handoff local differs')
    removed = {0, 1, handoff - 1} | set(range(first, prep + 2))
    retained = [n for i, n in enumerate(ni) if i not in removed]
    offsets = {n[0]: i for i, n in enumerate(retained)}; offsets[len(y[2])] = len(retained)
    old_offsets = {n[0]: i for i, n in enumerate(oi)}; old_offsets[len(x[2])] = len(oi)
    def normalized(rows, mapping, replacement):
        out = []
        for offset, op, args in rows:
            if replacement and offset == ni[handoff][0]: op, args = 0xb6, ('ref', (P + 'GeneralAppSession', 'start', START), '')
            if args[0] == 'branch':
                need(args[1] in mapping, 'branch enters inserted code'); args = ('branch', mapping[args[1]])
            out.append((op, args))
        return out
    need(normalized(oi, old_offsets, False) == normalized(retained, offsets, True), 'original instruction or control flow changed')
    def ranges(rows, mapping): return [(mapping[s], mapping[e], mapping[h], t) for s, e, h, t in rows]
    need(ranges(x[3], old_offsets) == ranges(y[3], offsets), 'original exception handlers changed')
    def metadata(attrs, mapping):
        out = {}
        for name, raw in attrs.items():
            if name == 'StackMapTable': continue
            r = Reader(raw)
            if name == 'LineNumberTable':
                out[name] = [(mapping[r.u2()], r.u2()) for _ in range(r.u2())]
            elif name in ('LocalVariableTable', 'LocalVariableTypeTable'):
                values = []
                for _ in range(r.u2()):
                    start, length = r.u2(), r.u2()
                    values.append((mapping[start], mapping[start + length], r.u2(), r.u2(), r.u2()))
                out[name] = values
            else: out[name] = raw.hex(); r.pos = len(raw)
            need(r.pos == len(raw), 'Code metadata trailing bytes')
        return out
    need(metadata(x[4], old_offsets) == metadata(y[4], offsets), 'original Code metadata changed')
    return {'passed': True, 'other_method_info_bytes_preserved': len(a.methods) - 1,
            'original_instructions_preserved': len(oi), 'inserted_instructions': len(ni) - len(oi),
            'original_exception_ranges_preserved': len(x[3]), 'fields_and_class_metadata_preserved': True,
            'automatic_path_original_instructions_preserved': True, 'phone_calls': 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('before', type=Path); p.add_argument('after', type=Path); p.add_argument('report', type=Path)
    a = p.parse_args(); need(not a.report.exists(), 'audit report must be new')
    result = audit(a.before.read_bytes(), a.after.read_bytes())
    a.report.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__': main()
