"""Predeclared finite rows. No evaluation or environment selection at import."""
Z=0x0000000000000000
NZ=0x8000000000000000
ONE=0x3ff0000000000000
N1=0xbff0000000000000
TWO=0x4000000000000000
N2=0xc000000000000000
HALF=0x3fe0000000000000
NQUARTER=0xbfd0000000000000
MIN=0x0000000000000001
MIN_NORMAL=0x0010000000000000
MAX=0x7fefffffffffffff
INF=0x7ff0000000000000
QNAN=0x7ff8000000000001
SNAN=0x7ff0000000000001
BASE={"residual":(ONE,Z,N1,Z,N1),"slope":(ONE,Z,Z),
      "scale7":(ONE,ONE,N2,Z,HALF,NQUARTER,MIN_NORMAL,MIN|NZ)}
EXPORTS={"residual":"ndu_hia_h_residual_words_v1",
         "slope":"ndu_hia_h_slope_words_v1",
         "scale7":"ndu_hia_vjp_scale7_words_v1"}
SHAPES={"residual":(40,16),"slope":(24,8),"scale7":(64,56)}
MODES=(("rne",0x1f80),("up_flags",0x5f85),("down_flags",0x3f82),
       ("zero_flags",0x7f90),("ftz_daz_flags",0x9fe1))

def wire_case(row):
    result={key:value for key,value in row.items() if key!="words"}
    result["words_hex"]=[f"{x:016x}" for x in row["words"]]
    return result

def fixed_cases():
    rows=[]
    def add(group,kernel,words=None,**changes):
        size,out=SHAPES[kernel]
        row={"id":group+"_"+str(sum(x["group"]==group for x in rows)),
             "group":group,"kernel":kernel,
             "words":tuple(BASE[kernel] if words is None else words),
             "input_length":size,"output_length":out,
             "pointer_case":"disjoint","mxcsr":0x1f80}
        row.update(changes)
        rows.append(row)
    add("R01","residual")
    add("R02","residual",(0x3ff0000002000000,N1,
                           0x3feffffffc000000,ONE,Z))
    add("R03","residual",(ONE,Z,NZ,NZ,Z))
    add("R03","residual",(ONE,Z,NZ,NZ,NZ))
    add("R04","residual",(ONE,Z,MIN,Z,Z))
    add("R04","residual",(HALF,Z,MIN,Z,Z))
    for at in range(5):
        for bad in (INF,QNAN,SNAN):
            words=list(BASE["residual"]);words[at]=bad
            add("R05","residual",words)
    add("R06","residual",(MAX,Z,TWO,Z,Z))
    add("R07","residual",(MAX,MAX,ONE,ONE,Z))
    add("R07","residual",(MAX,Z,ONE,Z,MAX|NZ))
    add("S01","slope")
    add("S02","slope",(Z,Z,Z))
    add("S02","slope",(NZ,Z,N1))
    add("S03","slope",(N1,Z,Z))
    for at in range(3):
        for bad in (INF,QNAN,SNAN):
            words=list(BASE["slope"]);words[at]=bad
            add("S04","slope",words)
    add("S04","slope",(ONE,MAX,TWO))
    add("S04","slope",(MAX,MAX,ONE))
    for seed in (N1,TWO,Z):
        add("V01","scale7",(seed,)+BASE["scale7"][1:])
    add("V02","scale7",(N1,Z,NZ,Z,NZ,Z,NZ,Z))
    add("V03","scale7",(TWO,ONE,ONE,ONE,ONE,ONE,ONE,MAX))
    for kernel,(size,out) in SHAPES.items():
        for changes in ({"input_length":size-1},{"input_length":size+1},
                        {"output_length":out-1},{"output_length":out+1},
                        {"input_length":0},{"output_length":0}):
            add("A01",kernel,**changes)
        for pointer in ("null","wrap","extent","overlap","partial_overlap"):
            changes={"pointer_case":pointer}
            if pointer=="extent":
                changes["input_length"]=max(size,out)+1
            add("A02",kernel,**changes)
        add("A03",kernel,pointer_case="adjacent")
    fenv_words={"residual":(ONE,Z,MIN,Z,Z),
                "slope":(MIN,Z,Z),
                "scale7":(ONE,MIN,MIN|NZ,Z,NZ,MIN_NORMAL,HALF,N1)}
    for label,mode in MODES:
        for kernel in SHAPES:
            add("F01",kernel,fenv_words[kernel],mxcsr=mode,
                mode_label=label)
    add("O01","residual",post_checkpoint_reject=True)
    if len(rows)!=96 or len({x["id"] for x in rows})!=96:
        raise AssertionError("fixed native inventory")
    return rows

CONTRACT_CASES=("R08","S05","V04","A04","P01")
ALL_GROUPS=("R01","R02","R03","R04","R05","R06","R07","R08",
            "S01","S02","S03","S04","S05","V01","V02","V03","V04",
            "A01","A02","A03","A04","F01","O01","P01")
