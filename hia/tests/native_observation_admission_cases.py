"""Full UTF-8 inputs for the frozen b585 function; contains no behavioral oracle."""
from dataclasses import dataclass, replace
from itertools import product
import struct

MAX_OUTPUT=1048576
FIXED_BYTES=9952
REPLY_EXTRA=64
WINDOW_BYTES=519280
WORD_MAX=(1<<64)-1
FIELDS={
 "dispatch_thread":(224,232,128),"current_thread":(360,368,128),
 "dispatch_provider":(496,504,128),"current_provider":(632,640,128),
 "request_model":(768,776,256),"current_model":(1032,1040,256),
 "record_turn":(1296,1304,128),"current_turn":(1432,1440,128),
 "current_digest":(1568,1576,64),"previous_digest":(1640,1648,64),
 "current_lost_reason":(1712,1720,4096),"previous_lost_reason":(5816,5824,4096),
}

@dataclass(frozen=True)
class Case:
 dispatch_present:bool=True
 request_digest_present:bool=True
 epoch_present:bool=True
 revision_present:bool=True
 head_present:bool=True
 record_turn_present:bool=True
 cancel_requested:bool=False
 previous_present:bool=False
 current_status:int=0
 current_boundary:int=0
 current_terminal:bool=True
 current_tokens:int|None=None
 current_authority:int=1
 current_digest_present:bool=True
 current_stop_present:bool=False
 previous_status:int=0
 previous_boundary:int=0
 previous_terminal:bool=True
 previous_tokens:int|None=None
 previous_authority:int=1
 previous_digest_present:bool=True
 record_state:int=2
 record_revision:int=7
 dispatch_thread:str="thread-1"
 dispatch_provider:str="provider"
 request_model:str="model"
 record_turn:str="turn-1"
 current_thread:str="thread-1"
 current_provider:str="provider"
 current_model:str="model"
 current_turn:str="turn-1"
 current_output:str="observed"
 current_stop:str=""
 current_digest:str="a"*64
 current_lost_reason:str="owner unavailable"
 previous_output:str="observed"
 previous_digest:str="a"*64
 previous_lost_reason:str="owner unavailable"

 def scalar_words(self):
  return (int(self.dispatch_present),int(self.request_digest_present),
   int(self.epoch_present),int(self.revision_present),int(self.head_present),
   int(self.record_turn_present),int(self.cancel_requested),int(self.previous_present),
   self.current_status,self.current_boundary,int(self.current_terminal),
   int(self.current_tokens is not None),self.current_tokens or 0,self.current_authority,
   int(self.current_digest_present),int(self.current_stop_present),
   self.previous_status,self.previous_boundary,int(self.previous_terminal),
   int(self.previous_tokens is not None),self.previous_tokens or 0,self.previous_authority,
   int(self.previous_digest_present),self.record_state,self.record_revision)

 def strings(self):
  return (self.dispatch_thread,self.dispatch_provider,self.request_model,self.record_turn,
   self.current_thread,self.current_provider,self.current_model,self.current_turn,
   self.current_output,self.current_stop,self.current_digest,self.current_lost_reason,
   self.previous_output,self.previous_digest,self.previous_lost_reason)

 def original_input(self):
  result=bytearray(struct.pack("<25Q",*self.scalar_words()))
  for value in self.strings():
   raw=value.encode("utf-8")
   result.extend(struct.pack("<Q",len(raw)));result.extend(raw)
  return bytes(result)

 def source(self,offset=0):
  assert offset in (0,WINDOW_BYTES,2*WINDOW_BYTES)
  raw={name:getattr(self,name).encode("utf-8") for name in FIELDS}
  current_output=self.current_output.encode("utf-8")
  previous_output=self.previous_output.encode("utf-8") if self.previous_present else b""
  assert len(raw["request_model"])<=256
  if self.dispatch_present:
   assert len(raw["dispatch_thread"])<=128 and len(raw["dispatch_provider"])<=128
  else:
   raw["dispatch_thread"]=raw["dispatch_provider"]=b""
  if self.record_turn_present:assert len(raw["record_turn"])<=128
  else:raw["record_turn"]=b""
  if self.previous_present:
   assert len(previous_output)<=MAX_OUTPUT
   if self.previous_authority==2:assert len(raw["previous_lost_reason"])<=4096
   if self.previous_digest_present:assert len(raw["previous_digest"])<=64
  if not self.previous_present or not self.previous_digest_present:raw["previous_digest"]=b""
  if not self.previous_present or self.previous_authority!=2:raw["previous_lost_reason"]=b""
  if not self.current_digest_present:raw["current_digest"]=b""
  if self.current_authority!=2:raw["current_lost_reason"]=b""
  stop_bytes=self.current_stop.encode("utf-8") if self.current_stop_present else b""
  d=self.dispatch_present;p=self.previous_present
  words=(2,0,int(d),int(d and self.request_digest_present),
   int(d and self.epoch_present),int(d and self.revision_present),int(d and self.head_present),
   int(self.record_turn_present),int(self.cancel_requested),int(p),
   self.current_status,self.current_boundary,int(self.current_terminal),
   int(self.current_tokens is not None),self.current_tokens or 0,self.current_authority,
   int(self.current_digest_present),int(self.current_stop_present),len(stop_bytes),
   self.previous_status if p else 0,self.previous_boundary if p else 0,int(p and self.previous_terminal),
   int(p and self.previous_tokens is not None),(self.previous_tokens or 0) if p else 0,
   self.previous_authority if p else 0,int(p and self.previous_digest_present),
   len(current_output),len(previous_output))
  result=bytearray(FIXED_BYTES);struct.pack_into("<28Q",result,0,*words)
  for name,(length_at,data_at,cap) in FIELDS.items():
   value=raw[name];struct.pack_into("<Q",result,length_at,len(value))
   copied=value[:cap];result[data_at:data_at+len(copied)]=copied
  current_count=min(WINDOW_BYTES,max(min(len(current_output),MAX_OUTPUT)-offset,0))
  previous_count=min(WINDOW_BYTES,max(min(len(previous_output),MAX_OUTPUT)-offset,0))
  assert offset==0 or current_count+previous_count>0
  struct.pack_into("<4Q",result,9920,int(offset!=0),offset,current_count,previous_count)
  result.extend(current_output[offset:offset+current_count])
  result.extend(previous_output[offset:offset+previous_count])
  assert len(result)+REPLY_EXTRA<=MAX_OUTPUT
  return bytes(result)

 def sources(self):
  current=min(len(self.current_output.encode("utf-8")),MAX_OUTPUT)
  previous=min(len(self.previous_output.encode("utf-8")),MAX_OUTPUT) if self.previous_present else 0
  for offset in range(0,max(current,previous,1),WINDOW_BYTES):
   yield self.source(offset)


