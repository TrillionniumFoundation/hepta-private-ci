"""Check finite saved integer/Fraction table relations, never call a scorer.

This is a new saved-data verification workload, not a claim that an old codec
returned 94 scores. All target arguments come from the already retained old
release; no target file, model, decoder, CE or numerical VJP is executed.
"""
from fractions import Fraction

ASCII=tuple(range(33,127))


def text_table(args, table, gate):
    outputs,target,pos=args
    if type(outputs) is not tuple or len(outputs)!=94 or type(pos) is not int:
        raise ValueError('Complete original table request')
    def decoded(x):
        if (type(x) is not tuple or len(x)!=3 or x[0] is not True or x[2]!='ok'
                or type(x[1]) is not tuple or len(x[1])>63
                or any(type(c) is not int or not 0<=c<=255 for c in x[1])):
            raise ValueError('Bounded complete original decoder return')
        bytes(x[1]).decode('utf-8','strict')
        return x[1]
    values=tuple(decoded(x) for x in outputs);target=decoded(target);base=values[0]
    gate('saved_full94_one_byte_domain',0<=pos<len(base) and all(
        len(v)==len(base) and v[pos]==c and v[:pos]==base[:pos] and v[pos+1:]==base[pos+1:]
        for c,v in zip(ASCII,values)),{})
    def rows(saved,left,right):
        if (type(saved) is not tuple or len(saved)!=len(left)+1
                or any(type(r) is not tuple or len(r)!=len(right)+1 for r in saved)
                or saved[0]!=tuple(range(len(right)+1))):
            raise ValueError('Complete saved finite DP rectangle')
        for i,c in enumerate(left,1):
            if saved[i][0]!=i:raise ValueError('Original DP boundary')
            for j,d in enumerate(right,1):
                value=saved[i][j]
                if type(value) is not int or value!=min(saved[i][j-1]+1,saved[i-1][j]+1,
                                                     saved[i-1][j-1]+(c!=d)):
                    raise ValueError('Every original saved DP cell relation')
        return saved[-1]
    pre=rows(table['prefix_rows'],base[:pos],target)
    rev=rows(table['suffix_reverse_rows'],tuple(reversed(base[pos+1:])),tuple(reversed(target)))
    m=len(target);suf=tuple(rev[m-j] for j in range(m+1))
    deletes=tuple(pre[j]+1+suf[j] for j in range(m+1))
    diagonals=tuple(pre[j]+suf[j+1] for j in range(m))
    d=table['distances'];den=max(1,len(base),m)
    gate('all94_saved_distance_and_quality_relations',type(d) is tuple and len(d)==94
        and all(type(x) is int and 0<=x<=den and x==min((min(deletes),*(
            diagonals[j]+(c!=target[j]) for j in range(m)))) for c,x in zip(ASCII,d))
        and table['qualities']==tuple(1-Fraction(x,den) for x in d),{})
    unmatched=min(deletes) if not diagonals else min(min(deletes),1+min(diagonals))
    matches=tuple(diagonals[j] for j in range(m) if target[j] in ASCII)
    absent=tuple(c for c in ASCII if c not in target)
    gate('complete_saved_frontiers_and_signal_diagnostic',table['ascii']==ASCII
        and table['position']==pos and table['source_length']==len(base) and table['target_length']==m
        and table['prefix_frontier']==pre and table['suffix_frontier']==suf
        and table['deletion_candidates']==deletes and table['diagonal_bases']==diagonals
        and table['denominator']==den and table['absent_supported_characters']==absent
        and bool(absent) and table['unmatched_distance']==unmatched
        and table['text_quality_nonconstant'] is (len(set(d))>1)
        and (len(set(d))>1)==bool(matches and min(matches)<unmatched)
        and all(d[c-33]==unmatched for c in absent)
        and table['dp_cells']==(len(base)-1)*m and table['candidate_diagonal_tests']==94*m
        and table['original_codec_quality_calls_claimed']==0
        and table['support_selected_from_target'] is table['hard_codec_gradient_claimed'] is False,{})


def joint_table(args, table, gate):
    text,numeric,anchor=args
    if (type(numeric) is not tuple or len(numeric)!=3
            or any(type(q) is not Fraction or not 0<=q<=1 for q in numeric)):
        raise ValueError('Original three exact numeric quality returns')
    rows=tuple((q,*numeric) for q in text['qualities'])
    joint=tuple(sum(row,Fraction())/8+min(row)/2 for row in rows)
    gate('saved94_joint_definition_and_one_real_anchor',len(rows)==94 and table['ascii']==ASCII
        and table['per_modality']==rows and table['joint']==joint
        and table['original_numeric_qualities']==numeric and table['original_base_hard']==anchor
        and anchor['per_modality']==rows[0] and anchor['joint']==joint[0]
        and anchor['quality_is_exact_rational'] is True and anchor['soft_gradient_claimed'] is False
        and anchor['objective']=='mean(quality)/2+min(quality)/2'
        and table['text_quality_nonconstant'] is text['text_quality_nonconstant']
        and table['joint_quality_nonconstant'] is (len(set(joint))>1)
        and table['original_complete_hard_calls_claimed']==table['new_exact_table_calls']==1
        and table['fees_added_here']==Fraction()
        and table['support_selected_from_target'] is table['hard_codec_gradient_claimed'] is False,{})
