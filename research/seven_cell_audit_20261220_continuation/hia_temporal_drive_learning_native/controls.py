"""Finite ABI/domain controls, kept separate from the fixed learning fixture."""
import struct
from build import require
from reference import S,Q,TARGET,loss_adjoint_integer,update_integer
FWD,VJP,LOSS,UPDATE="temporal_be_q24","temporal_be_vjp_q16","terminal_loss_adjoint_q16","shared_drive_update_q12"
INVALID,HOLD=0xffffffff,0xfffffffe

def frames(gradients):
    return b"".join(struct.pack("<6i",0,0,0,0,*g) for g in gradients)

def run(native):
    before=native.calls
    def call(name,s,o,w,label,status=None):
        return native.call(name,s,o,w,"control/"+label,scope="control",expected_status=status)
    for name,state,target in (("loss-zero",(0,0),(0,0)),("loss-ties",(128,-128),(0,0)),
                             ("loss-edge",(S//4,0),(-S//4,0))):
        output=call(LOSS,struct.pack("<4i",*state,*target),b"\x6d"*16,b"",name)
        require(output==struct.pack("<iiQ",*loss_adjoint_integer(state,target)),"loss control oracle")
    src=struct.pack("<4i",0,0,*TARGET);out=b"\x6d"*16
    invalid_loss=[("loss-short-source",src[:-1],out,b""),
        ("loss-short-output",src,out[:-1],b""),("loss-workspace",src,out,b"\0"),
        ("loss-late-norm",struct.pack("<4i",0,0,S//4,1),out,b""),
        ("loss-extreme",struct.pack("<4i",-(1<<31),0,0,0),out,b"")]
    for label,s,o,w in invalid_loss:call(LOSS,s,o,w,label,INVALID)
    valid=[("update-positive-half",(0,0),[(16,0)]),
        ("update-negative-half",(0,0),[(-16,0)]),
        ("update-cancellation",(5,-6),[(1024,-2048),(-1024,2048)]),
        ("update-max-M",(0,0),[(-16,16)]*16)]
    for label,drive,gradients in valid:
        output=call(UPDATE,frames(gradients),b"\x6d"*24,struct.pack("<HHhh",len(gradients),0,*drive),label)
        following,total=update_integer(drive,gradients)
        require(output==struct.pack("<hhIqq",*following,0,*total),"update control oracle")
    src=frames([(0,0),(0,0)]);out=b"\x6d"*24;ws=struct.pack("<HHhh",2,0,0,0)
    invalid_update=[("update-short-workspace",src,out,ws[:-1],INVALID),
        ("update-reserved",src,out,struct.pack("<HHhh",2,1,0,0),INVALID),
        ("update-zero-M",b"",out,struct.pack("<HHhh",0,0,0,0),INVALID),
        ("update-M17",frames([(0,0)]*17),out,struct.pack("<HHhh",17,0,0,0),INVALID),
        ("update-short-source",src[:-1],out,ws,INVALID),
        ("update-short-output",src,out[:-1],ws,INVALID),
        ("update-old-component",src,out,struct.pack("<HHhh",2,0,1025,0),INVALID),
        ("update-old-norm",src,out,struct.pack("<HHhh",2,0,1024,1),INVALID),
        ("update-late-gradient-norm",frames([(0,0),(Q,1)]),out,ws,INVALID),
        ("update-extreme-gradient",frames([(0,0),(-(1<<31),0)]),out,ws,INVALID),
        ("update-candidate-component",frames([(-Q,0)]),out,struct.pack("<HHhh",1,0,1024,0),HOLD),
        ("update-candidate-norm",frames([(-24576,-24576)]),out,struct.pack("<HHhh",1,0,0,0),HOLD)]
    for label,s,o,w,status in invalid_update:call(UPDATE,s,o,w,label,status)
    drive=struct.pack("<hh",37,-29);state=bytes(8);states=[state]
    for i in range(4):
        workspace=struct.pack("<QQHh",0,1,256,128)+drive
        state=call(FWD,state,b"\x6d"*8,workspace,f"zero-time-forward-{i}")
        require(state==bytes(8),"zero time changed state")
        states.append(state)
    terminal=call(LOSS,state+struct.pack("<ii",*TARGET),b"\x6d"*16,b"","zero-time-loss")
    require(terminal==struct.pack("<iiQ",*loss_adjoint_integer((0,0))),"zero time loss")
    adjoint=terminal[:8];parts=[]
    for i in range(3,-1,-1):
        output=call(VJP,states[i+1]+adjoint,b"\x6d"*24,struct.pack("<QQHh",0,1,256,128),f"zero-time-vjp-{i}")
        require(output==adjoint+bytes(16),"zero time VJP")
        parts.append(output);adjoint=output[:8]
    result=call(UPDATE,b"".join(parts),b"\x6d"*24,struct.pack("<HH",4,0)+drive,"zero-time-update")
    require(result==drive+bytes(20),"zero time updated drive")
    require(native.calls-before==34,"control registry count")
    return {"native_calls":34,"zero_time_no_information":True,"invalid_rejections":15,
        "candidate_HOLD_rejections":2,"valid_loss_controls":3,"valid_update_controls":4}
