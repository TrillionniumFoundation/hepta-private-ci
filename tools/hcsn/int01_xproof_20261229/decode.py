"""Read only the fixed local numerical kernel. No object is loaded or executed."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import os
import re
import struct
import subprocess

ELF='0e44cf874c9d1a246cfe5390457887d8f1fede1cc41b061aa53f6c38200769e8'
TEXT='8f47e9903a6235cc2be0b98e9abb695683b7b558aa16600e62013c4513979d47'
START=0x1020
END=0x3ef3
ABI='temporal_v2_step_be'
OUT=Path(__file__).resolve().parents[3]/'research/hcsn_int01_xproof_20261229'


def need(ok,message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def kernel(path):
    raw=path.read_bytes()
    need(len(raw)==21920 and sha(raw)==ELF,'pinned local ELF')
    need(raw[:7]==b'\x7fELF\x02\x01\x01' and struct.unpack_from('<HH',raw,16)==(3,62),'ELF64 LE x86-64')
    ph,sh=struct.unpack_from('<QQ',raw,32)
    a,b,c,d,e=struct.unpack_from('<5H',raw,54)
    need((a,b,c)==(56,7,64),'headers')
    loads=[struct.unpack_from('<IIQQQQQQ',raw,ph+i*a) for i in range(b)]
    executable=[p for p in loads if p[0]==1 and p[1]&1]
    need(len(executable)==1 and executable[0][1:7]==(5,4096,4096,4096,END-4096,END-4096),'RX image')
    table=[struct.unpack_from('<IIQQQQIIQQ',raw,sh+i*c) for i in range(d)]
    def chunk(row):
        return raw[row[4]:row[4]+row[5]]
    names=chunk(table[e])
    def name(buf,offset):
        return buf[offset:buf.index(0,offset)].decode()
    by={name(names,r[0]):r for r in table}
    need(by['.text'][3:6]==(START,START,END-START),'text')
    dyn=chunk(by['.dynsym'])
    strings=chunk(by['.dynstr'])
    public=[s for s in struct.iter_unpack('<IBBHQQ',dyn) if name(strings,s[0])==ABI]
    need(len(public)==1 and public[0][1]==18 and table[public[0][3]]==by['.text'],'public function')
    relocs=[]
    for row in table:
        if row[1] in (4,9):
            need(row[1]==4,'RELA only')
            relocs.extend(struct.iter_unpack('<QQq',chunk(row)))
    need(len(relocs)==1 and relocs[0][0]==0x4ff8 and relocs[0][1]&0xffffffff==7,'no text relocations')
    return chunk(by['.text']),public[0][4]


# Each table key is a complete fixed instruction or the prefix of exactly one immediate field.
FIXED={
'55':'push rbp','4889e5':'mov rbp,rsp','4c8b9c2400000000':'mov r11,[rsp+0x0]',
'4839c8':'cmp rax,rcx','400f94c0':'sete al','4821c8':'and rax,rcx','4885c0':'test rax,rax',
'4839d1':'cmp rcx,rdx','4829ca':'sub rdx,rcx','4c39da':'cmp rdx,r11','4801c8':'add rax,rcx',
'488b8000000000':'mov rax,[rax+0x0]','480fc8':'bswap rax','48f7d0':'not rax','4809c8':'or rax,rcx',
'400f96c0':'setbe al','400f95c0':'setne al','4c39d9':'cmp rcx,r11','48d3e8':'shr rax,cl',
'48d3e0':'shl rax,cl','48f7e1':'mul rcx','4885d2':'test rdx,rdx','4829c8':'sub rax,rcx',
'400f92c0':'setb al','480fc9':'bswap rcx','48898800000000':'mov [rax+0x0],rcx',
'49898200000000':'mov [r10+0x0],rax','c9':'leave','c3':'ret','0f0b':'ud2',
'4889f8':'mov rax,rdi','4889f0':'mov rax,rsi','4889d0':'mov rax,rdx','4889c8':'mov rax,rcx',
'4885c9':'test rcx,rcx','4801d1':'add rcx,rdx','4839c1':'cmp rcx,rax',
'48c1e020':'shl rax,0x20','48c1e820':'shr rax,0x20'}
DISP={
'4889b5':'mov [rbp{:+#x}],rsi','488b87':'mov rax,[rdi{:+#x}]','488985':'mov [rbp{:+#x}],rax',
'488b85':'mov rax,[rbp{:+#x}]','488b8d':'mov rcx,[rbp{:+#x}]','488b95':'mov rdx,[rbp{:+#x}]',
'4c8b95':'mov r10,[rbp{:+#x}]','488dbd':'lea rdi,[rbp{:+#x}]','488db5':'lea rsi,[rbp{:+#x}]',
'4881ec':'sub rsp,{:#x}'}
IMM={'48b8':'movabs rax,{:#x}','49bb':'movabs r11,{:#x}','48ba':'movabs rdx,{:#x}'}
BRANCH={'e9':'jmp','e8':'call','0f84':'je','0f87':'ja','0f82':'jb','0f83':'jae','0f85':'jne','0f86':'jbe'}


@dataclass(frozen=True)
class Word:
    address:int
    size:int
    text:str


def decode(raw):
    need(sha(raw)==TEXT and len(raw)==END-START,'fixed temporal kernel only')
    table=[(bytes.fromhex(code),kind,text) for kind,group in
           [('fixed',FIXED),('disp',DISP),('imm',IMM),('branch',BRANCH)] for code,text in group.items()]
    for i,(prefix,_,_) in enumerate(table):
        need(sum(prefix.startswith(p) for p,k,t in table)==1,'ambiguous restricted decoder')
    out=[]
    offset=0
    while offset<len(raw):
        op=next((z for z in table if raw.startswith(z[0],offset)),None)
        need(op is not None,('unknown word',offset+START))
        prefix,kind,text=op
        begin=offset
        offset+=len(prefix)
        if kind!='fixed':
            width=8 if kind=='imm' else 4
            val=int.from_bytes(raw[offset:offset+width],'little',signed=kind!='imm')
            offset+=width
            need(offset<=len(raw),'short instruction')
            text=(text+' '+hex(START+offset+val)) if kind=='branch' else text.format(val)
        out.append(Word(START+begin,offset-begin,text))
    return out


def cross(path,words):
    kernel(path)
    # A diagnostic second decoding only. The translation pass consumes decode() directly.
    version=subprocess.check_output(['objdump','--version'],text=True).splitlines()[0]
    raw=subprocess.check_output(['objdump','-d','-j','.text','-M','intel','--insn-width=15',str(path.resolve())],
                                env=dict(os.environ,LC_ALL='C'),text=True)
    rows=[]
    for row in raw.splitlines():
        m=re.fullmatch(r'\s*([0-9a-f]+):\t([0-9a-f ]+)\t(.*)',row)
        if m is None:
            continue
        off,code,text=m.groups()
        text=' '.join(text.split()).replace('QWORD PTR ','').removeprefix('rex ')
        text=re.sub(r'^([a-z]+) ([0-9a-f]+) <.*>$',r'\1 0x\2',text)
        rows.append(Word(int(off,16),len(bytes.fromhex(code)),text))
    for own,other in zip(words,rows,strict=True):
        need(own==other,('decoder disagreement',own,other))
    return version
