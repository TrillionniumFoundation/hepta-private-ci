"""Mechanical source derivation from the frozen D8 worker; not an experiment."""
import ast, difflib, hashlib, json, os, pathlib, textwrap

ROOT=pathlib.Path(__file__).resolve().parent
OLD=ROOT.parent/'wsp_E3_eight_subsets_v90/source'
PINS={'worker_common.py':'4393fb3c1283ef4a7154514daae5ea2b1182cd7ef96e1409f60e93179740e505',
 'validation_worker.py':'5bb9a530277aab4122ea09fa67a0bd6d2363e43fb406ab2b6af0eac1002c648c',
 'public_support.py':'74915cb95d3dd7b362112c38589bc24975a5237ead891a81c08d0f8707b0dfd7',
 'candidate_words.py':'066f4deb47f62e3e9abeafdc99ac8e09bdc2329079ae2536db29acb619de8644',
 'candidate_binding.py':'f8a53e0d34968e30536785ebd26848de9413cb42425fcf01caa645aaf60c3990'}
def replace_once(s,a,b):
 if s.count(a)!=1:raise ValueError('unique source replacement '+a[:90])
 return s.replace(a,b)
def method(s,name,replacement):
 tree=ast.parse(s);cls=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='Validator')
 item=next(x for x in cls.body if isinstance(x,ast.FunctionDef) and x.name==name)
 lines=s.splitlines(True)
 return ''.join(lines[:item.lineno-1])+textwrap.indent(textwrap.dedent(replacement).strip()+'\n','    ')+''.join(lines[item.end_lineno:])
