import pathlib,subprocess,json,time,os,hashlib
root=pathlib.Path("/home/qian-qi/work/hepta-decentral-native-ed6d");repo=root/"current-base";ev=root/"evidence-current-base";ev.mkdir(exist_ok=True)
commit="cd0a961152013bdd93da42261c04750ce4fcb0ea"
receipt={"source_commit":commit,"source_state":"working-tree-overlay","setup":[],"steps":[]}
def setup(argv,timeout=180):
 t=time.time();p=subprocess.run(argv,capture_output=True,text=True,timeout=timeout)
 item={"argv":argv,"exit_code":p.returncode,"seconds":time.time()-t,"stdout":p.stdout,"stderr":p.stderr};receipt["setup"].append(item);print(json.dumps(item),flush=True)
 (ev/"validation.json").write_text(json.dumps(receipt,indent=2)+"\n")
 if p.returncode:raise SystemExit(p.returncode)
setup(["git","-C",str(root/"repo"),"fetch","--depth=1","--filter=blob:none","--no-tags","origin",commit])
instructions=subprocess.check_output(["git","-C",str(root/"repo"),"diff","--stat","f7b7fde8da1ef3c96ef904e51eeef686faf538b6",commit,"--","AGENTS.md","codex-rs/AGENTS.md","codex-rs/hepta-neuron/AGENTS.md"],text=True)
assert instructions=="","applicable AGENTS changed; reread before applying"
setup(["git","-C",str(root/"repo"),"worktree","add","--no-checkout","--detach",str(repo),commit])
setup(["git","-C",str(repo),"sparse-checkout","init","--cone"])
setup(["git","-C",str(repo),"sparse-checkout","set","codex-rs",".cargo","scripts"])
setup(["git","-C",str(repo),"checkout","--detach",commit])
receipt["source_tree"]=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD^{tree}"],text=True).strip()
assert subprocess.check_output(["git","-C",str(repo),"status","--porcelain"],text=True)==""
patch=root/"evidence/target_energy_formatted.patch";receipt["patch_sha256"]=hashlib.sha256(patch.read_bytes()).hexdigest()
setup(["git","-C",str(repo),"apply","--check",str(patch)])
setup(["git","-C",str(repo),"apply",str(patch)])
paths=["codex-rs/hepta-neuron/src/head_learning_contract.rs","codex-rs/hepta-neuron/src/head_learning_contract_tests.rs"]
receipt["source_sha256_before"]={p:hashlib.sha256((repo/p).read_bytes()).hexdigest() for p in paths}
env=os.environ.copy();env["PATH"]="/home/qian-qi/.cargo/bin:"+env.get("PATH","");env["CARGO_TARGET_DIR"]=str(root/"target-current-base");env["CARGO_BUILD_JOBS"]="4";env["CARGO_PROFILE_DEV_DEBUG"]="0";env["CARGO_PROFILE_TEST_DEBUG"]="0";env["CARGO_INCREMENTAL"]="0"
receipt["environment"]={k:env[k] for k in ["CARGO_TARGET_DIR","CARGO_BUILD_JOBS","CARGO_PROFILE_DEV_DEBUG","CARGO_PROFILE_TEST_DEBUG","CARGO_INCREMENTAL"]}
receipt["rustc"]=subprocess.check_output(["/home/qian-qi/.cargo/bin/rustc","-Vv"],cwd=repo/"codex-rs",env=env,text=True)
overall=0
for name,argv in [("neuron_crate_regression",["/home/qian-qi/.cargo/bin/just","test","-p","codex-hepta-neuron"]),("format",["/home/qian-qi/.cargo/bin/just","fmt"])]:
 t=time.time()
 with (ev/(name+".stdout.log")).open("wb") as out,(ev/(name+".stderr.log")).open("wb") as err:p=subprocess.run(argv,cwd=repo/"codex-rs",env=env,stdout=out,stderr=err,timeout=2700)
 item={"name":name,"argv":argv,"exit_code":p.returncode,"seconds":time.time()-t};receipt["steps"].append(item)
 (ev/"validation.json").write_text(json.dumps(receipt,indent=2)+"\n");print(json.dumps(item),flush=True);print((ev/(name+".stderr.log")).read_text()[-7000:],flush=True)
 if p.returncode:overall=p.returncode;break
receipt["source_sha256_after"]={p:hashlib.sha256((repo/p).read_bytes()).hexdigest() for p in paths}
receipt["git_status"]=subprocess.check_output(["git","-C",str(repo),"status","--porcelain"],text=True)
receipt["exit_code"]=overall
(ev/"validation.json").write_text(json.dumps(receipt,indent=2)+"\n")
(ev/"formatted.patch").write_bytes(subprocess.check_output(["git","-C",str(repo),"diff","--",*paths]))
print(json.dumps({"complete":True,"source_commit":commit,"source_tree":receipt["source_tree"],"source_sha256_before":receipt["source_sha256_before"],"source_sha256_after":receipt["source_sha256_after"],"steps":receipt["steps"],"exit_code":overall}),flush=True)
raise SystemExit(overall)
