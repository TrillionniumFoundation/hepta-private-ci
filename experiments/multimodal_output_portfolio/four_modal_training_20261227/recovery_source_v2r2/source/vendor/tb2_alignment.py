"""Exact finite byte-Levenshtein label proposal on at most four input positions."""

def propose(incumbent,target,selected,*,retain_partial):
    if (type(incumbent) is not bytes or type(target) is not bytes
        or max(len(incumbent),len(target))>63 or type(selected) is not tuple
        or not 1<=len(selected)<=4 or selected!=tuple(sorted(set(selected)))
        or any(type(j) is not int or not 0<=j<len(incumbent) or not 33<=incumbent[j]<=126 for j in selected)):
        raise ValueError('Fixed input length and original first-four missing ASCII slots')
    incumbent.decode('utf-8','strict');target.decode('utf-8','strict')
    n,m=len(incumbent),len(target);hidden=set(selected)
    dp=[list(range(m+1))];back=[[None]+[('insert',None)]*m]
    try:
        for i,old in enumerate(incumbent,1):
            allowed=tuple(range(33,127)) if i-1 in hidden else (old,)
            row=[i];links=[('delete',old)]
            for j,y in enumerate(target,1):
                match=y if y in allowed else old
                # Tie order: diagonal, deletion, insertion; retain the old byte
                # whenever a nonmatching/deleted source position is arbitrary.
                opts=((dp[-1][j-1]+(match!=y),0,'diagonal',match),
                      (dp[-1][j]+1,1,'delete',old),(row[-1]+1,2,'insert',None))
                best=min(opts,key=lambda x:(x[0],x[1]))
                row.append(best[0]);links.append((best[2],best[3]))
            dp.append(row);back.append(links)
        output=list(incumbent);i=n;j=m;trace=[]
        while i or j:
            op,ch=back[i][j];trace.append((i,j,op,ch))
            if op=='diagonal':output[i-1]=ch;i-=1;j-=1
            elif op=='delete':output[i-1]=ch;i-=1
            elif op=='insert':j-=1
            else:raise RuntimeError('Finite alignment transition')
        raw=bytes(output);raw.decode('utf-8','strict')
        if (len(raw)!=n or any(raw[k]!=incumbent[k] for k in range(n) if k not in hidden)
            or any(not 33<=raw[k]<=126 for k in selected)):
            raise RuntimeError('Labels left the admitted finite output family')
        return {'incumbent':incumbent,'target':target,'selected_positions':selected,
            'proposed_bytes':raw,'labels':tuple(raw[j] for j in selected),
            'minimum_distance':dp[n][m],'table':tuple(tuple(r) for r in dp),
            'backpointers':tuple(tuple(r) for r in back),'traceback':tuple(trace),
            'same_text_across_physical_paths_enforced':False,
            'only_a_finite_label_proposal_not_shared_parameter_realizability':True}
    except BaseException as e:
        retain_partial({'incumbent':incumbent,'target':target,'selected':selected,
            'completed_rows':tuple(tuple(r) for r in dp),'back':tuple(tuple(r) for r in back),
            'error':(type(e).__name__,str(e))});raise
