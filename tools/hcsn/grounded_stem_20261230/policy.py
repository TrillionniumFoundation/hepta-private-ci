"""Offline MiniWoB++ lab. No browser, URLs, page scripts or rewards in the policy."""
from dataclasses import dataclass
from pathlib import Path
import json
import re
import sys

import numpy as np

import hia_action
import vision

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'programmed_stem_20261230'))
from stem import advance
from hia_theta import ThetaMemory

SPEC = json.loads((ROOT / 'weights.json').read_text())
MODES = ('full','theta','dual','reset','set','attention')


@dataclass(frozen=True)
class Cell:
    role: str
    w: tuple

    def split(self, role, delta):
        w = list(self.w)
        for key, value in delta.items():
            w[SPEC['inputs'].index(key)] += value
        return Cell(role, tuple(w))


MOTHER = Cell("root", tuple(SPEC["mother"]))
CELLS = {k: MOTHER.split(k, v) for k,v in SPEC['children'].items()}


class Trace:
    """Addressed, bipolar event channels. Only the two controls retain raw visits."""
    def __init__(self, mode, kernel):
        if mode not in MODES:
            raise ValueError(mode)
        self.mode = mode
        self.theta = kernel
        kernel.reset()
        self.address = {}
        self.events = []
        self.a = np.ones((2,32))
        self.b = np.full_like(self.a, .375)
        self.signal = np.zeros(32)
        self.size = 0

    def tick(self, key):
        if len(self.address) >= 32 and key not in self.address:
            raise ValueError('too many events')
        i = self.address.setdefault(key,len(self.address))
        self.size += 1
        if self.mode == 'reset':
            return
        v = np.eye(32)[i]
        if self.mode == 'set':
            self.signal[i] = 1
            return
        if self.mode == 'attention':
            # Frozen one-head transformer memory. Position-free retrieval.
            # One zero sentinel. Each event is its own key and value.
            self.events.append(v)
            k = np.vstack([np.zeros_like(v), *self.events])
            logits = 12 * np.eye(32) @ k.T
            att = np.exp(logits - logits.max(1, keepdims=True))
            read = (att / att.sum(1,keepdims=True)) @ k
            self.signal = np.diag(read)
            return
        dt = SPEC['dt']
        x = np.stack([v,-v])
        if self.mode == 'theta':
            t = self.theta.step(.5+.5*x,dt)
            self.signal = t[0] - t[1]
            return
        self.b, self.a = advance(x, self.b, self.a, dt)
        if any(not ((0 <= z) & (z <= 1)).all() for z in (self.a, self.b)):
            raise ArithmeticError('state out of range')
        db = self.b[0] - self.b[1]
        da = self.a[1] - self.a[0]
        if self.mode == 'dual':
            self.signal = (da+db)/2
        else:
            t = self.theta.step(self.b,dt)
            self.signal = np.array(SPEC['trace_readout']) @ np.stack([db,da,t[0]-t[1]])

    def seen(self,key):
        # Allocate a slot on write. An inactive slot reads zero irrespective of allocation.
        i = self.address.get(key,len(self.address))
        cut = .5 if self.mode == 'attention' else SPEC['trace_floor']
        return bool(self.signal[i] >= cut)


