"""Exact factored full-belief value program over original fee/control nodes."""
import hashlib
import struct
from fractions import Fraction as F
import io_tools as io
import quantize


class Circuit:
    def __init__(self,machine,roots,counts):
        self.machine,self.counts=machine,counts
        self.nodes={}
        for root in roots:self.build(root['state'],F(root['fee']))
        self.ordered=sorted(self.nodes)
        self.ids={key:index for index,key in enumerate(self.ordered)}
        self.cache={}

    def build(self,index,fee):
        token=(index,fee)
        if token in self.nodes:return
        assert len(self.nodes)<512
        state=self.machine.world['states'][index]
        groups=self.machine.terminals(index,fee)
        terminal={action:tuple(vectors[0]) for action,vectors in groups.items()}
        assert set(terminal)=={0,4,5} and all(len(v)==33 for v in terminal.values())
        branches={}
        for action in (1,2,3):
            if not self.machine.world['masks'][index][action]:continue
            entries=[]
            for child,cost,emission in self.machine.branches(index,action):
                next_fee=self.machine.checked(fee+cost)
                assert 0<=next_fee<=2
                assert self.machine.world['states'][child]['tick']==state['tick']+1
                self.build(child,next_fee)
                entries.append(((child,next_fee),tuple(emission)))
            assert all(sum(e[j] for _,e in entries)==1 for j in range(33))
            branches[action]=entries
        self.nodes[token]=dict(tick=state['tick'],terminal=terminal,branches=branches)
        self.counts['compiled_control_nodes']+=1
        self.counts['compiled_control_edges']+=sum(map(len,branches.values()))

    def reset_cache(self):
        self.cache.clear()

    def values(self,index,fee,depth,q):
        self.counts['factored_query_calls']+=1
        assert self.counts['factored_query_calls']<=12000
        token=(index,fee)
        node=self.nodes[token]
        assert 0<=depth<=6-node['tick'] and len(q)==33 and all(x>=0 for x in q)
        identity=(token,depth,q)
        if identity in self.cache:
            self.counts['factored_cache_hits']+=1
            return self.cache[identity]
        mass=self.machine.checked(sum(q,F(0)))
        assert 0<=mass<=1
        actions={0,4,5}|(set(node['branches']) if depth else set())
        if not mass:
            self.counts['factored_zero_mass_queries']+=1
            answer={action:F(0) for action in actions}
        else:
            answer={action:self.machine.dot(q,vector) for action,vector in node['terminal'].items()}
            if depth and node['branches']:
                predicted=self.machine.advance(q,node['tick'])
                assert sum(predicted,F(0))==mass
                for action,branches in node['branches'].items():
                    value=-self.machine.cost*mass
                    branch_mass=F(0)
                    for (child,next_fee),emission in branches:
                        self.counts['factored_emission_products']+=33
                        next_q=tuple(self.machine.checked(x*y) for x,y in zip(predicted,emission))
                        branch_mass+=sum(next_q,F(0))
                        child_values=self.values(child,next_fee,depth-1,next_q)
                        value+=max(child_values.values())
                    assert branch_mass==mass
                    answer[action]=self.machine.checked(value)
            assert all(-24*mass<=value<=mass for value in answer.values())
        assert set(answer)==actions
        self.cache[identity]=answer
        self.counts['factored_query_completions']+=1
        return answer

    def export(self,writer):
        """Export every primitive parameter; no input-selected pruning."""
        groups=[];indices={};parameters=[]
        exact=hashlib.sha256(b'HEPTA-FACTORED-EXACT-V1\0')
        exact_bytes=len(b'HEPTA-FACTORED-EXACT-V1\0')
        stats=dict(scalars=0,maximum_numerator_bits=0,maximum_denominator_bits=0,
            above512=0,exact_enclosure_checks=0)
        def add(key,kind,shape,values):
            nonlocal exact_bytes
            if key in indices:return indices[key]
            values=tuple(values)
            group=dict(kind=kind,shape=shape,offset=len(parameters),scalars=len(values))
            header=io.encoded(group)
            exact.update(b'G'+struct.pack('>I',len(header))+header)
            exact_bytes+=5+len(header)
            for value in values:
                value=self.machine.checked(value)
                assert -24<=value<=1
                if kind in ('transition','emission','cost'):assert value>=0
                word=quantize.fraction_binary(value)
                exact.update(word);exact_bytes+=len(word)
                lower,upper=quantize.interval(value)
                assert F(lower,1<<48)<=value<=F(upper,1<<48)
                parameters.append((lower,upper))
                n,d=abs(value.numerator).bit_length(),value.denominator.bit_length()
                stats['maximum_numerator_bits']=max(stats['maximum_numerator_bits'],n)
                stats['maximum_denominator_bits']=max(stats['maximum_denominator_bits'],d)
                stats['above512']+=max(n,d)>512
                stats['exact_enclosure_checks']+=1
            result=len(groups)
            groups.append(group);indices[key]=result
            return result
        transitions=[add(('transition',tick),'transition',[33,33],(x for row in matrix for x in row))
            for tick,matrix in enumerate(self.machine.transition)]
        cost=add(('cost',),'cost',[1],[self.machine.cost])
        nodes=[]
        for token in self.ordered:
            index,fee=token;node=self.nodes[token]
            terminal=add(('terminal',node['tick'],fee),'terminal',[3,33],
                (x for action in (0,4,5) for x in node['terminal'][action]))
            edges={}
            for action,branches in sorted(node['branches'].items()):
                edges[str(action)]=[dict(child=self.ids[child],
                    emission=add(('emission',emission),'emission',[33],emission))
                    for child,emission in branches]
            state_body=io.encoded(self.machine.world['states'][index])
            row=dict(state=index,fee=str(fee),tick=node['tick'],terminal=terminal,
                observable_state_sha256=hashlib.sha256(state_body).hexdigest(),
                legal_mask=sum(1<<a for a,x in enumerate(self.machine.world['masks'][index]) if x),
                terminal_action_order=[0,4,5],branches=edges)
            assert len(io.encoded(row))<=1024
            nodes.append(row)
        assert len(nodes)<=512 and sum(g['kind']=='emission' for g in groups)<=24
        assert len(parameters)<=58015
        raw=struct.pack('<8sII',b'HPTFCQ48',len(parameters),48)
        raw+=b''.join(struct.pack('<qq',*pair) for pair in parameters)
        assert len(raw)<=928256
        parameter_pin=writer('PARAMETERS.q48le',raw,binary=True)
        stats['scalars']=len(parameters)
        self.counts['exported_primitive_scalars']=len(parameters)
        self.counts['exact_primitive_Q48_enclosure_checks']=len(parameters)
        output=dict(schema='hepta-factored-value-program-v1',completed=True,
            dimensions=33,deadline_tick=6,scale=1<<48,coefficient_bound=[-24,1],
            normalized_input=False,root_mass_contract='nonnegative33 entries, sum1; child q unnormalized',
            cost=cost,transitions=transitions,groups=groups,nodes=nodes,
            parameters=dict(file='PARAMETERS.q48le',**parameter_pin),
            exact_parameter_stream_sha256=exact.hexdigest(),exact_parameter_stream_bytes=exact_bytes,
            exact_parameter_statistics=stats,
            exact_stream_definition='HEPTA-FACTORED-EXACT-V1 NUL; groups in serialized order: G,u32BE canonical metadata length,metadata; each value canonical sign/numlen/denlen/Fraction magnitude as alpha v2',
            all_reachable_control_nodes_exported=True,all_primitive_parameters_exported=True,
            original_E6_weights_changed=False,
            evaluation='q dot terminal; continuation -c sum(q)+sum_y max child(qT times emission); no posterior division',
            native_status='new factorized ABI not yet qualified; old width<=1 child-q contract does not apply')
        assert len(io.encoded(output))<=3*1024**2
        return output
