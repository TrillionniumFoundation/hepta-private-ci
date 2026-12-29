"""Frozen division rows. Expected values come from one retained reference run."""
EXPORTS={"raw":"ndu_hia_div_raw_word_v1",
         "checked":"ndu_hia_div_positive_words_v1"}
SHAPES={"checked":(16,8)}
MODES=(("rne",0x1f80),("up_flags",0x5f85),("down_flags",0x3f82),
       ("zero_flags",0x7f90),("ftz_daz_flags",0x9fe1))

def wire_case(row):
    result={key:value for key,value in row.items() if key!="words"}
    result["words_hex"]=[f"{x:016x}" for x in row["words"]]
    return result

def fixed_cases(menu,reference):
    if (reference.get("complete") is not True or reference.get("first_error") is not None
            or reference.get("late_errors") or len(reference["rows"])!=48
            or reference["counts"]["oracle_calls"]!=76):
        raise ValueError("complete 76-call exact reference required")
    originals={x["id"]:x for x in menu["cases"]}
    saved={x["id"]:x for x in reference["rows"]}
    if len(originals)!=48 or set(saved)!=set(originals):
        raise ValueError("same full fixed input menu")
    for name,row in saved.items():
        if not row["passed"] or row["declared"]!=originals[name]:
            raise ValueError("reference/declared row identity")
    rows=[]
    def add(identifier,kind,name,**changes):
        parent=originals[name];actual=saved[name]
        row={"id":identifier,"kernel":kind,"reference_id":name,
             "words":tuple(int(parent[x],16) for x in ("numerator_hex","denominator_hex")),
             "mxcsr":0x1f80,"input_length":16,"output_length":8,
             "pointer_case":"disjoint"}
        if kind=="raw":
            row["expected_word_hex"]=actual["raw_audit"]["result_hex"]
        else:
            row["expected_return_decimal"]=str(actual["checked_status"])
            row["expected_word_hex"]=actual["checked_result_hex"]
        row.update(changes);rows.append(row)
    for name in originals:add("RAW_"+name,"raw",name)
    for name in originals:add("CHECKED_"+name,"checked",name)
    shapes=(("input_length",15,1),("input_length",17,1<<32),
            ("output_length",7,1),("output_length",9,1),
            ("input_length",0,1),("output_length",0,1))
    for index,(field,value,status) in enumerate(shapes,1):
        add(f"ABI_{index:02}","checked","D01",**{
            field:value,"expected_return_decimal":str(status),"expected_word_hex":None})
    for index,(pointer,status) in enumerate((("null",2),("wrap",3),("extent",1),
                                            ("overlap",4),("partial_overlap",4)),7):
        changes={"pointer_case":pointer,"expected_return_decimal":str(status<<32),
                 "expected_word_hex":None}
        if pointer=="extent":changes["input_length"]=17
        add(f"ABI_{index:02}","checked","D01",**changes)
    add("ABI_12","checked","D01",pointer_case="adjacent")
    for label,mode in MODES:
        add("MXCSR_RAW_"+label,"raw","D11",mxcsr=mode,mode_label=label)
        add("MXCSR_CHECKED_"+label,"checked","D15",mxcsr=mode,mode_label=label)
    if (len(rows)!=118 or len({x["id"] for x in rows})!=118
            or sum(x["kernel"]=="raw" for x in rows)!=53
            or sum(x["kernel"]=="checked" for x in rows)!=65):
        raise AssertionError("fixed 118 native inventory")
    return rows

def reciprocal_difference(reference,native_rows):
    """One exact integer identity audit, no extra division oracle/native call."""
    saved={row["id"]:row for row in reference["rows"]}
    actual=next(row for row in native_rows if row["id"]=="RAW_D13")
    third=saved["D11"]["raw_audit"]["result_hex"]
    direct=saved["D13"]["raw_audit"]["result_hex"]
    if third!="3fd5555555555555" or direct!="3ffaaaaaaaaaaaab":
        raise ValueError("original reciprocal/direct fixture")
    # RN(1/3)=t*2^-54, t=(2^54-1)/3 exactly. Multiply by 5,
    # use the normal 2^-52 grid: 5t/4 has remainder 1 and rounds down.
    t=((1<<54)-1)//3
    product_quotient,product_remainder=divmod(5*t,4)
    if (3*t!=(1<<54)-1 or product_remainder!=1
            or (int(third,16)&((1<<52)-1))+(1<<52)!=t):
        raise AssertionError("frozen reciprocal exact-dyadic derivation")
    bad=(1023<<52)|(product_quotient-(1<<52))
    if (bad!=0x3ffaaaaaaaaaaaaa or actual["result_hex"]!=direct
            or int(actual["result_hex"],16)==bad):
        raise AssertionError("direct division was replaced by reciprocal product")
    return {"passed":True,"direct_native_row":"RAW_D13",
            "direct_result_hex":actual["result_hex"],"rn_third_hex":third,
            "third_significand_decimal":str(t),"product_grid_numerator_decimal":str(5*t),
            "product_grid_denominator_decimal":"4","product_quotient_decimal":str(product_quotient),
            "product_remainder_decimal":str(product_remainder),
            "reciprocal_product_hex":f"{bad:016x}",
            "extra_oracle_calls":0,"extra_native_calls":0,"identity_audits":1,
            "integer_bit_bound":64,
            "scope":"One bounded, straight-line exact-integer identity audit on retained values; not a second general rounding implementation or old-leaf rerun"}
