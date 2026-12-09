"""Materialize exactly three constrained, real causal-LM decisions per query."""
from pathlib import Path
import csv,hashlib,json,os,platform,resource,sqlite3,sys,time
ROOT=Path(__file__).resolve().parent
FIELDS=['bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g']
LETTERS='ABCD'
def dump(path,value):path.write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
def log(path,value):
 with path.open('a') as f:
  f.write(json.dumps(value,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
def file_sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def make_db(path):
 from freeze import database
 db=database(path);db.close()
 connection=sqlite3.connect(f'file:{path}?mode=ro&immutable=1',uri=True)
 connection.execute('PRAGMA query_only=ON')
 assert connection.execute('PRAGMA query_only').fetchone()==(1,)
 return connection
def tool(db,task,followup):
 ids=task['rows'] if followup else task['visible'];cols=[task['field']] if followup else FIELDS
 assert task['field'] in FIELDS and len(ids) in [2,3,4]
 query='SELECT rid,'+','.join(cols)+' FROM observations WHERE rid IN ('+','.join('?' for _ in ids)+') ORDER BY rid'
 start=time.monotonic_ns();rows=db.execute(query,ids).fetchall();wall=time.monotonic_ns()-start
 assert len(rows)==len(ids)
 def value(x):return str(int(x)) if isinstance(x,float) and x.is_integer() else str(x)
 preview=' | '.join(['catalogue_id']+cols)+'\n'+'\n'.join(' | '.join(value(v) for v in r) for r in rows)
 return preview,{'sql':query,'arguments':ids,'rows':rows,'wall_ns':wall}
def prompt(task,first):
 choices='; '.join(f'{k} = catalogue row {v}' for k,v in zip(LETTERS,task['options']))
 return f"""Answer a query about four real rows in the Palmer Penguins measurement table.
Question: Of the four catalogue rows, which has the {task['direction']} {task['field']}? In a tie choose the smallest catalogue row ID.
Options: {choices}
Initial table read ({len(task['visible'])} of 4 rows):
{first}
Reply with your current best single answer letter A, B, C, or D."""
def messages(base):return [{'role':'system','content':'Read the supplied table carefully. Follow each requested one-letter response format.'},{'role':'user','content':base}]
def run(weights,out,backend):
 import numpy as np,torch,transformers
 from transformers import AutoTokenizer,AutoModelForCausalLM
 out.mkdir(mode=0o700);wall0=time.monotonic();cpu0=time.process_time();journal=out/'operations.jsonl'
 spec=json.loads((ROOT/'model-pin.json').read_text());assert spec['revision']=='c1899de289a04d12100db370d81485cdf75e47ca'
 required={'model.safetensors','config.json','tokenizer.json','tokenizer_config.json'};verified=[]
 for row in spec['files']:
  name=row['filename'];p=weights/name
  if name in ('README.md','LICENSE'):continue
  if not p.is_file():
   assert name not in required,name
   continue
  assert p.stat().st_size==row['bytes'] and file_sha(p)==row['sha256'],name
  verified.append(name)
 assert required<=set(verified)
 log(journal,{'op':'verified_weights_and_inference_inputs','verified_files':verified,'wall_s':time.monotonic()-wall0})
 torch.set_num_threads(2);torch.set_num_interop_threads(1)
 torch.manual_seed(72407)
 device='cuda' if backend=='gpu' else 'cpu'
 if device=='cuda':assert torch.cuda.is_available();torch.cuda.manual_seed_all(72407)
 dtype=torch.float16 if device=='cuda' else torch.float32
 tok=AutoTokenizer.from_pretrained(weights,local_files_only=True,trust_remote_code=False)
 model=AutoModelForCausalLM.from_pretrained(weights,local_files_only=True,trust_remote_code=False,torch_dtype=dtype,attn_implementation='eager').to(device).eval()
 assert model.config.model_type=='qwen3' and model.config.hidden_size==1024
 ids={v:tok.encode(v,add_special_tokens=False) for v in 'ABCDLS'}
 assert all(len(v)==1 for v in ids.values()) and len({v[0] for v in ids.values()})==6,ids
 counts={'model':0,'head':0}
 def hook_model(*_):counts['model']+=1
 def hook_head(*_):counts['head']+=1
 handle=model.register_forward_hook(hook_model);head_hook=model.lm_head.register_forward_hook(hook_head)
 dist={'model_class':type(model).__name__,'lm_head_class':type(model.lm_head).__name__,'tied_embeddings':model.lm_head.weight.data_ptr()==model.model.embed_tokens.weight.data_ptr(),'model_id':spec['repo_id'],'revision':spec['revision'],'torch':torch.__version__,'numpy':np.__version__,'transformers':transformers.__version__,'python':sys.version,'architecture':platform.machine(),'device':device,'dtype':str(dtype),'threads':torch.get_num_threads(),'gpu':torch.cuda.get_device_name() if device=='cuda' else None,'allowed_token_ids':ids,'weight_verification_and_load_s':time.monotonic()-wall0}
 dump(out/'environment.json',dist);log(journal,{'op':'loaded',**counts})
 projection=np.random.default_rng(72407).choice([-1.,1.],size=(8,1024))
 database=make_db(out/'measurements.sqlite')
 def forward(tid,stage,msg,allowed,need_hidden=False):
  prompt_text=tok.apply_chat_template(msg,tokenize=False,add_generation_prompt=True,enable_thinking=False)
  batch=tok(prompt_text,add_special_tokens=False,return_tensors='pt').to(device)
  prompt_len=int(batch['input_ids'].shape[1]);assert 1<=prompt_len<=750
  log(journal,{'id':tid,'stage':stage,'event':'begin','input_tokens':prompt_len})
  if device=='cuda':torch.cuda.synchronize()
  start=time.monotonic_ns();cp=time.process_time_ns()
  with torch.inference_mode():
   ans=model(**batch,use_cache=False,logits_to_keep=1,output_hidden_states=need_hidden,return_dict=True)
   logits=ans.logits[0,-1,:].float();selected=torch.tensor([ids[k][0] for k in allowed],device=device);sub=logits[selected]
   ps=torch.softmax(sub,dim=-1).cpu().tolist();allps=torch.softmax(logits,dim=-1)
   mass=float(allps[selected].sum().item());top=int(logits.argmax().item())
   vec=None
   if need_hidden:
    h=ans.hidden_states[-1][0,-1,:].float().cpu().numpy().astype(np.float64)
    assert h.shape==(1024,) and np.isfinite(h).all();vec=(projection@(h/np.linalg.norm(h))).tolist()
   if device=='cuda':torch.cuda.synchronize()
   elapsed=time.monotonic_ns()-start;cpu=time.process_time_ns()-cp
   scores=sub.cpu().tolist()
  val={'allowed':allowed,'choice':allowed[int(np.argmax(ps))],'probabilities':ps,'scores':scores,'allowed_probability_mass':mass,'unrestricted_top_token':top,'unrestricted_top_text':tok.decode([top]),'prompt':prompt_text,'input_tokens':prompt_len,'constrained_output_tokens':1,'wall_ns':elapsed,'cpu_ns':cpu,'context_sha256':hashlib.sha256(prompt_text.encode()).hexdigest()}
  if vec is not None:val['projected_hidden']=vec
  log(journal,{'id':tid,'stage':stage,'event':'done',**counts,'wall_ns':elapsed,'input_tokens':prompt_len})
  return val
 costs={'actual_forwards':0,'actual_tool_reads':0,'input_tokens':0,'constrained_outputs':0};tasks=json.loads((ROOT/'tasks.json').read_text())
 for index,t in enumerate(tasks):
  sheet,e0=tool(database,t,False);base=prompt(t,sheet);initial=messages(base)
  a=forward(t['id'],'initial',initial,LETTERS)
  context=initial+[{'role':'assistant','content':a['choice']}]
  gate=context+[{'role':'user','content':'You can stop and keep that answer (S), or pay for one additional read of the target column for all four rows and answer once more (L). The read returns original measurements in catalogue ID order. Is that read worth its cost? Reply with exactly S or L.'}]
  g=forward(t['id'],'deliberate',gate,'SL',True)
  extra,e1=tool(database,t,True)
  final=context+[{'role':'user','content':f'Additional target-column read, all four rows in catalogue ID order:\n{extra}\nGive your final answer to the original question. Reply with exactly A, B, C, or D.'}]
  b=forward(t['id'],'after_one_read',final,LETTERS)
  v={'id':t['id'],'split':t['split'],'initial_tool':e0,'optional_tool':e1,'initial':a,'gate':g,'after':b}
  log(out/'observations.jsonl',v)
  costs['actual_forwards']+=3;costs['actual_tool_reads']+=2;costs['constrained_outputs']+=3
  costs['input_tokens']+=sum(x['input_tokens'] for x in (a,g,b));assert counts['model']==counts['head']==costs['actual_forwards']
  if index%8==7: print('completed',index+1,'cases',counts,'tokens',costs['input_tokens'],flush=True)
 assert len(tasks)==80 and counts['model']==counts['head']==240
 handle.remove();head_hook.remove();database.close();costs.update(model_observed_hooks=counts,wall_s=time.monotonic()-wall0,cpu_s=time.process_time()-cpu0,linux_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,cuda_peak_allocated=torch.cuda.max_memory_allocated() if device=='cuda' else None)
 dump(out/'costs.json',costs);print(json.dumps(costs),flush=True)
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
