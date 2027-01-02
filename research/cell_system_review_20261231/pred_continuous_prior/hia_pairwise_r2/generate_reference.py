"""Source materializer only; never imports, parses or evaluates HIA candidates."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
ORIGINAL_SHA = '84d11836231c5d07eed4fb1ccd029e48d4c9b8d7981f9503511b8b7626b637ae'
ONE = 0x3ff0000000000000
HALF = 0x3fe0000000000000
SIGN = 1 << 63
MODEL_BYTES = 1712
STATE_BYTES = 17584
CONTROL_BYTES = 128
SCRATCH_BYTES = 43560
MASS = 160
N = 1089
Q = 2178
TREE = 17424
FORECAST = 34848
MODEL_MAGIC = int.from_bytes(b'GPMODR00', 'little')
STATE_MAGIC = int.from_bytes(b'GPSTATR0', 'little')
CONTROL_MAGIC = int.from_bytes(b'GPOBSR00', 'little')


class Function:
    def __init__(self, name, params, returns, effects=('read', 'write', 'trap')):
        self.name, self.params, self.returns, self.effects = name, params, returns, effects
        self.lines, self.counter, self.types = [], 0, {}
        self.env = self.block('entry', params)

    def block(self, name, params):
        values = {key: name + '_' + key for key, typ in params}
        for key, typ in params:
            self.types[values[key]] = typ
        self.lines.append('block ' + name + '(' + ','.join(values[k]+':'+t for k,t in params) + ')')
        self.env = values
        return values

    def op(self, op, args=(), typ=None, **attrs):
        self.counter += 1
        value = 'v' + str(self.counter)
        prefix = '_ = ' if typ is None else value + ':' + typ + ' = '
        self.lines.append('  ' + prefix + op + '(' + ','.join(args) + ')' +
                          (' ' + json.dumps(attrs, separators=(',', ':')) if attrs else ''))
        if typ is not None:
            self.types[value] = typ
            return value

    def c(self, x, typ='u64'):
        return self.op('const', typ=typ, value=x)

    def calc(self, op, *args, typ='u64'):
        return self.op(op, args, typ)

    def call(self, name, args, typ='u64'):
        return self.op('call', args, typ, function=name)

    def cmp(self, op, a, b):
        return self.calc('compare.' + op, a, b, typ='bool')

    def land(self, *values):
        result = values[0]
        for v in values[1:]:
            result = self.calc('bool.and', result, v, typ='bool')
        return result

    def load(self, buf, offset):
        if isinstance(offset, int): offset = self.c(offset, 'usize')
        return self.op('buffer.load.u64.le', (buf, offset), 'u64')

    def store(self, buf, offset, value):
        if isinstance(offset, int): offset = self.c(offset, 'usize')
        self.op('buffer.store.u64.le', (buf, offset, value))

    def jump(self, label, values=()):
        self.lines.append('  jump ' + label + '(' + ','.join(values) + ')')

    def branch(self, condition, yes, yargs, no, nargs=()):
        self.lines.append('  branch ' + condition + ' ' + yes + '(' + ','.join(yargs) +
                          ') ' + no + '(' + ','.join(nargs) + ')')

    def ret(self, *values):
        self.lines.append('  ret(' + ','.join(values) + ')')

    def guard(self, condition, bad='bad'):
        saved = dict(self.env)
        label = 'guard_' + str(self.counter)
        self.branch(condition, label, list(saved.values()), bad)
        return self.block(label, [(k, self.types[v]) for k,v in saved.items()])

    def finish(self):
        args = ','.join('entry_'+k+':'+t for k,t in self.params)
        header = ('fn '+self.name+'('+args+') -> ('+','.join(self.returns)+') effects('+
                  ','.join(self.effects)+') entry(entry)')
        return header + '\n' + '\n'.join(self.lines) + '\nend\n'


def division():
    """Positive normal / positive normal -> normal RNE result, else zero."""
    f = Function('gp_div_normal', [('a','u64'), ('b','u64')], ['u64'])
    e=f.env
    minimum=f.c(1 << 52); maximum=f.c(0x7fefffffffffffff)
    e=f.guard(f.land(f.cmp('ge',e['a'],minimum),f.cmp('le',e['a'],maximum),
                     f.cmp('ge',e['b'],minimum),f.cmp('le',e['b'],maximum)))
    ea=f.calc('int.shr.checked',e['a'],f.c(52)); eb=f.calc('int.shr.checked',e['b'],f.c(52))
    ia=f.op('int.cast',(ea,),'i64',mode='checked'); ib=f.op('int.cast',(eb,),'i64',mode='checked')
    ex=f.calc('int.add.checked',f.calc('int.sub.checked',ia,ib,typ='i64'),f.c(1023,'i64'),typ='i64')
    mask=f.c((1 << 52)-1); lead=f.c(1 << 52)
    ma=f.calc('bit.or',f.calc('bit.and',e['a'],mask),lead)
    mb=f.calc('bit.or',f.calc('bit.and',e['b'],mask),lead)
    low=f.cmp('lt',ma,mb)
    twice=f.calc('int.shl.checked',ma,f.c(1))
    norm=f.op('select',(low,twice,ma),'u64')
    em1=f.calc('int.sub.checked',ex,f.c(1,'i64'),typ='i64')
    exponent=f.op('select',(low,em1,ex),'i64')
    remainder=f.calc('int.sub.checked',norm,mb)
    f.jump('loop',(mb,exponent,remainder,f.c(1),f.c(0)))
    e=f.block('loop',[('mb','u64'),('exponent','i64'),('r','u64'),('q','u64'),('i','u64')])
    f.branch(f.cmp('lt',e['i'],f.c(52)),'digit',list(e.values()),'normal_edge',list(e.values())[:4])
    e=f.block('digit',[('mb','u64'),('exponent','i64'),('r','u64'),('q','u64'),('i','u64')])
    r2=f.calc('int.shl.checked',e['r'],f.c(1)); bit=f.cmp('ge',r2,e['mb'])
    # Conditional subtraction cannot use checked subtraction on the untaken arm.
    difference=f.calc('int.sub.wrap',r2,e['mb'])
    nr=f.op('select',(bit,difference,r2),'u64')
    digit=f.op('select',(bit,f.c(1),f.c(0)),'u64')
    nq=f.calc('bit.or',f.calc('int.shl.checked',e['q'],f.c(1)),digit)
    f.jump('loop',(e['mb'],e['exponent'],nr,nq,f.calc('int.add.checked',e['i'],f.c(1))))
    # E=0 is below the normal interval before rounding. Its top half-ULP
    # rounds to the even minimum-normal value; no subnormal output is emitted.
    e=f.block('normal_edge',[('mb','u64'),('exponent','i64'),('r','u64'),('q','u64')])
    f.branch(f.cmp('eq',e['exponent'],f.c(0,'i64')),
             'minimum_normal',[e['q']],'round',list(e.values()))
    e=f.block('minimum_normal',[('q','u64')])
    at_boundary=f.cmp('eq',e['q'],f.c((1 << 53)-1))
    f.ret(f.op('select',(at_boundary,f.c(1 << 52),f.c(0)),'u64'))
    e=f.block('round',[('mb','u64'),('exponent','i64'),('r','u64'),('q','u64')])
    r2=f.calc('int.shl.checked',e['r'],f.c(1))
    odd=f.cmp('ne',f.calc('bit.and',e['q'],f.c(1)),f.c(0))
    up=f.calc('bool.or',f.cmp('gt',r2,e['mb']),f.land(f.cmp('eq',r2,e['mb']),odd),typ='bool')
    increment=f.op('select',(up,f.c(1),f.c(0)),'u64')
    q=f.calc('int.add.checked',e['q'],increment)
    carry=f.cmp('eq',q,f.c(1 << 53))
    mantissa=f.op('select',(carry,f.calc('int.shr.checked',q,f.c(1)),q),'u64')
    exp_plus=f.calc('int.add.checked',e['exponent'],f.c(1,'i64'),typ='i64')
    exponent=f.op('select',(carry,exp_plus,e['exponent']),'i64')
    f.env={'mantissa':mantissa,'exponent':exponent}
    e=f.guard(f.land(f.cmp('ge',exponent,f.c(1,'i64')),f.cmp('le',exponent,f.c(2046,'i64'))))
    ue=f.op('int.cast',(e['exponent'],),'u64',mode='checked')
    f.ret(f.calc('bit.or',f.calc('int.shl.checked',ue,f.c(52)),
                 f.calc('bit.and',e['mantissa'],f.c((1 << 52)-1))))
    f.block('bad',[]); f.ret(f.c(0))
    return f.finish()


def pairwise():
    f=Function('gp_pairwise',[('buf','mutbuf'),('base','usize'),('count','usize')],['u64'])
    e=f.env;f.jump('level',list(e.values()))
    e=f.block('level',[('buf','mutbuf'),('base','usize'),('count','usize')])
    f.branch(f.cmp('gt',e['count'],f.c(1,'usize')),'scan',list(e.values())+[f.c(0,'usize'),f.c(0,'usize')],'done',[e['buf'],e['base']])
    params=[('buf','mutbuf'),('base','usize'),('count','usize'),('at','usize'),('out','usize')]
    e=f.block('scan',params)
    f.branch(f.cmp('lt',e['at'],e['count']),'load',list(e.values()),'next',list(e.values())[:3])
    e=f.block('load',params)
    address=f.calc('int.add.checked',e['base'],f.calc('int.mul.checked',e['at'],f.c(8,'usize'),typ='usize'),typ='usize')
    a=f.load(e['buf'],address); at1=f.calc('int.add.checked',e['at'],f.c(1,'usize'),typ='usize')
    f.branch(f.cmp('lt',at1,e['count']),'pair',list(e.values())+[a,address],'write',list(e.values())+[a])
    e=f.block('pair',params+[('a','u64'),('address','usize')])
    b=f.load(e['buf'],f.calc('int.add.checked',e['address'],f.c(8,'usize'),typ='usize'))
    total=f.call('add64',(e['a'],b));f.jump('write',[e[k] for k,_ in params]+[total])
    e=f.block('write',params+[('value','u64')])
    address=f.calc('int.add.checked',e['base'],f.calc('int.mul.checked',e['out'],f.c(8,'usize'),typ='usize'),typ='usize')
    f.store(e['buf'],address,e['value'])
    f.jump('scan',[e[k] for k in ('buf','base','count')]+[
        f.calc('int.add.checked',e['at'],f.c(2,'usize'),typ='usize'),
        f.calc('int.add.checked',e['out'],f.c(1,'usize'),typ='usize')])
    e=f.block('next',[('buf','mutbuf'),('base','usize'),('count','usize')])
    count=f.calc('int.div.checked',f.calc('int.add.checked',e['count'],f.c(1,'usize'),typ='usize'),f.c(2,'usize'),typ='usize')
    f.jump('level',(e['buf'],e['base'],count))
    e=f.block('done',[('buf','mutbuf'),('base','usize')]);f.ret(f.load(e['buf'],e['base']))
    return f.finish()


def scan_range():
    f=Function('gp_scan_range',[('buf','readbuf'),('base','usize'),('count','usize'),('low','u64'),('high','u64')],['bool'])
    e=f.env;f.jump('scan',list(e.values())+[f.c(0,'usize')])
    params=f.params+[('i','usize')];e=f.block('scan',params)
    f.branch(f.cmp('lt',e['i'],e['count']),'load',list(e.values()),'yes')
    e=f.block('load',params)
    at=f.calc('int.add.checked',e['base'],f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize'),typ='usize')
    x=f.load(e['buf'],at)
    good=f.land(f.cmp('ge',x,e['low']),f.cmp('le',x,e['high']))
    f.branch(good,'scan',[e[k] for k,_ in f.params]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')],'no')
    f.block('yes',[]);f.ret(f.c(True,'bool'))
    f.block('no',[]);f.ret(f.c(False,'bool'))
    return f.finish()


def equal_words():
    params=[('a','readbuf'),('b','readbuf'),('ao','usize'),('bo','usize'),('n','usize')]
    f=Function('gp_equal_words',params,['bool']);e=f.env;f.jump('scan',list(e.values())+[f.c(0,'usize')])
    e=f.block('scan',params+[('i','usize')]);f.branch(f.cmp('lt',e['i'],e['n']),'load',list(e.values()),'yes')
    e=f.block('load',params+[('i','usize')]);off=f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize')
    a=f.load(e['a'],f.calc('int.add.checked',e['ao'],off,typ='usize'))
    b=f.load(e['b'],f.calc('int.add.checked',e['bo'],off,typ='usize'))
    f.branch(f.cmp('eq',a,b),'scan',[e[k]for k,_ in params]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')],'no')
    f.block('yes',[]);f.ret(f.c(True,'bool'))
    f.block('no',[]);f.ret(f.c(False,'bool'))
    return f.finish()


def copy_within():
    params=[('buf','mutbuf'),('src','usize'),('dst','usize'),('n','usize')]
    f=Function('gp_copy_words_within',params,[]);e=f.env;f.jump('scan',list(e.values())+[f.c(0,'usize')])
    e=f.block('scan',params+[('i','usize')]);f.branch(f.cmp('lt',e['i'],e['n']),'copy',list(e.values()),'done')
    e=f.block('copy',params+[('i','usize')]);off=f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize')
    value=f.load(e['buf'],f.calc('int.add.checked',e['src'],off,typ='usize'))
    f.store(e['buf'],f.calc('int.add.checked',e['dst'],off,typ='usize'),value)
    f.jump('scan',[e[k]for k,_ in params]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')])
    f.block('done',[]);f.ret();return f.finish()


def prediction():
    params=[('minus','u64'),('plus','u64'),('h','u64'),('hn','u64'),('t','u64')]
    f=Function('gp_predict_minus',params,['u64']);e=f.env
    f.branch(f.cmp('eq',e['t'],f.c(0)),'first',[e['minus']],'later',list(e.values())[:4])
    e=f.block('first',[('minus','u64')]);f.ret(e['minus'])
    e=f.block('later',params[:4])
    f.ret(f.call('add64',(f.call('mul64',(e['minus'],e['hn'])),f.call('mul64',(e['plus'],e['h'])))))
    return f.finish()


def model_valid():
    f=Function('gp_model_valid',[('model','readbuf')],['bool']);e=f.env
    e=f.guard(f.cmp('eq',f.op('buffer.len',(e['model'],),'usize'),f.c(MODEL_BYTES,'usize')))
    e=f.guard(f.land(f.cmp('eq',f.load(e['model'],0),f.c(MODEL_MAGIC)),
                    f.cmp('eq',f.load(e['model'],8),f.c(1)),
                    f.cmp('eq',f.load(e['model'],16),f.c(33)),
                    f.cmp('eq',f.load(e['model'],24),f.c(64))))
    # Six arrays: p, exact rounded 1-p, h, exact rounded 1-h, wp, wh.
    for base,lo,hi in [(128,HALF+1,0x3feffc0000000000),
                       (392,0x3f40000000000000,HALF-1),
                       (656,0x3f40000000000000,HALF-1),
                       (920,HALF,0x3feffc0000000000),
                       (1184,0x3eb0000000000000,ONE),
                       (1448,0x3eb0000000000000,ONE)]:
        e=f.guard(f.call('gp_scan_range',(e['model'],f.c(base,'usize'),f.c(33,'usize'),f.c(lo),f.c(hi)),'bool'))
    f.jump('complements',[e['model'],f.c(0,'usize')])
    e=f.block('complements',[('model','readbuf'),('i','usize')])
    f.branch(f.cmp('lt',e['i'],f.c(33,'usize')),'check',[e['model'],e['i']],'good')
    e=f.block('check',[('model','readbuf'),('i','usize')]);off=f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize')
    values=[f.load(e['model'],f.calc('int.add.checked',off,f.c(base,'usize'),typ='usize'))for base in (128,392,656,920)]
    pn=f.call('add64',(f.c(ONE),f.calc('bit.xor',values[0],f.c(SIGN))))
    hn=f.call('add64',(f.c(ONE),f.calc('bit.xor',values[2],f.c(SIGN))))
    f.branch(f.land(f.cmp('eq',pn,values[1]),f.cmp('eq',hn,values[3])),
             'complements',[e['model'],f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')],'bad')
    f.block('good',[]);f.ret(f.c(True,'bool'));f.block('bad',[]);f.ret(f.c(False,'bool'))
    return f.finish()


def copy_words():
    params=[('src','readbuf'),('dst','mutbuf'),('so','usize'),('do','usize'),('n','usize')]
    f=Function('gp_copy_words',params,[]);e=f.env;f.jump('scan',list(e.values())+[f.c(0,'usize')])
    e=f.block('scan',params+[('i','usize')]);f.branch(f.cmp('lt',e['i'],e['n']),'copy',list(e.values()),'done')
    e=f.block('copy',params+[('i','usize')]);off=f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize')
    value=f.load(e['src'],f.calc('int.add.checked',e['so'],off,typ='usize'))
    f.store(e['dst'],f.calc('int.add.checked',e['do'],off,typ='usize'),value)
    f.jump('scan',[e[k]for k,_ in params]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')])
    f.block('done',[]);f.ret();return f.finish()


def good_scalar(f,value,low,high):
    return f.land(f.cmp('ge',value,low),f.cmp('le',value,high))


def owned_guard(f,condition):
    saved=dict(f.env);label='numeric_guard_'+str(f.counter)
    f.branch(condition,label,list(saved.values()),'bad_numeric',[saved['owner'],saved['scratch']])
    return f.block(label,[(k,f.types[v])for k,v in saved.items()])


def local_scan(f,e,base,count,low,high):
    loan=f.op('borrow.read',(e['scratch'],),'readbuf')
    good=f.call('gp_scan_range',(loan,f.c(base,'usize'),f.c(count,'usize'),low,high),'bool')
    f.op('loan.end',(loan,));return good


def raw_sum(f,e,base,count):
    f.call('gp_copy_words_within',(e['scratch'],f.c(base,'usize'),f.c(TREE,'usize'),f.c(count,'usize')),None)
    return f.call('gp_pairwise',(e['scratch'],f.c(TREE,'usize'),f.c(count,'usize')))


def mass_sum_good(f,total):
    return good_scalar(f,total,f.c(ONE-8192),f.c(ONE+4096))


def prepare_common(f,with_state):
    e=f.env
    checks=[f.cmp('eq',f.op('buffer.len',(e['out'],),'usize'),f.c(STATE_BYTES,'usize')),
            f.cmp('eq',f.op('buffer.len',(e['ctl'],),'usize'),f.c(CONTROL_BYTES,'usize')),
            f.call('gp_model_valid',(e['model'],),'bool')]
    if with_state:checks.append(f.cmp('eq',f.op('buffer.len',(e['state'],),'usize'),f.c(STATE_BYTES,'usize')))
    e=f.guard(f.land(*checks))
    e=f.guard(f.land(f.cmp('eq',f.load(e['ctl'],0),f.c(CONTROL_MAGIC)),
                    f.cmp('eq',f.load(e['ctl'],8),f.c(1)),
                    f.cmp('eq',f.load(e['ctl'],112),f.c(0)),
                    f.cmp('eq',f.load(e['ctl'],120),f.c(0)),
                    f.call('gp_equal_words',(e['ctl'],e['model'],f.c(48,'usize'),f.c(32,'usize'),f.c(4,'usize')),'bool')))
    return e


def allocate(f,e):
    owner=f.op('buffer.new',(f.c(SCRATCH_BYTES,'usize'),),'buffer')
    scratch=f.op('borrow.mut',(owner,),'mutbuf')
    e['owner']=owner;e['scratch']=scratch;f.env=e;return e


def endings(f):
    f.block('bad',[]);f.ret(f.c(10,'u32'))
    e=f.block('bad_numeric',[('owner','buffer'),('scratch','mutbuf')])
    f.op('loan.end',(e['scratch'],));f.op('owner.drop',(e['owner'],));f.ret(f.c(11,'u32'))


def commit(f,e,t,history,sequence,evidence,forecast,prior_sum):
    """Only reached after every fallible numerical/domain check has completed."""
    f.store(e['out'],120,f.c(0))
    for offset,value in [(0,f.c(STATE_MAGIC)),(8,f.c(1)),(16,t),(24,f.c(64)),
                         (64,history),(72,f.load(e['ctl'],32)),(80,sequence),
                         (128,evidence),(136,forecast),(144,prior_sum),(152,f.c(0))]:
        f.store(e['out'],offset,value)
    f.call('gp_copy_words',(e['model'],e['out'],f.c(32,'usize'),f.c(32,'usize'),f.c(4,'usize')),None)
    f.call('gp_copy_words',(e['ctl'],e['out'],f.c(80,'usize'),f.c(88,'usize'),f.c(4,'usize')),None)
    # Read loan over local scratch ends before scratch is dropped.
    loan=f.op('borrow.read',(e['scratch'],),'readbuf')
    f.call('gp_copy_words',(loan,e['out'],f.c(0,'usize'),f.c(MASS,'usize'),f.c(Q,'usize')),None)
    f.op('loan.end',(loan,));f.store(e['out'],120,f.c(1))
    f.op('loan.end',(e['scratch'],));f.op('owner.drop',(e['owner'],));f.ret(f.c(0,'u32'))


def seed():
    f=Function('gp_seed',[('model','readbuf'),('ctl','readbuf'),('out','mutbuf')],['u32'],('alloc','read','write','trap'))
    e=prepare_common(f,False)
    e=f.guard(f.land(f.cmp('eq',f.load(e['ctl'],16),f.c(0)),
                    f.cmp('eq',f.load(e['ctl'],24),f.c(2)),
                    f.cmp('eq',f.load(e['ctl'],40),f.c(0)),
                    *[f.cmp('eq',f.load(e['ctl'],x),f.c(0))for x in (80,88,96,104)]))
    e=allocate(f,e);params=[(k,f.types[v])for k,v in e.items()]
    f.jump('products',list(e.values())+[f.c(0,'usize')])
    e=f.block('products',params+[('i','usize')]);f.branch(f.cmp('lt',e['i'],f.c(N,'usize')),'product',list(e.values()),'prior_sum',[e[k]for k,_ in params])
    e=f.block('product',params+[('i','usize')]);ip=f.calc('int.div.checked',e['i'],f.c(33,'usize'),typ='usize');ih=f.calc('int.rem.checked',e['i'],f.c(33,'usize'),typ='usize')
    wp=f.load(e['model'],f.calc('int.add.checked',f.c(1184,'usize'),f.calc('int.mul.checked',ip,f.c(8,'usize'),typ='usize'),typ='usize'))
    wh=f.load(e['model'],f.calc('int.add.checked',f.c(1448,'usize'),f.calc('int.mul.checked',ih,f.c(8,'usize'),typ='usize'),typ='usize'))
    f.store(e['scratch'],f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize'),f.call('mul64',(wp,wh)))
    f.jump('products',[e[k]for k,_ in params]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')])
    e=f.block('prior_sum',params);e['s0']=raw_sum(f,e,0,N);f.env=e
    e=owned_guard(f,good_scalar(f,e['s0'],f.c(0x3d70000000000000),f.c(0x40a0000000000000)))
    normal_params=[(k,f.types[v])for k,v in e.items()]
    f.jump('normalize',list(e.values())+[f.c(0,'usize')])
    e=f.block('normalize',normal_params+[('i','usize')]);f.branch(f.cmp('lt',e['i'],f.c(N,'usize')),'half',list(e.values()),'verify',[e[k]for k,_ in normal_params])
    e=f.block('half',normal_params+[('i','usize')]);offset=f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize')
    value=f.call('mul64',(f.call('gp_div_normal',(f.load(e['scratch'],offset),e['s0'])),f.c(HALF)))
    f.store(e['scratch'],offset,value);f.store(e['scratch'],f.calc('int.add.checked',offset,f.c(N*8,'usize'),typ='usize'),value)
    f.jump('normalize',[e[k]for k,_ in normal_params]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')])
    e=f.block('verify',normal_params)
    e=owned_guard(f,local_scan(f,e,0,Q,f.c(959 << 52),f.c(ONE)))
    e=owned_guard(f,mass_sum_good(f,raw_sum(f,e,0,Q)))
    commit(f,e,f.c(0),f.c(0),f.c(0),f.c(ONE),f.c(HALF),e['s0'])
    endings(f);return f.finish()


def step():
    f=Function('gp_step',[('model','readbuf'),('state','readbuf'),('ctl','readbuf'),('out','mutbuf')],['u32'],('alloc','read','write','trap'))
    e=prepare_common(f,True)
    e=f.guard(f.land(f.cmp('eq',f.load(e['state'],0),f.c(STATE_MAGIC)),
                    f.cmp('eq',f.load(e['state'],8),f.c(1)),
                    f.cmp('eq',f.load(e['state'],24),f.c(64)),
                    f.cmp('eq',f.load(e['state'],120),f.c(1)),
                    f.cmp('eq',f.load(e['state'],152),f.c(0)),
                    f.call('gp_equal_words',(e['state'],e['model'],f.c(32,'usize'),f.c(32,'usize'),f.c(4,'usize')),'bool')))
    e['t']=f.load(e['state'],16);e['hist']=f.load(e['state'],64);e['seq']=f.load(e['state'],80);e['x']=f.load(e['ctl'],24);f.env=e
    e=f.guard(f.land(f.cmp('lt',e['t'],f.c(64)),f.cmp('lt',e['seq'],f.c((1 << 64)-1)),f.cmp('le',e['x'],f.c(1)),
                    f.cmp('eq',f.load(e['ctl'],16),e['t']),f.cmp('eq',f.load(e['ctl'],40),e['seq']),
                    f.cmp('eq',f.load(e['ctl'],32),f.load(e['state'],72))))
    e=f.guard(f.cmp('lt',e['hist'],f.calc('int.shl.checked',f.c(1),e['t'])))
    e['low']=f.calc('int.shl.checked',f.calc('int.sub.checked',f.c(959),f.calc('int.mul.checked',e['t'],f.c(14))),f.c(52));f.env=e
    e=f.guard(f.land(f.call('gp_scan_range',(e['state'],f.c(MASS,'usize'),f.c(Q,'usize'),e['low'],f.c(ONE)),'bool'),
                    good_scalar(f,f.load(e['state'],128),f.c(1 << 52),f.c(ONE+16384)),
                    good_scalar(f,f.load(e['state'],136),f.c(1 << 52),f.c(ONE+16384)),
                    good_scalar(f,f.load(e['state'],144),f.c(0x3d70000000000000),f.c(0x40a0000000000000))))
    e=allocate(f,e)
    f.call('gp_copy_words',(e['state'],e['scratch'],f.c(MASS,'usize'),f.c(TREE,'usize'),f.c(Q,'usize')),None)
    e=owned_guard(f,mass_sum_good(f,f.call('gp_pairwise',(e['scratch'],f.c(TREE,'usize'),f.c(Q,'usize')))))
    params=[(k,f.types[v])for k,v in e.items()]
    f.jump('forward',list(e.values())+[f.c(0,'usize')])
    e=f.block('forward',params+[('i','usize')]);f.branch(f.cmp('lt',e['i'],f.c(N,'usize')),'node',list(e.values()),'reduce',[e[k]for k,_ in params])
    e=f.block('node',params+[('i','usize')]);offset=f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize')
    ip=f.calc('int.div.checked',e['i'],f.c(33,'usize'),typ='usize');ih=f.calc('int.rem.checked',e['i'],f.c(33,'usize'),typ='usize')
    p=f.load(e['model'],f.calc('int.add.checked',f.c(128,'usize'),f.calc('int.mul.checked',ip,f.c(8,'usize'),typ='usize'),typ='usize'))
    pn=f.load(e['model'],f.calc('int.add.checked',f.c(392,'usize'),f.calc('int.mul.checked',ip,f.c(8,'usize'),typ='usize'),typ='usize'))
    h=f.load(e['model'],f.calc('int.add.checked',f.c(656,'usize'),f.calc('int.mul.checked',ih,f.c(8,'usize'),typ='usize'),typ='usize'))
    hn=f.load(e['model'],f.calc('int.add.checked',f.c(920,'usize'),f.calc('int.mul.checked',ih,f.c(8,'usize'),typ='usize'),typ='usize'))
    minus=f.load(e['state'],f.calc('int.add.checked',f.c(MASS,'usize'),offset,typ='usize'))
    plus=f.load(e['state'],f.calc('int.add.checked',f.c(MASS+N*8,'usize'),offset,typ='usize'))
    nm=f.call('gp_predict_minus',(minus,plus,h,hn,e['t']));np=f.call('gp_predict_minus',(plus,minus,h,hn,e['t']))
    plus_obs=f.cmp('eq',e['x'],f.c(1));em=f.op('select',(plus_obs,pn,p),'u64');ep=f.op('select',(plus_obs,p,pn),'u64')
    f.store(e['scratch'],offset,f.call('mul64',(nm,em)))
    f.store(e['scratch'],f.calc('int.add.checked',offset,f.c(N*8,'usize'),typ='usize'),f.call('mul64',(np,ep)))
    forecast=f.call('add64',(f.call('mul64',(np,p)),f.call('mul64',(nm,pn))))
    f.store(e['scratch'],f.calc('int.add.checked',offset,f.c(FORECAST,'usize'),typ='usize'),forecast)
    f.jump('forward',[e[k]for k,_ in params]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')])
    e=f.block('reduce',params);e['evidence']=raw_sum(f,e,0,Q);e['forecast']=raw_sum(f,e,FORECAST,N);f.env=e
    e=owned_guard(f,f.land(good_scalar(f,e['evidence'],f.c(1 << 52),f.c(ONE+16384)),
                           good_scalar(f,e['forecast'],f.c(1 << 52),f.c(ONE+16384))))
    nparams=[(k,f.types[v])for k,v in e.items()]
    f.jump('normalize',list(e.values())+[f.c(0,'usize')])
    e=f.block('normalize',nparams+[('i','usize')]);f.branch(f.cmp('lt',e['i'],f.c(Q,'usize')),'divide',list(e.values()),'verify',[e[k]for k,_ in nparams])
    e=f.block('divide',nparams+[('i','usize')]);offset=f.calc('int.mul.checked',e['i'],f.c(8,'usize'),typ='usize')
    value=f.call('gp_div_normal',(f.load(e['scratch'],offset),e['evidence']));f.store(e['scratch'],offset,value)
    f.jump('normalize',[e[k]for k,_ in nparams]+[f.calc('int.add.checked',e['i'],f.c(1,'usize'),typ='usize')])
    e=f.block('verify',nparams);low_next=f.calc('int.sub.checked',e['low'],f.c(14 << 52))
    e=owned_guard(f,local_scan(f,e,0,Q,low_next,f.c(ONE)))
    e=owned_guard(f,mass_sum_good(f,raw_sum(f,e,0,Q)))
    history=f.calc('bit.or',e['hist'],f.calc('int.shl.checked',e['x'],e['t']))
    commit(f,e,f.calc('int.add.checked',e['t'],f.c(1)),history,
           f.calc('int.add.checked',e['seq'],f.c(1)),e['evidence'],e['forecast'],f.load(e['state'],144))
    endings(f);return f.finish()


def render():
    raw=(ROOT/'ORIGINAL_R50_SCALAR_REFERENCE.hepta').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ORIGINAL_SHA:
        raise ValueError('fixed original scalar source bytes differ')
    scalar=raw.decode('ascii').split('\n',2)[2]
    # Core explicit exports are scalar-only. The closed native byte manifest,
    # not the Core scalar-export declaration, exposes the two borrowed entries.
    head='hia-asm.v1 hepta.hia.program.v9 gaussian_fixed_pairwise_r2\n'
    return head+scalar+'\n'+division()+pairwise()+scan_range()+equal_words()+copy_within()+copy_words()+prediction()+model_valid()+seed()+step()


if __name__ == '__main__':
    text=render()
    destination=ROOT/'hia_binary64_gaussian_pairwise_reference.hepta'
    destination.write_text(text,encoding='ascii')
    result={'schema':'gaussian-pairwise.source-materialization.r2',
            'source_bytes':len(text.encode('ascii')),'source_sha256':hashlib.sha256(text.encode('ascii')).hexdigest(),
            'official_parse_calls':0,'compiler_calls':0,'core_vm_calls':0,'native_calls':0,
            'note':'Source rendering only; no correctness or refinement qualification.'}
    (ROOT/'MATERIALIZATION.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,sort_keys=True))