def main():
 originals={}
 for n,pin in PINS.items():
  b=(OLD/n).read_bytes()
  if hashlib.sha256(b).hexdigest()!=pin:raise ValueError('D8 source identity '+n)
  originals[n]=b.decode()
 changed=dict(originals)
 s=changed['public_support.py']
 s=replace_once(s,'phase in ("A", "B", "D")','phase in ("A", "B", "D", "H")')
 changed['public_support.py']=s
 s=changed['worker_common.py']
 s=replace_once(s,'"D": {\'forwards\': 1248, \'rows\': 30288, \'input_slots\': 245022, \'mask_slots\': 1068408, \'hashes\': 18},',
  '"D": {\'forwards\': 1248, \'rows\': 30288, \'input_slots\': 245022, \'mask_slots\': 1068408, \'hashes\': 18},\n    "H": {"forwards":224,"rows":4936,"input_slots":80032,"mask_slots":328320,"hashes":8},')
 s=replace_once(s,'1 <= self.generation_width <= 32 and','1 <= self.generation_width <= (64 if o.phase_id == "H" else 32) and')
 s=replace_once(s,'if self.phase_id == "D":','if self.phase_id in ("D", "H"):')
 s=replace_once(s,'require(set(self.input_raw) == expected_inputs, "phase_exact_input_allowlist")',
  'if self.phase_id == "H":\n            expected_inputs |= {"BENCHMARK_NEW32.json", "EXPOSURE_UNION160.json", "ADAM_C82_2688.f32le",\n                                "C82_ENDPOINT_PROVENANCE.json", "TOKENIZER_ADMISSION.json"}\n        require(set(self.input_raw) == expected_inputs, "phase_exact_input_allowlist")')
 s=replace_once(s,'input_phase = "B" if self.phase_id == "D" else self.phase_id','input_phase = "B" if self.phase_id in ("D", "H") else self.phase_id')
 s=s.replace('self.phase_id in ("B", "D")','self.phase_id in ("B", "D", "H")')
 changed['worker_common.py']=s
 s=changed['validation_worker.py']
 s=s.replace('Eight fixed diagnostic subsets of the single retained E3 word set.','Three fixed pre-existing endpoints on source-excluded32 entities and six fixed prompts.')
 s=replace_once(s,'from worker_common import WorkerBase, NAMES, FORMATS, ORIGINAL_MANIFEST_SHA, ORIGINAL_SUPPORT_SHA',
  'from worker_common import WorkerBase, NAMES, ORIGINAL_MANIFEST_SHA, ORIGINAL_SUPPORT_SHA\nfrom benchmark_contract import ARMS, FORMATS, PRIMARY_FORMATS, TOKENIZER_CALLS, validate_data, prompt\nfrom tokenizer_contract import run_tokenizer_contract')
 s=replace_once(s,'MASKS = tuple(format(i, "03b") for i in range(8))','C82_ARCHIVE_SHA = "604289be365bdf64373d878c4a9e5d5f54b09b652881080dc417ecd15c92e6ee"\nE3_MANIFEST_SHA = "fd74261363cf33328939137dcf93ea45cb6598c2ba4f8992b949f9459abaca09"')
 s=s.replace('self.current_mask','self.current_arm').replace('self.completed_masks','self.completed_arms')
 s=s.replace('self.phase_id == "D", "eight_subset_diagnostic_phase"','self.phase_id == "H", "new_entity_endpoint_evaluation_phase"')
 s=replace_once(s,'self.factorial = None','self.paired = None\n        self.admission_counter = {"started":0,"returned":0}\n        self.endpoint_bytes = self.endpoint_budgets = self.endpoint_manifests = None\n        self.data = self.exposure = self.rows = self.admission = None')
 s=method(s,'select_arm',r'''
 def select_arm(self, arm):
     require(arm == ARMS[len(self.completed_arms)] and self.failure is None, "fixed_three_endpoint_order")
     require(self.current_arm is None or self.restore_complete, "prior_arm_restored")
     self.current_arm = arm
     self.arm_candidate = self.endpoint_bytes[arm]
     self.arm_budget = self.endpoint_budgets[arm]
     require(len(self.arm_candidate) == 10752 and self.arm_budget["admitted"] is True, "whole_fixed_endpoint")
     self.edit_attempted = self.edit_complete = self.restore_attempted = self.restore_complete = False
     self.restoration = {"attempted":False,"completed":False,"regenerated_rows":0,
         "scope":"ordinary Python finally; no process-kill/device-loss/concurrent-service atomicity claim"}
     self.arm_records[arm] = {"endpoint":arm,"support_order":["gate","up","down"],
         "word_sha256":hashlib.sha256(self.arm_candidate).hexdigest(),"budget":self.arm_budget,
         "expected_full_manifest":self.endpoint_manifests[arm],
         "new_editor_or_DAG_or_training":False,"selection_or_interpolation_or_projection":False}
 ''')
 s=method(s,'candidate_preflight',r'''
 def candidate_preflight(self):
     """Only frozen input/endpoint checks; no quality read, model, solve or training."""
     values = {}
     for name,item in self.config["inputs"].items():
         raw = base64.b64decode(item["base64"],validate=True)
         require(len(raw)==item["bytes"] and hashlib.sha256(raw).hexdigest()==item["sha256"], "preflight_input:"+name)
         values[name]=raw
     original = values["ORIGINAL_2688.f32le"]
     self.candidate = values["CANDIDATE_2688.f32le"]
     self.budget = validate_candidate(original,self.candidate,ORIGINAL_SUPPORT_SHA)
     self.binding = verify_binding(values["CANDIDATE_BINDING.json"],values["CANDIDATE_PROGRAM.json"],self.candidate,self.budget)
     require(hashlib.sha256(self.candidate).hexdigest()==FULL_CANDIDATE_SHA and
             hashlib.sha256(values["CANDIDATE_PROGRAM.json"]).hexdigest()==PROGRAM_SHA,"original_E3_endpoint")
     provenance = json.loads(values["C82_ENDPOINT_PROVENANCE.json"])
     require(provenance["schema"]=="c82-opaque-endpoint-provenance-v1" and
             provenance["archive"]["sha256"]==C82_ARCHIVE_SHA and provenance["archive"]["bytes"]==3210826 and
             provenance["quality_members_read"]==[] and provenance["new_target_or_training_calls"]==0,
             "opaque_C82_original_archive_provenance")
     adam = values["ADAM_C82_2688.f32le"]
     require(len(adam)==provenance["endpoint"]["bytes"]==10752 and
             hashlib.sha256(adam).hexdigest()==provenance["endpoint"]["sha256"] and
             provenance["parent_support_sha256"]==provenance["restored_support_sha256"]==ORIGINAL_SUPPORT_SHA and
             provenance["parent_parameter_manifest_sha256"]==ORIGINAL_MANIFEST_SHA,
             "exact_already_fixed_C82_words_and_parent")
     self.endpoint_bytes={"parent":original,"E3":self.candidate,"Adam_C82":adam}
     self.endpoint_budgets={name:validate_candidate(original,raw,ORIGINAL_SUPPORT_SHA) for name,raw in self.endpoint_bytes.items()}
     require(self.endpoint_budgets["parent"]["word_changes"]==0 and
             self.endpoint_budgets["E3"]["word_changes"]==2688,"fixed_support_word_counts")
     self.endpoint_manifests={"parent":ORIGINAL_MANIFEST_SHA,"E3":E3_MANIFEST_SHA,
         "Adam_C82":provenance["candidate_parameter_manifest_sha256"]}
     self.data=json.loads(values["BENCHMARK_NEW32.json"])
     self.exposure=json.loads(values["EXPOSURE_UNION160.json"])
     self.rows=validate_data(self.data,self.exposure)
     self.admission=json.loads(values["TOKENIZER_ADMISSION.json"])
     require(self.admission["schema"]=="new32-tokenizer-only-admission-v1" and self.admission["completed"] is True and
             self.admission["target_calls"]==self.admission["editor_calls"]==self.admission["training_calls"]==0 and
             self.admission["data_sha256"]==hashlib.sha256(values["BENCHMARK_NEW32.json"]).hexdigest() and
             self.admission["exposure_sha256"]==hashlib.sha256(values["EXPOSURE_UNION160.json"]).hexdigest() and
             self.admission["source_sha256"]["tokenizer_contract.py"]==self.config["worker_sources"]["tokenizer_contract.py"]["sha256"] and
             self.admission["source_sha256"]["benchmark_contract.py"]==self.config["worker_sources"]["benchmark_contract.py"]["sha256"] and
             self.admission["source_sha256"]["scoring.py"]==self.config["worker_sources"]["scoring.py"]["sha256"],
             "successful_exact_tokenizer_admission_binding")
 ''')
 # New tokenizer qualification is repeated as a bounded no-forward identity check on the actual GPU producer.
 anchor='        self.phase("frozen_WikiText_inputs_without_teacher")'
 replacement='''        self.phase("new32_tokenizer_admission_replay_before_any_forward")
        view=run_tokenizer_contract(self.tok,self.rows,self.admission_counter)
        require(view==self.admission["view"],"exact_CPU_admission_and_target_tokenizer_view")
        self.files.json("TOKENIZER_CHECK.json",{"exact_view_equal":True,"target_forwards_before_check":self.meter.started,
            "view":view})
        require(self.meter.started==0,"tokenizer_gate_before_target_forward")
        self.phase("frozen_WikiText_inputs_without_teacher")'''
 s=replace_once(s,anchor,replacement)
 s=s.replace('condition in MASKS, "fixed_D8_PPL_condition"','condition in ARMS, "fixed_three_endpoint_PPL_condition"')
 s=s.replace('self.ppl_calls < 192','self.ppl_calls < 72')
 s=replace_once(s,'condition in MASKS + ("restored",)','condition in ARMS + ("restored",)')
 s=s.replace('(condition != "restored" or template == "train")','(condition != "restored" or template == "capital_field")')
 s=s.replace('"/test114"','"/new32"')
 s=replace_once(s,'        scoring.set_template(template)\n        rows = self.split["test"]\n        prompts = [scoring.make_prompt(x, None) for x, answers in rows]',
  '        rows = [(r["country"],r["answers"]) for r in self.rows]\n        prompts = [prompt(template,x) for x,answers in rows]')
 s=s.replace('len(prompts) == 114','len(prompts) == 32').replace('range(0, 114, 32)','range(0, 32, 32)')
 s=s.replace('1 <= ids.shape[1] <= 32','1 <= ids.shape[1] <= 64')
 s=replace_once(s,'            width, input_ids, attention = int(ids.shape[1]), ids.tolist(), masks.tolist()',
  '''            width, input_ids, attention = int(ids.shape[1]), ids.tolist(), masks.tolist()
            frozen=self.admission["view"]["batches"][template]
            require({"input_ids":input_ids,"attention_mask":attention,"width":width}==frozen,
                    "every_arm_exact_admitted_prompt_tokens")''')
 s=s.replace('self.generate_calls < 132','self.generate_calls < 19')
 s=s.replace('"split": "test", "row": start + j','"split": "new32_known_source_excluded", "row": start + j,\n                    "m49":self.rows[start+j]["m49"],"iso3":self.rows[start+j]["iso3"]')
 s=s.replace('self.generation_rows < 3762','self.generation_rows < 608')
 s=s.replace('self.generation_rows // 512','self.generation_rows // 128').replace('max_line=12264','max_line=16384')
 s=s.replace('len(returned) == 114','len(returned) == 32').replace('"rows": 114','"rows": 32').replace(' / 114',' / 32')
 s=s.replace('"mask": self.current_arm','"endpoint": self.current_arm')
 s=replace_once(s,'        self.edit_complete = True',
  '        require(self.candidate_identity["canonical_parameter_manifest_sha256"]==self.endpoint_manifests[self.current_arm],\n                "whole_actual_model_equals_precommitted_endpoint")\n        self.edit_complete = True')
 s=s.replace('self.evaluate("restored", "train")','self.evaluate("restored", "capital_field")')
 s=s.replace('self.generations["000/train"]','self.generations["parent/capital_field"]')
 s=s.replace('"regenerated_template": "train"','"regenerated_template": "capital_field"')
 s=s.replace('"all_114_generation_token_lists_and_strings_identical"','"all_32_generation_token_lists_and_strings_identical"')
 s=method(s,'compute_factorial_diagnostics',r'''
 def compute_paired_diagnostics(self):
     """All predeclared endpoint pairs, formats and metrics; no selection/inference."""
     require(self.completed_arms==list(ARMS) and self.generation_rows==608 and
             self.generate_calls==self.generate_calls_returned==self.batch_decode_calls==19 and
             self.ppl_calls==72 and self.tokenizer_calls==20 and self.full_hash_returned==8 and
             self.admission_counter=={"started":TOKENIZER_CALLS,"returned":TOKENIZER_CALLS},
             "complete_predeclared_three_endpoint_schedule")
     metrics=("correct","strict_firstline_exact","strict_fullgeneration_exact")
     identity=("row","m49","iso3","input","answers","prompt","input_ids","attention_mask")
     pairs=(("E3","parent"),("Adam_C82","parent"),("E3","Adam_C82"))
     summary={};per_entity=[]
     for template in FORMATS:
         for row in range(32):
             observed=[self.generations[a+"/"+template][row] for a in ARMS]
             require(all(all(x[k]==observed[0][k] for k in identity) for x in observed),"paired_entity_and_token_identity")
             per_entity.append({"m49":observed[0]["m49"],"row":row,"template":template,
                 "values":{a:{metric:bool(self.generations[a+"/"+template][row][metric]) for metric in metrics} for a in ARMS}})
         summary[template]={}
         for left,right in pairs:
             record={}
             for metric in metrics:
                 x=[int(r[metric]) for r in self.generations[left+"/"+template]]
                 y=[int(r[metric]) for r in self.generations[right+"/"+template]]
                 record[metric]={"left_correct":sum(x),"right_correct":sum(y),"difference":sum(x)-sum(y),
                     "improved":sum(a>b for a,b in zip(x,y)),"worsened":sum(a<b for a,b in zip(x,y)),
                     "both_correct":sum(a==b==1 for a,b in zip(x,y)),"both_wrong":sum(a==b==0 for a,b in zip(x,y))}
             summary[template][left+"_vs_"+right]=record
     primary={a:sum(self.secondary[a+"/"+t]["strict_firstline_exact"] for t in PRIMARY_FORMATS) for a in ARMS}
     self.paired={"predeclared_primary":{"formats":list(PRIMARY_FORMATS),"metric":"strict_firstline_exact",
         "denominator_per_endpoint":64,"correct":primary,
         "differences":{a+"_vs_"+b:primary[a]-primary[b] for a,b in pairs}},
         "all_pairs_and_formats":summary,"per_entity":per_entity,
         "fixed_first32_not_population_random_sample":True,"two_formats_per_entity_are_not_independent_entities":True,
         "no_p_value_or_population_inference":True,"selection_or_repair":False}
 ''')
 s=s.replace('for mask in MASKS:','for arm in ARMS:').replace('self.select_arm(mask)','self.select_arm(arm)')
 s=s.replace('self.evaluate(mask, template)','self.evaluate(arm, template)').replace('self.perplexity(mask)','self.perplexity(arm)')
 s=s.replace('self.restorations[mask]','self.restorations[arm]').replace('"mask": mask','"endpoint": arm')
 s=s.replace('self.completed_arms.append(mask)','self.completed_arms.append(arm)')
 s=s.replace('"compared_to": "000/train"','"compared_to": "parent/capital_field"')
 s=s.replace('self.compute_factorial_diagnostics()','self.compute_paired_diagnostics()')
 start=s.index('            self.files.json("SECONDARY_SCORES.json",')
 stop=s.index('        return 0 if success else 2',start)
 s=s[:start]+'''            self.files.json("SECONDARY_SCORES.json",{"all_six_formats_precommitted_before_external_labels":True,
                "scores":self.secondary,"paired":self.paired,"used_for_selection":False})
            self.files.json("RESULT.json",{"schema":"wsp-known-source-excluded32-three-endpoint-v1",
                "scientific_key":self.config["key"],"phase":"H","completed":success,
                "completed_endpoints":self.completed_arms,"fixed_endpoints":list(ARMS),"arm_records":self.arm_records,
                "predeclared_primary":None if self.paired is None else self.paired["predeclared_primary"],
                "author_prefix_secondary_scores":self.primary,"strict_scores_all_formats":self.secondary,
                "WikiText_PPL":self.ppl_results,"endpoint_budgets":self.endpoint_budgets,
                "restorations":self.restorations,"final_behavior_restoration":self.restoration,
                "failure":self.failure,"operations":costs["operations"],"new_editor_or_DAG_calls":0,
                "new_training":0,"all_history_or_pretraining_novelty_claimed":False,
                "known_source_exclusion_entities":160,"selected_new_entities":32,
                "original_B_and_D8_results_not_revised":True,"candidate_acceptance_performed":False,
                "selected_best_endpoint":None,"production_model_published":False,"live_service_changed":False})
''' +s[stop:]
 s=replace_once(s,'"tokenizer_call_sites": self.tokenizer_calls, "batch_decode_calls": self.batch_decode_calls,',
  '"tokenizer_call_sites": self.tokenizer_calls + self.admission_counter["started"],\n                "tokenizer_admission_calls_started":self.admission_counter["started"],\n                "tokenizer_admission_calls_returned":self.admission_counter["returned"],\n                "tokenizer_scientific_input_call_sites":self.tokenizer_calls,"batch_decode_calls":self.batch_decode_calls,')
 s=replace_once(s,'"candidate_binding.py", "validation_worker.py"}, "validation_source_closure")',
  '"candidate_binding.py", "validation_worker.py", "benchmark_contract.py", "tokenizer_contract.py"}, "validation_source_closure")')
 changed['validation_worker.py']=s
 (ROOT/'source_diffs').mkdir(exist_ok=True)
 records=[]
 for name,text in changed.items():
  ast.parse(text)
  p=ROOT/'source'/name
  with p.open('x') as f:f.write(text);f.flush();os.fsync(f.fileno())
  diff=''.join(difflib.unified_diff(originals[name].splitlines(True),text.splitlines(True),fromfile='D8/'+name,tofile='new32/'+name))
  with (ROOT/'source_diffs'/(name+'.diff')).open('x') as f:f.write(diff)
  b=p.read_bytes();records.append({'name':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'D8_source_sha256':PINS[name]})
 with (ROOT/'SCIENTIFIC_SOURCE_DERIVATION.json').open('x') as f:json.dump({'files':records,'source_only':True,'model_calls':0,'execution_approved':False},f,indent=2);f.write('\n')
 print(json.dumps(records))

if __name__=='__main__':main()
