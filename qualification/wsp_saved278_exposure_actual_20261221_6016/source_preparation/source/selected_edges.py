"""Recover only selected e6 transitions; reuse the eight saved restoration rows."""
import struct
from fractions import Fraction as F

N=278
B=(11,14,17,20)
TERMINAL=(0,4,5)

def need(ok,message):
    if not ok:raise ValueError(message)
def inc(c,k,n=1):c[k]=c.get(k,0)+n
def bounded(q):
    need(type(q) is F and abs(q.numerator).bit_length()<=8192
         and q.denominator.bit_length()<=8192,"bounded normalized Fraction")
    return q
def saved(text,c,kind):
    need(type(text) is str and 0<len(text)<=5000,"bounded original rational text")
    inc(c,kind+"_decodes_started")
    q=bounded(F(text))
    need(str(q)==text,"canonical original rational text")
    inc(c,kind+"_decodes_completed")
    return q

def selected_law(world,name,old_actions,plus_actions,records,delta_texts,core,c,emit):
    need(name in ("learned","independent") and core.TERMINAL==TERMINAL,
         "one of the two fixed original laws and terminal convention")
    need(len(old_actions)==len(plus_actions)==len(world["states"])==
         len(world["masks"])==len(delta_texts)==N,"complete state and policy axes")
    need(set(records)==set(B),"exact four saved restoration records")
    rawlaw=world["raw_laws"][name]
    need(set(rawlaw)=={"posterior","terminal_rewards","edges","probability_sum_error_max"}
         and len(rawlaw["edges"])==N,"same original complete raw law shape")
    ticks=tuple(s["tick"] for s in world["states"])
    old=[];plus=[];b=[F(0)]*N
    for i in range(N):
        tick=ticks[i];mask=world["masks"][i];a=old_actions[i];ap=plus_actions[i]
        need(type(tick) is int and 0<=tick<=6 and type(mask) is list and len(mask)==6
             and all(type(x) is bool for x in mask) and any(mask),"bound clock and legal mask")
        need(type(a) is int and type(ap) is int and 0<=a<6 and 0<=ap<6
             and mask[a] and mask[ap],"same legal selected policies")
        need((i in B and a==2 and ap==1) or (i not in B and a==ap),
             "no other policy change or reselected edit set")
        inc(c,"selected_e6_state_rows_started")
        total=F(0);masses=[];row=[];detail=[]
        if a not in TERMINAL:
            original=rawlaw["edges"][i][a-1]
            need(type(original) is list and 0<len(original)<=64,"complete selected continuation")
            for item in original:
                need(type(item) is list and len(item)==3,"original mass/child/fee tuple")
                rawp,ch,_fee=item
                need(type(ch) is int and i<ch<N and ticks[ch]==tick+1,"strict original DAG")
                inc(c,"selected_probability_word_decodes_started")
                mass=bounded(core.stored_word(rawp))
                inc(c,"selected_probability_word_decodes_completed")
                need(mass>=0,"nonnegative original mass")
                inc(c,"raw_mass_additions_started");total=bounded(total+mass)
                inc(c,"raw_mass_additions_completed")
                word=struct.pack("<d",float(rawp)).hex()
                inc(c,"selected_probability_word_rebindings")
                masses.append((mass,ch,word))
            need(total>0,"positive complete selected row mass")
            probability_sum=F(0)
            for mass,ch,word in masses:
                inc(c,"selected_probability_divisions_started")
                probability=bounded(mass/total)
                inc(c,"selected_probability_divisions_completed")
                need(0<=probability<=1,"normalized selected probability range")
                inc(c,"normalization_check_additions_started")
                probability_sum=bounded(probability_sum+probability)
                inc(c,"normalization_check_additions_completed")
                row.append((probability,ch));detail.append([ch,word,str(probability)])
                inc(c,"selected_e6_edges_normalized")
            need(probability_sum==1,"complete normalized selected row sum")
            inc(c,"selected_continuation_rows_normalized")
        else:inc(c,"selected_terminal_rows")
        old.append(tuple(row));plus.append(tuple(row))
        emit({"state":i,"tick":tick,"selected_action":a,"terminal":a in TERMINAL,
              "raw_mass_total":str(total),"edges":detail})
        inc(c,"selected_e6_state_rows_completed")
    for i in B:
        record=records[i]
        need(record["state"]==i and record["tick"]==ticks[i]
             and record["old_candidate_action"]==old_actions[i]
             and record["restored_baseline_action"]==plus_actions[i]
             and record["delta"]==delta_texts[i],"same saved restoration row and delta")
        b[i]=saved(record["b"],c,"saved_b")
        need(b[i]>0 and record["sign"]==1,"original strict-positive b, no new selection")
        source=rawlaw["edges"][i][plus_actions[i]-1]
        detail=record["edges"]
        need(type(source) is list and type(detail) is list and
             0<len(source)==len(detail)<=64,"complete saved restoration edge list")
        row=[];total=F(0)
        for original,edge in zip(source,detail):
            need(type(original) is list and len(original)==3,"original restoration source tuple")
            rawp,ch,_fee=original
            need(type(ch) is int and i<ch<N and ticks[ch]==ticks[i]+1
                 and edge["child"]==ch,"same original strict-DAG restored successor")
            word=struct.pack("<d",float(rawp)).hex()
            inc(c,"saved_restoration_raw_word_rebindings")
            need(word==edge["raw_probability_f64_le"],"same saved original raw probability word")
            probability=saved(edge["normalized_probability"],c,"saved_restoration_probability")
            need(0<=probability<=1,"saved normalized probability range")
            inc(c,"saved_restoration_row_sum_additions_started")
            total=bounded(total+probability)
            inc(c,"saved_restoration_row_sum_additions_completed")
            row.append((probability,ch));inc(c,"saved_restoration_edges_reused")
        need(total==1,"complete saved restoration row sum")
        plus[i]=tuple(row)
    return tuple(old),tuple(plus),ticks,tuple(b)

