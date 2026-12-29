"""Match the fixed kernel against typed SSA. No producer layout code is used."""
from collections import Counter
from decode import Word,START,END,need


def slot(n):
    need(n>0 and n%8==0,'stack alignment')
    return f'[rbp-{n:#x}]'


class Match:
    def __init__(self,p,words,export):
        self.p=p
        self.words=words
        self.export=export
        self.pos=0
        self.labels={}
        self.targets=[]
        self.ops={}
        self.control={}
        self.cover={}
        self.slots={}
        self.moves=[]
        self.addr=8
        for name,t in p.types.items():
            n=2 if t in ('readbuf','mutbuf') else 1
            self.addr+=n*8
            self.slots[name]=[self.addr-i*8 for i in range(n)]
        self.temp=max(len(self.flatten(args)) for args in p.args.values())
        self.first=self.addr+self.temp*8
        need(self.addr==2832 and self.first==2968<3024,'known frame')

    def flatten(self,names):
        return [s for k in names for s in self.slots[k]]

    def pc(self):
        return self.words[self.pos].address if self.pos<len(self.words) else END

    def mark(self,label):
        need(label not in self.labels,'duplicate block')
        self.labels[label]=self.pc()

    def match(self,*expected):
        for e in expected:
            actual=self.words[self.pos]
            need(actual.text==e,('layout mismatch',hex(actual.address),e,actual.text))
            self.pos+=1

    def jump(self,kind,label):
        w=self.words[self.pos]
        parts=w.text.split()
        need(len(parts)==2 and parts[0]==kind,('branch type',w))
        self.targets.append((w.address,label,int(parts[1],16)))
        self.pos+=1

    def range(self,tag,before):
        need(self.pos>before and tag not in self.cover,'span')
        self.cover[tag]=(before,self.pos)

    def read(self,k,reg='rax',field=0):
        self.match('mov '+reg+','+slot(self.slots[k][field]))

    def save(self,k):
        self.match('mov '+slot(self.slots[k][0])+',rax')

    def op(self,row):
        start=self.pos
        args=row.args
        o=row.op
        trap='trap'
        if o=='const':
            self.match(f'movabs rax,{row.imm:#x}')
        elif o=='buffer.len':
            self.read(args[0],field=1)
        elif o.startswith('buffer.'):
            self.read(args[0],'rdx',1)
            self.read(args[1],'rcx')
            self.match('cmp rcx,rdx')
            self.jump('ja',trap)
            self.match('sub rdx,rcx','movabs r11,0x8','cmp rdx,r11')
            self.jump('jb',trap)
            self.read(args[0])
            self.match('add rax,rcx')
            if o=='buffer.load.u64.be':
                self.match('mov rax,[rax+0x0]','bswap rax')
            else:
                need(o=='buffer.store.u64.be','known memory operation')
                self.read(args[2],'rcx')
                self.match('bswap rcx','mov [rax+0x0],rcx')
        elif o=='select':
            self.read(args[0])
            self.match('test rax,rax')
            self.jump('jne',row.dest+'-true')
            self.read(args[2])
            self.save(row.dest)
            self.jump('jmp',row.dest+'-end')
            self.mark(row.dest+'-true')
            self.read(args[1])
            self.save(row.dest)
            self.mark(row.dest+'-end')
        elif o=='bit.not':
            self.read(args[0])
            self.match('not rax')
        else:
            self.read(args[0])
            self.read(args[1],'rcx')
            rule=o.split('.')[1]
            if o.startswith('compare.'):
                kind={'lt':'b','eq':'e','ne':'ne','le':'be'}[rule]
                self.match('cmp rax,rcx','movabs rax,0x0','set'+kind+' al')
            elif rule in ('and','or'):
                self.match(rule+' rax,rcx')
            elif rule in ('shl','shr'):
                self.match('movabs r11,0x40','cmp rcx,r11')
                self.jump('jae',trap)
                self.match(rule+' rax,cl')
            elif rule in ('add','sub'):
                self.match(rule+' rax,rcx')
                if o.endswith('.checked'):
                    self.jump('jb',trap)
            else:
                need(o=='int.mul.checked','integer operation')
                self.match('mul rcx','test rdx,rdx')
                self.jump('jne',trap)
        if row.dest!='_' and o!='select':
            self.save(row.dest)
        self.ops[row.line]=(row,start,self.pos)
        self.range('op'+str(row.line),start)

    def edge(self,block,edge):
        target,names=edge
        if target is None:
            self.match('mov r10,[rbp-0x8]')
            self.read(names[0])
            self.match('mov [r10+0x0],rax','leave','ret')
            return
        src=self.flatten(names)
        dst=self.flatten(self.p.args[target])
        tmp=[self.first-j*8 for j in range(len(src))]
        need(len(src)==len(set(dst))==len(tmp) and not set(src+dst)&set(tmp),'parallel copy')
        # Distinct symbolic tokens for the old slots detect clobbering through the self edge.
        memory={s:s for s in src}
        for sources,targets in [(src,tmp),(tmp,dst)]:
            for x,y in zip(sources,targets,strict=True):
                self.match(f'mov rax,{slot(x)}',f'mov {slot(y)},rax')
                memory[y]=memory[x]
        need([memory[y] for y in dst]==src,'simultaneous transfer')
        self.moves.append((block,target,len(src)))
        self.jump('jmp',target)

    def term(self,block):
        start=self.pos
        cond,targets=self.p.edges[block]
        if cond is not None:
            self.read(cond)
            self.match('test rax,rax')
            self.jump('je',block+'-else')
        self.edge(block,targets[0])
        if cond is not None:
            self.mark(block+'-else')
            self.edge(block,targets[1])
        line=self.p.control[block][0]
        self.control[line]=(block,start,self.pos)
        self.range('term'+str(line),start)

    def frame(self,size):
        self.match('push rbp','mov rbp,rsp',f'sub rsp,{size:#x}','mov r11,[rsp+0x0]')

    def wrapper(self):
        begin=self.pos
        self.mark('abi')
        need(self.pc()==self.export,'dynamic symbol entry')
        self.frame(48)
        for i,r in enumerate(['rdi','rsi','rdx','rcx']):
            self.match('mov rax,'+r,'mov '+slot(48-i*8)+',rax')
        for a in [48,32]:
            self.match('mov rcx,'+slot(a-8),'movabs rdx,0x28','cmp rcx,rdx')
            self.jump('ja','length')
            self.match('mov rax,'+slot(a),'test rcx,rcx')
            self.jump('je','empty'+str(a))
            self.match('test rax,rax')
            self.jump('je','null')
            self.match('add rax,rcx')
            self.jump('jb','overflow')
            self.mark('empty'+str(a))
        self.match('mov rcx,[rbp-0x28]','test rcx,rcx')
        self.jump('je','ready')
        self.match('mov rdx,[rbp-0x18]','test rdx,rdx')
        self.jump('je','ready')
        self.match('mov rax,[rbp-0x30]','add rax,rcx','mov rcx,[rbp-0x20]','cmp rax,rcx')
        self.jump('jbe','ready')
        self.match('add rcx,rdx','mov rax,[rbp-0x30]','cmp rcx,rax')
        self.jump('jbe','ready')
        self.jump('jmp','alias')
        self.mark('ready')
        self.match('lea rdi,[rbp-0x30]','lea rsi,[rbp-0x8]')
        self.jump('call','kernel')
        self.match('mov rax,[rbp-0x8]','shl rax,0x20','shr rax,0x20','leave','ret')
        for status,label in enumerate(['length','null','overflow','alias'],1):
            self.mark(label)
            self.match(f'movabs rax,{status<<32:#x}','leave','ret')
        self.range('wrapper',begin)

    def check(self):
        self.mark('kernel')
        self.frame(3024)
        self.match('mov [rbp-0x8],rsi')
        for i,index in enumerate(self.flatten(self.p.args['entry'])):
            self.match(f'mov rax,[rdi+{8*i:#x}]',f'mov {slot(index)},rax')
        self.jump('jmp','entry')
        self.range('prologue',0)
        for key,rows in self.p.code.items():
            self.mark(key)
            for row in rows:
                self.op(row)
            self.term(key)
        self.mark('trap')
        start=self.pos
        self.match('call 0x1010','ud2')
        self.range('trap',start)
        self.wrapper()
        need(self.pos==len(self.words) and self.words[-1].address+self.words[-1].size==END,'end')
        need([i for a,b in self.cover.values() for i in range(a,b)]==list(range(len(self.words))),'full coverage')
        for addr,label,target in self.targets:
            need(target==self.labels[label],('branch destination',addr,label,target))
        need(len(self.ops)==295 and len(self.control)==13,'all SSA sites')
        return self

    def summary(self):
        sections={}
        for name,(lo,hi) in self.cover.items():
            kind='operators' if name.startswith('op') else 'terminators' if name.startswith('term') else name
            fields=sections.setdefault(kind,Counter())
            fields.update(words=hi-lo,bytes=sum(r.size for r in self.words[lo:hi]))
        return dict(sections=sections,frame_bytes=3024,abi_frame=48,ssa_words=(self.addr-8)//8,
                    branch_scratch_words=self.temp,moved_words=sum(m for _,_,m in self.moves),
                    checked_targets=len(self.targets),trap_guards=sum(k=='trap' for _,k,_ in self.targets),
                    entries={k:self.labels[k] for k in ['kernel',*self.p.code,'trap','abi']})
