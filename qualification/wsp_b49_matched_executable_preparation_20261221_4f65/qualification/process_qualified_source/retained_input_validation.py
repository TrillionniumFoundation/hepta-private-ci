def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))

def refs(raw):
 b=json.loads(raw);out={}
 need(b["schema"]=="hepta.protected49-reference-originals.v1","reference bundle schema")
 for role,x in b["objects"].items():
  v=x["body"].encode() if x["encoding"]=="utf8" else bytes.fromhex(x["body"])
  need(x["encoding"] in ("utf8","hex") and len(v)==x["bytes"]<=262144 and sha(v)==x["sha256"],"reference original "+role)
  out[role]=v
 need(set(out)=={"DOMAIN_SOURCE","DOMAIN_PROOF","PAIR_PROTOCOL","SAME50_LP_PROTOCOL","HEAD_ROWS","HEAD_Q6","ACTOR_SOURCE","PAIR_INTENT"},"eight original references")
 return out

def validate(d,p):
 rr=refs(d["REFERENCES"]);head,hw=tensors(d["BP4"]);ref,rw=tensors(d["R"])
 need(all(hw[k]==rw[k] for k in ("network.w1","network.b1")),"original R body")
 need(all(abs(v)<=16 for row in head+ref for v in row),"bounded original head coefficients")
 need(sha(rr["DOMAIN_SOURCE"])=="41cbd97fbb8315b866aaeb1ace1dab4bc35c57ecfdf704b8c136259ea5040a6b","original radius source")
 oldproof=json.loads(rr["DOMAIN_PROOF"]);need(oldproof["schema"]=="closed2288-exact-necessary-outer-ball-certificate.v1","original domain proof")
 d0=tuple(a-b for a,b in zip(head[3],ref[3]))
 need(F(16)-dot(d0,d0)==rat(oldproof["remaining_Q_radius_squared"]),"exact original full196 radius")
 pp=json.loads(rr["PAIR_PROTOCOL"]);pi=json.loads(rr["PAIR_INTENT"]);pr=json.loads(d["PAIRED_RESULT"])
 need(pp["scientific_key"]==pr["scientific_key"]==pi["scientific_key"]=="wsp601614-belief49-paired2288-20261220-v1","actual paired identity")
 need(pi["protocol_sha256"]==sha(rr["PAIR_PROTOCOL"])==p["paired_protocol_sha256"],"actual paired protocol")
 need(pr["scientific_completed"] is True and pr["exit_code"]==0 and pr["input_source_pins_unchanged"] is True
 and pr["matched_current_platform_two_arm_forward"] is True and pr["paired_numeric_profile_unchanged"] is True,"completed paired original evidence")
 po={x["path"]:x for x in pr["outputs"]}
 for role,name in (("H2288","CURRENT_H48.f64le"),("BASELINE_Q6","BASELINE_Q6.f64le"),("BASELINE_ACTIONS","BASELINE_ACTIONS.uint8"),("BASELINE_MATCHES","BASELINE_MATCHES.uint8")):
  x=po[name];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"actual paired output "+role)
 for role in ("BP4","R","MASKS","LABELS","IDENTITIES"):
  x=pp["files"][role];need(x["bytes"]==len(d[role]) and x["sha256"]==sha(d[role]),"original paired input "+role)
 need(len(d["H2288"])==878592 and len(d["BASELINE_Q6"])==109824,"full saved arrays")
 need(sha(d["H2288"])=="09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f","unchanged original H")
 ident=json.loads(d["IDENTITIES"]);ids=ident["rows"]
 need(ident["domain_codes"]=={"0":"design161","1":"fresh128"} and len(ids)==N,"all identities")
 need(all(x["domain"]=="design161" for x in ids[:1387]) and all(x["domain"]=="fresh128" for x in ids[1387:]),"historical exposed domains")
 masks,labels,acts,flags=(d[k] for k in ("MASKS","LABELS","BASELINE_ACTIONS","BASELINE_MATCHES"))
 need(len(masks)==6*N and len(labels)==len(acts)==len(flags)==N and set(masks)<={0,1} and set(flags)<={0,1},"discrete arrays")
 legal=[]
 for i in range(N):
  a=[j for j in range(6) if masks[6*i+j]]
  need(labels[i] in a and acts[i] in a and flags[i]==int(acts[i]==labels[i]) and len(a) in (3,4,5),"original action/target/mask metadata")
  legal.append(a)
 correct=[i for i,f in enumerate(flags) if f]
 selected=sorted(set(correct)|set(SAME50));unconstrained=sorted(set(range(N))-set(selected))
 sel=json.loads(d["SELECTION"]);oldlp=json.loads(rr["SAME50_LP_PROTOCOL"])
 need(len(correct)==2267 and len(selected)==P and len(unconstrained)==17,"frozen protection sizes")
 need(sel["selected_positions"]==selected and sel["baseline_correct_positions"]==correct and sel["unconstrained_positions"]==unconstrained,"complete protection union")
 need(tuple(sel["same50_positions"])==tuple(pp["same50_positions"])==tuple(oldlp["frozen_state_positions"])==SAME50,"same original50")
 need(sel["same50_baseline_correct_overlap"]==46 and sum(bool(flags[i]) for i in SAME50)==46,"original overlap")
 comparisons=sum(len(legal[i])-1 for i in selected)
 need(comparisons==sel["selected_competitor_comparisons"]==p["selected_comparisons"]<=7582,"all selected comparisons")
 need([i for i in range(N) if not flags[i]]==pr["baseline_failure_positions"],"baseline failures unchanged")
 rows50=[json.loads(v) for v in rr["HEAD_ROWS"].splitlines()]
 need(len(rows50)==50 and len(rr["HEAD_Q6"])==2400,"complete original50 bytes")
 h50=b"".join(d["H2288"][384*i:384*(i+1)] for i in SAME50)
 need(sha(h50)==oldlp["files"]["H50"]["sha256"],"original50 H subset")
 need(sha(rr["HEAD_Q6"])==oldlp["files"]["Q6"]["sha256"],"original50 Q source")
 for k,(i,r) in enumerate(zip(SAME50,rows50)):
  need(r["state_position"]==i and r["identity"]==ids[i] and r["legal_actions"]==legal[i] and r["existing_requested_label"]==labels[i],"original50 row metadata")
  need(sha(d["H2288"][384*i:384*(i+1)])==r["saved_H_row_sha256"],"original50 H row")
  need(d["BASELINE_Q6"][48*i:48*(i+1)]==rr["HEAD_Q6"][48*k:48*(k+1)],"actual unchanged baseline50 scores")
 hs=f64_values(d["H2288"]);qs=f64_values(d["BASELINE_Q6"])
 need(all(abs(v)<=1 and max(abs(v.numerator).bit_length(),v.denominator.bit_length())<=128 for v in hs),"finite H bit and range budget")
 rows=[]
 for i in selected:
  budget();q=qs[6*i:6*i+4];h=hs[48*i:48*(i+1)]+(F(1),)
  need(q[0]==0 and all(max(abs(v.numerator).bit_length(),v.denominator.bit_length())<=128 for v in q),"fixed Q0 and exact bit budget")
  rows.append({"state_position":i,"h":h,"hraw":d["H2288"][384*i:384*(i+1)],"q03":q,"target":labels[i],"legal":legal[i]})
 return head,ref,rows,sel
