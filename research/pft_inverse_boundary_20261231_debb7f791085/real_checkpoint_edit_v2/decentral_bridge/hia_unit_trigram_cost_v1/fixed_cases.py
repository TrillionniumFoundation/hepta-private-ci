"""Fixed finite bridge qualification inputs; this file performs no work at import."""
def synthetic_cases(R):
    v=R*R-1
    return (
      ("scalar_maximum",((v,),)),
      ("signed_cross_cancellation",((v,v),(v,-v),(-v,v),(-v,-v))),
      ("radix_boundary",((R-1,R,R+1,-R+1,-R,-R-1),)),
      ("zero_low_terms",(((R-1)*R,-(R-1)*R,0,R),(-R,R*(R//2),-R*(R//2),0),(0,0,0,0))),
      ("asymmetric_signed_split",tuple(tuple((-1 if (r+2*j)%3==0 else 1)*
          (((r*17+j*31)%R)*R+((R-1-r*13-j*7)%R)) for j in range(5)) for r in range(7))),
      ("full_domain_32x33",tuple(tuple((-1 if (r+j)%2 else 1)*
          ((R-1-r%3)*R+(0 if (r+j)%11==0 else R-1-j%5)) for j in range(33)) for r in range(32)))
    )

MEASURED_ORDER=(
    ("native_bridge","python_rowwise","python_columnsum"),
    ("python_columnsum","python_rowwise","native_bridge"),
    ("native_bridge","python_columnsum","python_rowwise"),
    ("python_rowwise","python_columnsum","native_bridge"))
WARMUP_ORDER=("native_bridge","python_rowwise","python_columnsum")

def run_guard_cases(helper):
    """Pure interface refusals only. No native calls or Gram products."""
    import struct
    checks=[]
    def reject(name,operation):
        try:operation()
        except (ValueError,ArithmeticError,RuntimeError):
            checks.append({"name":name,"rejected":True});return
        raise AssertionError("expected helper refusal did not occur: "+name)
    R=helper.R
    bad_rows=(("empty",()),("too_many_rows",tuple((0,) for _ in range(33))),
      ("too_many_columns",(tuple(0 for _ in range(34)),)),("ragged",((0,),(0,1))),
      ("bool_source",((True,),)),("float_source",((1.0,),)),
      ("positive_boundary",((R*R,),)),("negative_boundary",((-R*R,),)))
    for name,rows in bad_rows:
        reject(name,lambda rows=rows:helper.validate_rows(rows))
    reject("undeclared_width",lambda:helper.validate_rows(((1,),),125))
    reject("wrong_workspace_length",lambda:helper.decode_unit62(b"\0"*33679,1,1))
    def workspace(changes):
        words=[0]*4210
        for position,value in changes:words[position]=value
        return struct.pack("<4210Q",*words)
    reject("bad_sign",lambda:helper.decode_unit62(workspace(((0,2),)),1,1))
    reject("signed_zero",lambda:helper.decode_unit62(workspace(((0,1),)),1,1))
    reject("large_limb",lambda:helper.decode_unit62(workspace(((0,1),(561,1<<31))),1,1))
    reject("nonzero_unused_slot",lambda:helper.decode_unit62(workspace(((1,1),(567,1))),1,1))
    reject("component_bound",lambda:helper.compose_unit_grams((R*R,),(0,),(0,),1,1))
    reject("negative_diagonal",lambda:helper.compose_unit_grams((0,),(0,),(1,),1,1))
    reject("negative_component_decoding",lambda:helper.decode_unit62(workspace(((0,helper.U64),(561,1))),1,1))
    reject("negative_component_composition",lambda:helper.compose_unit_grams((-1,),(1,),(0,),1,1))
    if len(checks)!=18:
        raise AssertionError("fixed pure refusal roster differs")
    return checks