def text_program(query, nodes, paragraphs):
    """Explicit finite grammar. It supplies symbolic operands, never node indices."""
    q = query
    if re.search(r'colored box|shades of', q):
        return 'vision', [], None
    m = re.fullmatch(r'Focus into the (?:(\d+)(?:st|nd|rd|th) input )?textbox\.',q)
    if m:
        return 'focus', [], int(m[1] or 1)
    m = re.fullmatch(r'Select (.+) and click Submit\.',q)
    if m:
        return 'mark', [] if m[1] == 'nothing' else m[1].split(', '), None
    if q.startswith(('Type ', 'Enter ')):
        quoted = re.findall(r'"([^"]*)"',q)
        if len(quoted) == 1:
            x = quoted[0]
            return 'write', [], x.upper() if 'upper case' in q else x.lower() if 'lower case' in q else x
    if q.startswith('Copy the text in the textarea'):
        src = [n['value'] for n in nodes if n['kind']=='textarea']
        if len(src) == 1:
            return 'write', [], src[0]
    m = re.match(r'Find the (\d+)\w+ word in the paragraph',q)
    if m and len(paragraphs)==1:
        parts = paragraphs[0].split()
        if 0<int(m[1])<=len(parts):
            return 'write', [], re.sub('[^a-zA-Z]','',parts[int(m[1])-1])
    if q.startswith(('Switch between', 'Expand the section')):
        return 'traverse', re.findall(r'"([^"]+)"',q), None
    if q.startswith('Click '):
        if q=='Click the button.':
            return 'point', [], None
        values = re.findall(r'"([^"]+)"|(?:button )([A-Z]+)|((?:Tab )#\d+)',q)
        if values:
            return 'point', [''.join(m) for m in values], None
    return None,[],None


@dataclass(frozen=True)
class Proposal:
    role: str
    key: tuple
    point: tuple
    text: str | None
    score: int
    n: int


class Policy:
    def __init__(self, mode, kernel):
        self.trace = Trace(mode, kernel)
        self.pixels = []
        self.vmcalls = 0

    def propose(self, obs, rgb=None):
        q, nodes = obs['q'], obs['nodes']
        role, args, operand = text_program(q,nodes,obs['p'])
        if role is None:
            return None
        if role=='vision':
            point = vision.predict(q,rgb,self.pixels)
            if point is None:
                return None
            nodes = [dict(kind='pixel',xy=point,text=str(point))]
        if not 0 < len(nodes) <= 64:
            return None
        cell = CELLS[role]
        features, actions = [], []
        typed = 0
        exact = set()
        for j, n in enumerate(nodes):
            kind, label = n['kind'],n['text']
            key = (kind,label)
            if kind=='text':
                typed += 1
            row = {'ordinal':j, 'visited':self.trace.seen(key), 'current':n.get('active',False)}
            if kind in SPEC['inputs']:
                row[kind] = 1
            is_submit = kind=='button' and label.lower()=='submit'
            msg = None
            if role=='point':
                if args:
                    row['match'] = label==args[0] and kind in ('button','link','tab')
                    row['requested_next'] = label in args[1:] and kind=='button'
                else:
                    row['match'] = kind=='button'
            if role=='traverse':
                row['match'] = kind=='link' and label in args
                row['explore'] = kind in ('tab','section') and (bool(args) or not self.trace.seen(key))
                row['finish'] = is_submit and not args and any(
                    el['kind']=='section' and el.get('active') for el in nodes)
            if role=='mark':
                row['match'] = label in args and kind in ('checkbox','radio')
                row['checked'] = n.get('checked',False)
                if row['match'] and row['checked']:
                    exact.add(label)
            if role=='write':
                if not operand or len(operand)>256:
                    return None
                if kind=='text':
                    row['filled'] = n.get('value')==operand
                    if not row['filled']:
                        msg = operand
            if role=='focus':
                row['focused_position'] = kind=='text' and typed==operand
            features.append([int(row.get(a,0)) for a in SPEC['inputs']])
            actions.append((key,tuple(n['xy']),msg))
        if role in ('write','mark'):
            done = (typed>0 and all(n.get('value')==operand for n in nodes if n['kind']=='text')
                    if role=='write' else exact==set(args) and not any(
                        n.get('checked') and n['text'] not in args for n in nodes))
            for n,feat in zip(nodes,features):
                feat[SPEC['inputs'].index('finish')] = int(done and n['kind']=='button'
                                                           and n['text'].lower()=='submit')
        idx, scores = hia_action.choose(features,cell.w,SPEC['threshold'],SPEC['margin'])
        self.vmcalls += 1
        if idx < 0:
            return None
        return Proposal(role,*actions[idx],scores[idx],len(nodes))

    def acknowledge(self, action):
        self.trace.tick(action.key)
        if action.role=='vision':
            self.pixels.append(action.point)
