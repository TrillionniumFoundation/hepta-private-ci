"""Fixed cold-table fixtures and strict reconstruction of the original A TSV."""
import hashlib
import struct
from case_graphs import finish
from tail_codec import encode

PROFILE=[1.0,0.02,0.005,0.1,4.0,0.02]

def padded(name, loss, profile=None, maximum_loss=20_000_000_000):
    nodes=[
      dict(id=0,layer=0,terminal=-loss,wait_fee=0,actions=[],padding=False),
      dict(id=1,layer=1,terminal=-maximum_loss,wait_fee=0,actions=[],padding=True)]
    return finish(dict(name=name,profile=list(profile or PROFILE),layers=2,initial=0,nodes=nodes,
      objective=dict(fixed_loss=loss,padding_loss=maximum_loss,role="numeric_fixture_only"),
      kind="cold_fixture",full_enumeration=True,prior_budget=None,mandatory_precision=True))

def cold_cases():
    cases=[
      padded("cold_outer_left",19_960_937_500),
      padded("cold_outer_right",39_062_500),
      padded("cold_center",10_078_125_000),
      padded("cold_exact_node",10_000_000_000),
      padded("cold_uncovered_edge",20_039_062_500),
      padded("cold_profile_disabled",7_000_000_000,[1.0,0.4,0.2,0.1,4.0,0.02]),
      padded("cold_short_grid",100_000_000,[1.0,0.02,0.005,0.1,0.02,0.0],200_000_000)]
    nodes=[
      dict(id=0,layer=0,terminal=-20_000_000_000,wait_fee=0,padding=False,
           actions=[dict(next=1,fee=10_000_000),dict(next=2,fee=20_000_000)]),
      dict(id=1,layer=1,terminal=-18_000_000_000,wait_fee=0,padding=False,
           actions=[dict(next=3,fee=15_000_000)]),
      dict(id=2,layer=1,terminal=-19_000_000_000,wait_fee=0,padding=False,
           actions=[dict(next=3,fee=25_000_000)]),
      dict(id=3,layer=2,terminal=-9_000_000_000,wait_fee=0,padding=False,actions=[])]
    cases.append(finish(dict(name="cold_shared_branches",profile=list(PROFILE),layers=3,
      initial=0,nodes=nodes,objective=dict(role="numeric_fixture_shared_table"),
      kind="cold_fixture",full_enumeration=True,prior_budget=None,mandatory_precision=True)))
    return cases

def actual_a_case(raw):
    if hashlib.sha256(raw).hexdigest()!="48ac93dc5c7ffbda1fd64cf71bbe07f01255e9ae1bac312edf36b209efc5e01c":
        raise ValueError("original actual A input identity")
    lines=[line.split("\t") for line in raw.decode("ascii").splitlines()]
    if lines[0]!=["HEPTA_PROGRESS_TAIL_NDU_V1"] or lines[1][0]!="BIND":
        raise ValueError("original input version/bindings")
    profile=[struct.unpack(">d",bytes.fromhex(x))[0] for x in lines[2][1:]]
    _,layers,count,edges,initial,scale=lines[3]
    if (int(layers),int(count),int(edges),int(initial),int(scale))!=(37,2478,10259,0,10_000_000_000):
        raise ValueError("actual A finite graph shape")
    nodes=[];offset=4
    for expected in range(int(count)):
        tag,i,layer,n=lines[offset];offset+=1
        if tag!="NODE" or int(i)!=expected:raise ValueError("actual A node order")
        layer,n=int(layer),int(n);row=lines[offset];offset+=1
        if layer==int(layers)-1:
            if row[0]!="TERMINAL" or row[1]!=i or n:raise ValueError("actual A terminal")
            terminal,wait_fee=int(row[2]),0
        else:
            if row[0]!="TAIL" or row[1]!=i:raise ValueError("actual A tail")
            terminal,wait_fee=int(row[2]),int(row[3])
        actions=[]
        for j in range(n):
            tag,state,order,fee,next_id=lines[offset];offset+=1
            if (tag,state,int(order))!=("ACTION",i,j):raise ValueError("actual A action order")
            actions.append(dict(next=int(next_id),fee=int(fee)))
        nodes.append(dict(id=expected,layer=layer,terminal=terminal,wait_fee=wait_fee,
                          actions=actions,padding=False))
    if offset!=len(lines):raise ValueError("actual A trailing row")
    case=finish(dict(name="actual_four_modal_A_generation",profile=profile,layers=int(layers),
      initial=int(initial),nodes=nodes,objective=dict(original_input_sha256=hashlib.sha256(raw).hexdigest()),
      kind="actual_a",full_enumeration=False,prior_budget=None,mandatory_precision=True))
    case["bindings"]=lines[1][1:]
    if encode(case)!=raw:raise ValueError("actual A exact roundtrip")
    return case

def check_cold_fixture(case,result):
    name=case["name"];table=result["table"]
    if name in ("cold_profile_disabled","cold_short_grid"):
        if table["enabled"] or not table["fallback"]:raise ValueError("fixed disabled-profile/grid path")
    elif name.startswith("cold_"):
        if not table["enabled"] or table["zero_nodes"]!=1:raise ValueError("fixed cold-table path")
        if name=="cold_uncovered_edge":
            if table["fallback"]!=1 or table["window_rejections"]!=1:
                raise ValueError("fixed uncovered edge must use charged fallback")
        elif table["interpolated"]==0:raise ValueError("fixed interpolation path absent")
    return dict(name=name,passed=True,table=table)
