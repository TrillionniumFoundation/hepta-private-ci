"""Exact bounded tokenizer-only admission, shared by CPU probe and later GPU replay.

This module never imports Torch, a model class, optimizers, or a network client.
It calls only the supplied fixed tokenizer and returns ordinary Python values.
"""
from benchmark_contract import FORMATS,TOKENIZER_CALLS,prompt,need

def run_tokenizer_contract(tokenizer, rows, counter=None):
 if counter is None:counter={'started':0,'returned':0}
 need(counter=={'started':0,'returned':0},'fresh_tokenizer_counter')
 need(len(rows)==32 and sum(len(r['answers']) for r in rows)==33,'tokenizer_rows_and_aliases')
 need(type(tokenizer).__name__=='Qwen2TokenizerFast' and tokenizer.is_fast,'fixed_fast_tokenizer_class')
 need(tokenizer.padding_side=='left' and tokenizer.pad_token_id is not None and tokenizer.eos_token_id is not None,'left_pad_and_special_tokens')
 def call(fn,*args,**kwargs):
  need(counter['started']<TOKENIZER_CALLS,'tokenizer_call_cap')
  counter['started']+=1
  value=fn(*args,**kwargs)
  counter['returned']+=1
  return value
 def encode(text):
  value=call(tokenizer.encode,text,add_special_tokens=True)
  need(type(value) is list and all(type(i) is int and 0<=i<2**31 for i in value),'token_ids')
  return value
 prompts={}; batches={}; answers=[]; boundaries=[]
 for template in FORMATS:
  table=[]
  for index,row in enumerate(rows):
   text=prompt(template,row['country']);ids=encode(text)
   need(0<len(text.encode())<=4096 and 1<=len(ids)<=64,'prompt_64_tokens')
   table.append({'row':index,'m49':row['m49'],'prompt':text,'input_ids':ids})
  prompts[template]=table
 for index,row in enumerate(rows):
  for alias,answer in enumerate(row['answers']):
   plain=encode(answer);spaced=encode(' '+answer)
   need(1<=len(plain)<=8 and 1<=len(spaced)<=8,'every_accepted_answer_8_tokens')
   answers.append({'row':index,'m49':row['m49'],'alias':alias,'answer':answer,
                   'plain_ids':plain,'leading_space_ids':spaced})
 for template in FORMATS:
  for index,row in enumerate(rows):
   item=prompts[template][index];prefix=item['input_ids']
   for alias,answer in enumerate(row['answers']):
    text=item['prompt']+' '+answer;ids=encode(text)
    need(ids[:len(prefix)]==prefix,'exact_prompt_answer_token_boundary')
    suffix=ids[len(prefix):];need(1<=len(suffix)<=8,'exact_suffix_8_tokens')
    boundaries.append({'template':template,'row':index,'m49':row['m49'],'alias':alias,
                       'full_ids':ids,'prefix_tokens':len(prefix),'target_suffix_ids':suffix})
 for template in FORMATS:
  texts=[r['prompt'] for r in prompts[template]]
  batch=call(tokenizer,texts,padding=True,return_attention_mask=True,return_tensors=None)
  need(set(batch)=={'input_ids','attention_mask'},'exact_tokenizer_batch_fields')
  ids=batch['input_ids'];masks=batch['attention_mask'];width=max(len(r['input_ids']) for r in prompts[template])
  need(len(ids)==len(masks)==32 and 1<=width<=64,'padded_batch_shape')
  for index,row in enumerate(prompts[template]):
   count=width-len(row['input_ids'])
   need(ids[index]==[tokenizer.pad_token_id]*count+row['input_ids'],'left_pad_token_identity')
   need(masks[index]==[0]*count+[1]*len(row['input_ids']) and masks[index][-1]==1,'left_pad_mask_identity')
  batches[template]={'input_ids':ids,'attention_mask':masks,'width':width}
 need(counter=={'started':TOKENIZER_CALLS,'returned':TOKENIZER_CALLS},'exact_tokenizer_schedule')
 return {'schema':'new32-six-format-tokenizer-view-v1','rows':32,'accepted_answers':33,
         'calls':dict(counter),'prompt_encodes':192,'standalone_answer_encodes':66,
         'prompt_answer_boundary_encodes':198,'padded_batch_encodes':6,
         'tokenizer_class':type(tokenizer).__name__,'padding_side':'left',
         'pad_token_id':tokenizer.pad_token_id,'eos_token_id':tokenizer.eos_token_id,
         'prompts':prompts,'answers':answers,'boundaries':boundaries,'batches':batches,
         'row_dropping':False,'target_calls':0,'training':0,'editor_calls':0}