def cases():
 values=[];seen=set()
 def add(label,case):
  raw=case.original_input()
  if raw in seen:return
  seen.add(raw)
  case.source()
  values.append((label,case))
 add("baseline",Case())
 for status,boundary,terminal,cancel,request,frontier,authority in product(
   range(4),range(7),(False,True),(False,True),(False,True),range(8),range(3)):
  add(f"normalization-{status}-{boundary}-{int(terminal)}-{int(cancel)}-{int(request)}-{frontier}-{authority}",
   Case(current_status=status,current_boundary=boundary,current_terminal=terminal,
    cancel_requested=cancel,request_digest_present=request,
    epoch_present=bool(frontier&1),revision_present=bool(frontier&2),head_present=bool(frontier&4),
    current_authority=authority))
 for old_status,old_boundary,old_terminal,old_authority,new_authority,new_terminal in product(
   range(4),range(7),(False,True),range(3),range(3),(False,True)):
  add(f"previous-{old_status}-{old_boundary}-{int(old_terminal)}-{old_authority}-{new_authority}-{int(new_terminal)}",
   Case(previous_present=True,previous_status=old_status,previous_boundary=old_boundary,
    previous_terminal=old_terminal,previous_authority=old_authority,current_authority=new_authority,
    current_terminal=new_terminal,current_status=0 if new_terminal else 3))
 for i,tokens in enumerate(product((None,0,1,42,1<<32,WORD_MAX-1,WORD_MAX),repeat=2)):
  for terminal in (False,True):
   add(f"tokens-{i}-{int(terminal)}",Case(previous_present=True,previous_tokens=tokens[0],
    current_tokens=tokens[1],previous_terminal=terminal,current_terminal=terminal,
    previous_status=0 if terminal else 3,current_status=0 if terminal else 3))
 for state,revision in product(range(6),(0,1,WORD_MAX-1,WORD_MAX)):
  add(f"record-{state}-{revision}",Case(record_state=state,record_revision=revision))
 texts=["","x","a.b_c:d-e","é","中","🙂","A"*127,"A"*128,"A"*129,"é"*64,"é"*65,"a\0b","a b","a\nb"]
 for name,record_name,cap in (("current_thread","dispatch_thread",128),("current_provider","dispatch_provider",128),("current_model","request_model",256),("current_turn","record_turn",128)):
  samples=texts+["m"*255,"m"*256,"m"*257]
  for index,value in enumerate(samples):
   add(f"assignment-{name}-{index}",replace(Case(),**{name:value}))
   if len(value.encode("utf-8"))<=cap:
    add(f"equal-bytes-{name}-{index}",replace(Case(),**{name:value,record_name:value}))
 for value in range(256):
  add(f"turn-byte-{value}",Case(record_turn_present=False,current_turn=chr(value)))
 for position in (0,63,127):
  for octet in (0,9,10,32,45,46,47,48,57,58,59,64,65,90,91,95,96,97,122,123,127):
   turn="a"*position+chr(octet)+"a"*(127-position)
   add(f"turn-position-{position}-{octet}",Case(record_turn_present=False,current_turn=turn))
 digests=["","0"*64,"a"*63,"a"*65,"A"*64,"é"*32,"🙂"*16]
 digests += ["a"*position+char+"a"*(63-position) for position in (0,1,31,63) for char in ("0","f","g","A","\0","é")]
 digests += ["0"*position+"f"+"0"*(63-position) for position in (0,31,63)]
 for index,value in enumerate(digests):
  add(f"digest-{index}",Case(current_digest=value))
  add(f"absent-digest-ignored-{index}",Case(current_digest_present=False,current_digest=value,request_digest_present=False))
  if len(value.encode())<=64:
   add(f"previous-digest-{index}",Case(previous_present=True,previous_digest=value))
 for old,new in product((False,True),repeat=2):
  add(f"correlation-presence-{int(old)}-{int(new)}",Case(previous_present=True,
   previous_digest_present=old,current_digest_present=new,request_digest_present=False))
 reasons=["","x","x"*4095,"x"*4096,"x"*4097,"中"*1365,"中"*1366,"🙂"*1024,"🙂"*1025,"\0"*4096]
 for index,value in enumerate(reasons):
  add(f"stop-length-{index}",Case(current_stop_present=True,current_stop=value))
  add(f"cancel-stop-{index}",Case(cancel_requested=True,current_stop_present=True,current_stop=value))
  add(f"quarantine-stop-{index}",Case(head_present=False,cancel_requested=True,current_stop_present=True,current_stop=value))
  add(f"owner-length-{index}",Case(current_authority=2,current_lost_reason=value))
  if len(value.encode())<=4096:
   add(f"owner-equal-{index}",Case(previous_present=True,previous_terminal=False,previous_authority=2,
    current_authority=2,current_lost_reason=value,previous_lost_reason=value))
 for position in (0,2047,4095):
  old="x"*4096;new=old[:position]+"y"+old[position+1:]
  add(f"owner-difference-{position}",Case(previous_present=True,previous_terminal=False,previous_authority=2,
   current_authority=2,previous_lost_reason=old,current_lost_reason=new))
 for length in (0,1,7,8,9,31,32,33,4095,4096,MAX_OUTPUT-1,MAX_OUTPUT,MAX_OUTPUT+1):
  value="x"*length
  add(f"output-length-{length}",Case(current_output=value))
  if length<=MAX_OUTPUT:
   add(f"output-equal-{length}",Case(previous_present=True,previous_output=value,current_output=value))
 for position in (0,MAX_OUTPUT//2,MAX_OUTPUT-1):
  old="x"*MAX_OUTPUT;new=old[:position]+"y"+old[position+1:]
  add(f"output-difference-{position}",Case(previous_present=True,previous_output=old,current_output=new))
 for index,value in enumerate(("é中🙂","\0\n\t","🙂"*(MAX_OUTPUT//4),"é"*(MAX_OUTPUT//2))):
  add(f"output-utf8-{index}",Case(previous_present=True,previous_output=value,current_output=value))
 add("output-utf8-last-codepoint-diff",Case(previous_present=True,previous_output="🙂"*(MAX_OUTPUT//4),
  current_output="🙂"*(MAX_OUTPUT//4-1)+"🙃"))
 invalids=[
  ("assignment",{"current_thread":"wrong-thread"}),
  ("output-capacity",{"current_output":"x"*(MAX_OUTPUT+1)}),
  ("stop-capacity",{"current_stop_present":True,"current_stop":"x"*4097}),
  ("digest",{"current_digest":"g"*64}),
  ("owner",{"current_authority":2,"current_lost_reason":""}),
  ("terminal-shape",{"current_status":3,"current_terminal":True}),
  ("previous",{"previous_present":True,"previous_status":1}),
  ("turn",{"record_turn_present":False,"current_turn":"bad turn"}),
 ]
 for i,(a,first) in enumerate(invalids):
  for b,second in invalids[i+1:]:
   add(f"priority-{a}-{b}",replace(Case(),**{**first,**second}))
 add("correlation-before-owner",Case(current_digest_present=False,current_authority=2,current_lost_reason=""))
 add("owner-before-terminal-shape",Case(current_authority=2,current_lost_reason="",current_status=3,current_terminal=True))
 add("tokens-before-turn",Case(previous_present=True,previous_tokens=1,current_tokens=None,record_turn_present=False,current_turn="bad turn"))
 add("dispatch-missing-before-capacity",Case(dispatch_present=False,current_output="x"*(MAX_OUTPUT+1)))
 add("quarantine-wins-cancel",Case(head_present=False,cancel_requested=True,current_stop_present=True,current_stop="unchanged?"))
 add("cancel-present-empty-kept",Case(cancel_requested=True,current_stop_present=True,current_stop=""))
 add("nonterminal-empty-turn-empty-output",Case(record_turn_present=False,current_turn="",current_output="",current_terminal=False,current_status=3))
 for tokens,output,terminal in ((0,"",False),(None,"x",False),(None,"",True)):
  add(f"empty-turn-facts-{tokens}-{len(output)}-{int(terminal)}",Case(record_turn_present=False,current_turn="",current_output=output,
   current_tokens=tokens,current_terminal=terminal,current_status=0 if terminal else 3))
 for boundary_tag,cancel,head in ((5,False,False),(5,True,False),(3,True,True)):
  for present,reason in ((False,""),(True,""),(True,"kept reason")):
   add(f"normalized-prior-{boundary_tag}-{int(cancel)}-{int(head)}-{int(present)}-{len(reason)}",
    Case(previous_present=True,previous_boundary=boundary_tag,cancel_requested=cancel,head_present=head,
     current_stop_present=present,current_stop=reason))
 for tag,cancel in product((3,5),(False,True)):
  add(f"already-normalized-{tag}-{int(cancel)}",Case(previous_present=True,previous_boundary=tag,
   current_boundary=tag,cancel_requested=cancel))
 for current,stored,cap in (("current_thread","dispatch_thread",128),("current_provider","dispatch_provider",128),
                            ("current_model","request_model",256),("current_turn","record_turn",128)):
  for position in (0,cap//2,cap-1):
   old="a"*cap;new=old[:position]+"b"+old[position+1:]
   add(f"assignment-same-prefix-{current}-{position}",replace(Case(),**{current:new,stored:old}))
 return values

def raw_supplements():
 values=[]
 def changed(label,offset,value,expected,base=None):
  raw=bytearray((base or Case()).source());struct.pack_into("<Q",raw,offset,value)
  values.append((label,bytes(raw),expected))
 changed("u64-stop-length",144,WORD_MAX,2,Case(current_stop_present=True,current_stop="x"))
 changed("ignored-u64-stop-length",144,WORD_MAX,0)
 changed("u64-current-digest-length",1568,WORD_MAX,3)
 changed("ignored-u64-current-digest-length",1568,WORD_MAX,0,Case(current_digest_present=False,request_digest_present=False))
 changed("u64-current-owner-length",1712,WORD_MAX,5,Case(current_authority=2))
 changed("correlation-before-u64-owner-length",1712,WORD_MAX,4,Case(current_authority=2,current_digest_present=False))
 changed("u64-turn-length-last",1432,WORD_MAX,7,Case(record_turn_present=False))
 for present,expected in ((True,2),(False,1)):
  raw=bytearray(Case(dispatch_present=present,current_output="x"*MAX_OUTPUT).source())
  struct.pack_into("<Q",raw,208,WORD_MAX)
  values.append((f"u64-output-length-dispatch-{int(present)}",bytes(raw),expected))
 raw=bytearray(Case(current_digest_present=False,request_digest_present=False).source())
 raw[1576:1640]=b"\xff"*64
 for offset in (1640,5816):struct.pack_into("<Q",raw,offset,WORD_MAX)
 raw[1648:1712]=b"\xff"*64;raw[5824:9920]=b"\xff"*4096
 struct.pack_into("<Q",raw,192,2);struct.pack_into("<Q",raw,200,1)
 values.append(("unused-previous-and-digest-padding",bytes(raw),0))
 return values

def malformed_sources():
 values=[];baseline=Case().source()
 for offset,invalid in [(0,0),(0,1),(8,1),(8,WORD_MAX),
                        (80,4),(88,7),(120,3),(152,4),(160,7),(192,3)]:
  raw=bytearray(baseline);struct.pack_into("<Q",raw,offset,invalid)
  values.append((f"malformed-tag-{offset}-{invalid}",bytes(raw)))
 for offset in (16,24,32,40,48,56,64,72,96,104,128,136,168,176,200):
  for invalid in (2,WORD_MAX):
   raw=bytearray(baseline);struct.pack_into("<Q",raw,offset,invalid)
   values.append((f"malformed-flag-{offset}-{invalid}",bytes(raw)))
 for offset,invalid,base in [
  (768,257,Case()),(224,129,Case()),(496,129,Case()),(1296,129,Case()),
  (1640,65,Case(previous_present=True)),
  (5816,4097,Case(previous_present=True,previous_authority=2)),
 ]:
  raw=bytearray(base.source());struct.pack_into("<Q",raw,offset,invalid)
  values.append((f"stored-domain-{offset}-{invalid}",bytes(raw)))
 raw=bytearray(baseline);struct.pack_into("<Q",raw,208,0)
 values.append(("declared-tail-differs-from-extent",bytes(raw)))
 for length in (0,1,FIXED_BYTES-1,len(baseline)-1):
  values.append((f"truncated-{length}",baseline[:length]))
 values.append(("trailing-byte",baseline+b"\0"))
 raw=bytearray(Case(previous_present=True,previous_output="x"*MAX_OUTPUT).source())
 struct.pack_into("<Q",raw,216,WORD_MAX)
 values.append(("stored-output-domain-u64",bytes(raw)))
 for offset,invalid in ((9920,1),(9920,2),(9928,1),(9928,WINDOW_BYTES),
                        (9936,0),(9936,WINDOW_BYTES+1),(9944,1),(9944,WORD_MAX)):
  raw=bytearray(baseline);struct.pack_into("<Q",raw,offset,invalid)
  values.append((f"invalid-window-{offset}-{invalid}",bytes(raw)))
 empty=bytearray(Case(current_output="",previous_present=False).source())
 struct.pack_into("<2Q",empty,9920,1,WINDOW_BYTES)
 values.append(("empty-continuation",bytes(empty)))
 return values

def window_boundary_cases():
 values=[]
 def add(label,case):
  for source in case.sources():assert len(source)+REPLY_EXTRA<=MAX_OUTPUT
  values.append((label,case))
 for length in (WINDOW_BYTES-1,WINDOW_BYTES,WINDOW_BYTES+1,2*WINDOW_BYTES-1,
                2*WINDOW_BYTES,2*WINDOW_BYTES+1,MAX_OUTPUT):
  text="x"*length
  add(f"window-equal-{length}",Case(previous_present=True,current_output=text,previous_output=text,
                                  previous_tokens=1,current_tokens=2))
 full="a"*MAX_OUTPUT
 for position in (WINDOW_BYTES-1,WINDOW_BYTES,2*WINDOW_BYTES-1,2*WINDOW_BYTES,MAX_OUTPUT-1):
  changed=full[:position]+"b"+full[position+1:]
  add(f"window-mismatch-{position}",Case(previous_present=True,current_output=changed,previous_output=full))
 # These valid input strings also produce later errors. The earlier output conflict wins.
 changed=full[:-1]+"b"
 add("last-window-conflict-before-turn",Case(previous_present=True,current_output=changed,previous_output=full,
     record_turn_present=False,current_turn="bad turn"))
 add("last-window-conflict-with-token-and-turn",Case(previous_present=True,current_output=changed,previous_output=full,
     record_turn_present=False,current_turn="bad turn",previous_tokens=WORD_MAX,current_tokens=0))
 add("last-window-conflict-with-previous-digest-token-turn",Case(previous_present=True,current_output=changed,previous_output=full,
     record_turn_present=False,current_turn="bad turn",previous_tokens=WORD_MAX,current_tokens=0,previous_digest="b"*64))
 add("last-window-quarantine-late-conflict",Case(previous_present=True,previous_boundary=5,head_present=False,
     current_output=changed,previous_output=full,record_turn_present=False,current_turn="bad turn"))
 add("last-window-cancel-late-conflict",Case(previous_present=True,previous_boundary=3,cancel_requested=True,
     current_output=changed,previous_output=full,record_turn_present=False,current_turn="bad turn"))
 utf8="中"*349525+"x"
 assert len(utf8.encode("utf-8"))==MAX_OUTPUT
 add("window-utf8-split-exact",Case(previous_present=True,current_output=utf8,previous_output=utf8,
                                  previous_tokens=1,current_tokens=WORD_MAX))
 add("window-current-full-previous-empty",Case(current_output=full,previous_present=False))
 add("window-current-empty-previous-full-nonterminal",Case(current_status=3,current_terminal=False,
     current_output="",previous_present=True,previous_output=full,previous_status=3,previous_terminal=False))
 return values
