from pathlib import Path
import hashlib,json,os,struct,zipfile
os.umask(0o077)
R=Path("/home/qq/hepta-razr-final-e20-20261229")
T=Path("/tmp/hepta-renewal-gles-phone-e20-20261231")
D=R/"hcsn-renewal-gles-phone-head-r1";G=R/"hcsn-renewal-gles-candidate-r1"
P=R/"hcsn-renewal-phone-port-r1";M=R/"hcsn-renewal-masked-readout-candidate-r2"
H=Path("/tmp/hepta-holdout020-final-e20-20261231")
cache={}
def pin(p):
 p=Path(p)
 assert p.is_file() and not p.is_symlink(),str(p)
 assert p.is_relative_to(R) or p.is_relative_to(T) or p.is_relative_to(H),str(p)
 if str(p) not in cache:
  raw=p.read_bytes();cache[str(p)]={"path":str(p),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
 return dict(cache[str(p)])
def checked(p,h,n=None):
 v=pin(p);assert v["sha256"]==h,(v,h)
 if n is not None:assert v["bytes"]==n,(v,n)
 return Path(p)
def refs(v):
 if isinstance(v,dict):
  if set(("path","bytes","sha256")).issubset(v):
   actual=pin(v["path"]);assert actual=={k:v[k] for k in ("path","bytes","sha256")},(actual,v)
  for child in v.values():refs(child)
 elif isinstance(v,list):
  for child in v:refs(child)
def load(p,h):
 p=checked(p,h);v=json.loads(p.read_text());refs(v);return v
def save(name,v):
 p=T/name
 with p.open("x",encoding="utf-8") as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write("\n")
 return pin(p)
def textfile(name,s):
 p=T/name
 with p.open("x",encoding="utf-8") as f:f.write(s)
 return pin(p)
def report(name,scope,p):
 return dict(name=name,scope=scope,source=pin(p))
def main():
 assert Path(__file__).resolve().parent==T and T.resolve()==T and T.is_dir()
 names=["SOURCE-MANIFEST-GLES-PHONE.json","DEPENDENCY-MANIFEST-GLES-PHONE.json","PUBLIC-SUMMARY.json",
        "README.zh.md","DEVICE-PROBE-HANDOFF.json","PUBLICATION-HANDOFF.json","FREEZE-GLES-PHONE.json","HANDOFF.json"]
 assert all(not (T/n).exists() for n in names),"create-only freeze outputs"
 b=load(D/"build-r1/BUILD-RESULT.json","dd469182e4b159e1c7425a569a4856de8cff5d570da319bf0201a68ed652d95d")
 n=load(T/"qualification-numeric-r1/RESULT.json","d06495731fdf326ddd9c4dfbde1c7f5fd3629b71bfe064b647ccf6b717cb22e9")
 g=load(T/"qualification-gl-lifecycle-r1/RESULT.json","059dd28a71e674f18d76a653110f25c9d23b0bfbf41c4b50acdc26b2ea20d437")
 f=load(T/"FIXTURE-MANIFEST.json","b7a5affbe2533c43bc0f1c857930d3698b01716170267579c248c5da2c404435")
 p=load(T/"probe-build-r2/RESULT.json","e0e318b71618b68697ea359fa40f525e012764ca33ef32f58ba32b4b04734266")
 h=load(H/"FREEZE-HOLDOUT020.json","66cc0d6164f9b464b1adb3633b780c7b901808343bbd04d7c70f64311dbe0ece")
 for v in (b,n,g,f,p):assert v["pass"] is True
 assert n["actual_jar"]==b["jar"]==g["actual_producer_jar"]==p["core_jar"]
 assert n["phone_calls"]==n["gpu_calls"]==g["phone_calls"]==g["gpu_calls"]==p["phone_calls"]==0
 numeric=n["actual_numeric_report"]
 assert numeric["pass"] and numeric["events"]==2688 and numeric["numeric_scalars"]==1190784
 assert numeric["host_assertions"]==140424 and numeric["dense_mock_calls"]==29689
 assert numeric["internal_test_injection"] and not numeric["public_cpu_fallback_exists"]
 assert numeric["synthetic_sequences"] and not numeric["weights_trained"]
 assert numeric["atol"]==numeric["rtol"]==3e-5 and len(numeric["profiles"])==2
 assert g["check_count"]==120 and g["mock_classes_excluded_from_production"] and not g["actual_hardware_executed"]
 assert p["core_class_bytes_preserved"] and p["no_legacy_or_mock_classes_packaged"] and p["actual_device_probe_pending"]
 entry=load(p["host_mock_entry_report"]["path"],p["host_mock_entry_report"]["sha256"])
 parser=load(p["parser_qualification"]["path"],p["parser_qualification"]["sha256"])
 cas=load(p["exact_canonical_D8_CAS_backport"]["path"],p["exact_canonical_D8_CAS_backport"]["sha256"])
 assert entry["pass"] and not entry["actual_device_or_GPU_execution"]
 e=entry["raw_probe_report"]
 assert e["pass"] and e["numeric_pass"] and e["cleanup_known"] and not e["selected_for_business"]
 assert e["rows_completed"]==41 and e["numeric_scalars_compared"]==18163 and e["expected_dense_calls"]==451
 assert "dispatchAttempts=451;" in e["kernel_diagnostics"] and "completedDense=451;" in e["kernel_diagnostics"]
 assert "HOST MOCK" in e["runtime_profile"] and e["teacher_forced_parent_graph"] and not e["new_model_operated_app"]
 assert e["ui_inputs"]==e["virtual_displays_created"]==0 and e["hard_driver_preemption"] is False
 assert e["atol"]==e["rtol"]==3e-5 and e["support_threshold"]==.5 and e["minimum_margin"]==.1
 assert len(e["primary_holdout_pairs"])==5 and all(x["criteria_pass"] for x in e["primary_holdout_pairs"])
 assert parser["pass"] and parser["report"]["checks"]==30 and parser["report"]["rejections"]==24
 assert parser["report"]["phone_calls"]==parser["report"]["gpu_calls"]==0 and parser["report"]["actual_parser_loaded"]
 assert cas["pass"] and len(cas["damaged_controls"])==6 and cas["missing_original_classes"]==[]
 assert f["row_count"]==41 and f["candidate_rows"]==28 and f["receipt_rows"]==13 and f["episode_count"]==3
 assert f["complete_original_success_episodes"]==2 and len(f["primary_verified_holdout_pairs"])==5
 assert f["states_are_teacher_forced_parent_graph"] and f["numeric_trace_remains_private"]
 assert not f["contains_original_UI_or_literal_note_text"] and not f["business_adoption_allowed"]
 assert f["phone_calls"]==f["model_calls"]==f["weight_updates"]==0
 assert f["sources"][0]["sha256"]==e["source_events_sha256"]
 assert f["sources"][1]["sha256"]==e["frozen_CPU_reference_sha256"]
 assert f["sources"][2]["sha256"]==e["source_plan_sha256"]
 assert f["fixture"]["sha256"]==e["fixture_sha256"]
 assert [x["coordinate"] for x in e["primary_holdout_pairs"]]==[21,22,22,21,23]
 for a,c in zip(numeric["profiles"],("HOST_F32_SEPARATE","HOST_F32_FMA")):
  assert a["profile"]==c and a["events"]==1344 and a["scalars"]==595392 and a["dense_calls"]==14784
 model=checked(P/"reference-r1/leased-stem-java-f64.bin","101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6",151768)
 head=checked(M/"experiment-r1/phone-readout-edited.f32le","936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929",7952)
 weights=struct.unpack("<1988f",head.read_bytes())
 assert all(v==0 for i,v in enumerate(weights) if i//71 not in (21,22,23) or i%71 in (68,69))
 mf=load(M/"FREEZE-MASKED-READOUT.json","d53420a383e252ea2f7d814d49b817745c58aa70ec1300b89d9e8b53cd1ab715")
 mock=load(g["mock_sources"]["path"],g["mock_sources"]["sha256"])
 assert mock["no_real_gpu"] and mock["production_jar_inclusion_prohibited"]
 with zipfile.ZipFile(b["jar"]["path"]) as core,zipfile.ZipFile(p["numeric_classes_jar"]["path"]) as combined:
  assert len(combined.namelist())==len(set(combined.namelist()))
  assert all(core.read(k)==combined.read(k) for k in core.namelist())
  add=set(combined.namelist())-set(core.namelist())
  prefix="org/trillionnium/hepta/hcsn/renewal/LeasedStemPhoneTrajectoryProbe"
  assert add=={prefix+".class"}|{prefix+"$"+x+".class" for x in ("Episode","Row","Pair","Fixture")}
 with zipfile.ZipFile(p["standalone_dex_jar"]["path"]) as dex:
  assert dex.namelist()==["classes.dex"]
  assert hashlib.sha256(dex.read("classes.dex")).hexdigest()==p["dex"]["sha256"]
 shader="7cd69f9b1ab4667b0104fad0ef92bcf0d940f8e6fd5b17afeac6abf90f8e2acb"
 pool="4cd12f2473e39bbb9a9ea2bf339e29bbddd9a5dfc15c4c010a4db5914a23f8d6"
 assert "shader="+shader+";weights="+pool+";" in e["kernel_diagnostics"]
 failed=T/"build_trajectory_probe_r1.py"
 assert "expected_probe" in failed.read_text()
 failure=T/"PROBE-BUILDER-R1-FAILURE.json";failure_v=json.loads(failure.read_text())
 assert failure_v["pass"] is False
 source=[]
 def own(path,role,target):
  v=pin(path);v.update(role=role,publication_relative_path=target);source.append(v)
 for v in b["sources"]:own(v["path"],"production","source/org/trillionnium/hepta/hcsn/renewal/"+Path(v["path"]).name)
 own(p["source"]["path"],"standalone_numeric_probe","probe/LeasedStemPhoneTrajectoryProbe.java")
 own(P/"source/org/trillionnium/hepta/hcsn/renewal/LeasedStemF64.java","unchanged_HOST_F64_reference","tests/reference/LeasedStemF64.java")
 own(n["test_source"]["path"],"HOST_numeric_test","tests/LeasedStemPhoneMixedQualification.java")
 for v in g["test_sources"]:own(v["path"],"HOST_lifecycle_test","tests/"+Path(v["path"]).name)
 own(parser["test_source"]["path"],"HOST_parser_test","tests/PhoneTrajectoryParserQualification.java")
 for v in mock["files"]:
  own(v["path"],"HOST_only_mock_never_package","tests/support/"+str(Path(v["path"]).relative_to(G/"tests/support")))
 for path in [D/"tools/build_host.py",T/"qualify_numeric_phone_r1.py",T/"qualify_gl_phone_r1.py",T/"build_historical_fixture_r1.py",T/"build_trajectory_probe_r2.py",Path(__file__)]:
  own(path,"HOST_recipe","tools/"+Path(path).name)
 assert len({v["publication_relative_path"] for v in source})==len(source)
 src=save("SOURCE-MANIFEST-GLES-PHONE.json",{"schema":"hepta.renewal-gles-phone.owned-source-manifest.v1",
  "files":source,"production_source_count":4,"standalone_probe_source_count":1,"no_APP_changes":True,
  "third_party_SDK_sources_or_binaries_included":False,"private_trajectory_contents_included":False})
 dependencies=save("DEPENDENCY-MANIFEST-GLES-PHONE.json",{"schema":"hepta.renewal-gles-phone.retained-exact-dependencies.v1",
  "files":list(cache.values()),"policy":"Retain these exact inputs; canonical013 compiler/Android/D8 are external dependencies, not publication payload.",
  "private_inputs":[f["fixture"],*f["sources"],parser["offsets"]],"runtime_assets":[pin(model),pin(head)],
  "hardware_probe_executed_here":False})
 qualifications=[
  report("production compilation","actual Java8 and Android bootclasspath compilation",D/"build-r1/BUILD-RESULT.json"),
  report("numerics","actual mixed class with HOST private injected separate/FMA dense",T/"qualification-numeric-r1/RESULT.json"),
  report("GL lifecycle","actual producer and unchanged legacy019 lease class under HOST EGL/GLES mocks",T/"qualification-gl-lifecycle-r1/RESULT.json"),
  report("historical fixture","read-only original episode/reference byte bindings",T/"FIXTURE-MANIFEST.json"),
  report("standalone probe","actual Java8/Android/DEX + HOST-mock full entry + parser + D8 backport",T/"probe-build-r2/RESULT.json")]
 summary={
  "schema":"hepta.renewal-gles-phone.public-HOST-summary.v1","pass":True,"scope":"HOST compilation, numerical simulation, lifecycle and actual standalone-entry qualification only",
  "production_jar_sha256":b["jar"]["sha256"],"probe_dex_jar_sha256":p["standalone_dex_jar"]["sha256"],
  "original_stem_dense_coefficients":37380,"independent_phone_coefficients":1988,"phone_weights_bytes":7952,
  "model_input_sha256":pin(model)["sha256"],"phone_weights_sha256":pin(head)["sha256"],
  "phone_head_abi":"hepta.phone-effect-support-28x71.v1","trained_phone_coordinates":{"21":"CLICK","22":"SET_TEXT","23":"FINISH"},
  "other_25_rows":"unchanged zero; untrained, not learned negative classes","protected_feature_columns":[68,69],
  "original_outputs":28,"independent_phone_outputs":28,"F64_state_values":316,"feature_values":71,
  "original_stem_ACT_rules_are_not_phone_action_semantics":True,
  "numeric_profiles":numeric["profiles"],"synthetic_events_total":2688,"synthetic_scalars_total":1190784,
  "HOST_numeric_assertions":140424,"HOST_GL_lifecycle_checks":120,"HOST_parser_checks":30,"HOST_parser_rejections":24,"DEX_corruption_rejections":6,
  "historical_entry":{"episodes":3,"rows":41,"candidates":28,"receipts":13,"scalars":18163,"dense_dispatches":451,
   "max_state_error":e["max_state_abs_error"],"max_feature_error":e["max_feature_abs_error"],
   "max_original_output_error":e["max_original_output_abs_error"],"max_phone_output_error":e["max_phone_output_abs_error"],
   "actual_GPU_execution":False,"teacher_forced_original_parent_graph":True},
  "frozen_actual_NPU020_holdout":{"independent_episode_count":1,"verified_primary_pairs":5,"new_head_closed_loop":False,
   "support_threshold":.5,"minimum_margin":.1,"atol":3e-5,"rtol":3e-5,"weights_updated":False,
   "scope":"One Notes episode not used for fitting; no independent successful JD/Flight holdout and no all-App generalization claim."},
  "shared_mode":"Explicit old GPU class and loader, exact acquire/release ABI, failure rejects with no standalone fallback.",
  "standalone_mode":"Explicit shell UID2000 and hepta-renewal-gles-[0-9a-f]{32}; no old GPU class on classpath.",
  "deadline":"All eleven dense operations receive the same event deadline. Probe uses one original deadline for all41 rows.",
  "blocking_driver":"Cancellation retires; cleanup waits for the actual call to return. No hard driver preemption claim.",
  "runtime_identity":"Actual shader, GL driver/device and Java runtime profile participate in identities; HOST identities are not device identities.",
  "shader_sha256":shader,"combined_F32_weight_pool_sha256":pool,
  "business_adoption_allowed":False,"actual_new_phone_head_device_probe_completed":False,
  "App_wiring_changed":False,"phone_calls":0,"APK_changes":0,"weight_updates":0,
  "remaining_business_gaps":["write_note macro and literal/target interpretation remain existing handwritten workflow.",
   "Only CLICK/SET_TEXT/FINISH have real masked supervision; OBSERVE and other phone heads are untrained.",
   "Historical state adoption follows verified original branches; no closed-loop new-head action selection has been accepted.",
   "One held-out Notes episode cannot qualify shopping, flight search, language instruction understanding or arbitrary apps."]}
 public=save("PUBLIC-SUMMARY.json",summary)
 device_files=[dict(role="probe_dex",source=p["standalone_dex_jar"],device_basename="probe.jar"),
  dict(role="unchanged_stem_model",source=pin(model),device_basename="stem.bin"),
  dict(role="unchanged_phone_head",source=pin(head),device_basename="phone.f32le"),
  dict(role="private_numeric_fixture",source=f["fixture"],device_basename="episodes.bin")]
 device=save("DEVICE-PROBE-HANDOFF.json",{
  "schema":"hepta.renewal-gles-phone.owner-executed-device-probe-handoff.v1",
  "execution_performed":False,"sole_device_operator":"ROOT","requires_signing":False,"requires_APK_install":False,
  "private_numeric_only":True,"no_original_UI_or_note_text":True,"ui_input_calls":0,"virtual_display_calls":0,
  "files":device_files,"pre_execution":"Verify staged bytes equal these SHA256 values; select a fresh private numeric probe directory and a fresh32hex process suffix.",
  "environment":{"CLASSPATH":"<DEVICE_DIR>/probe.jar"},
  "argv":["/system/bin/app_process","/system/bin","--nice-name=hepta-renewal-gles-<32lowerhex>",
   "org.trillionnium.hepta.hcsn.renewal.LeasedStemPhoneTrajectoryProbe",
   "<DEVICE_DIR>/stem.bin",pin(model)["sha256"],"<DEVICE_DIR>/phone.f32le",pin(head)["sha256"],
   "<DEVICE_DIR>/episodes.bin",f["fixture"]["sha256"],"120000"],
  "required_output":{"schema":"hepta.renewal-gles-phone.trajectory-numeric-probe.v1","pass":True,"numeric_pass":True,
   "cleanup_known":True,"rows_completed":41,"numeric_scalars_compared":18163,"expected_dense_calls":451,
   "model_sha256":pin(model)["sha256"],"phone_head_sha256":pin(head)["sha256"],"fixture_sha256":f["fixture"]["sha256"],
   "selected_for_business":False,"new_model_operated_app":False,"ui_inputs":0,"virtual_displays_created":0},
  "additional_acceptance":"Require actual Adreno driver/runtime profile (not HOST MOCK),451 dispatchAttempts/completedDense,5 original criterion results, exact receipt/clock and finite errors within fixed3e-5 absolute+relative limits.",
  "cleanup":"Only after the original process has returned and cleanup_known=true, remove the four exact staged files and its empty numeric directory. Unknown execution is reconciled using its original process identity; never blindly rerun.",
  "limitations":"A numeric device pass is not App integration, new semantic training, closed-loop business acceptance or a latency guarantee."})
 readme=textfile("README.zh.md","# 原数值 HCSN 与独立手机动作读出：GLES 候选\n\n"
  "此目录冻结 HOST 资格与单独设备数值探针。没有修改现有 App、既有 F64 参考、原始轨迹或已冻结读出 r2；本阶段没有手机调用。\n\n"
  "## 保留的模型边界\n\n"
  "原 37380 个 F32 dense 系数执行十次矩阵计算，新增独立 7952B（28×71 F32）手机读出执行第十一次。原 28 维 stem 输出与独立 28 维 phone 输出分别保留；316 维 F64 状态、慢参数、非线性和事件时钟不改。只有手机坐标21 CLICK、22 SET_TEXT、23 FINISH有真实效果来源的约束；其余25行仍未训练，不是负类。\n\n"
  "共享 App 模式必须显式绑定实际旧 GPU 类、loader 和 acquire/release ABI，失败直接拒绝。独立探针只允许 UID2000、专用进程名和不含旧 GPU 类的 classpath。所有11层使用同一事件截止时间；本探针41行共用一个原始总截止时间。取消只退休，驱动真实返回后再清理，不宣称硬中断。\n\n"
  "## 实际完成的 HOST 资格\n\n"
  "两个显式 F32 舍入模型：2688个合成事件、1190784个标量比较；实际生产 GL 类在 HOST mock 下120项生命周期检查；实际历史入口3段完整记录、41行、451次dense、18163个标量；解析器30项含24个拒绝反例；DEX精确CAS回退检查含6个损坏反例。完整结果分开存放，不把模拟 GL 叫作硬件执行。\n\n"
  "真实020 NPU Notes是未参与 r2 求解的一条留出轨迹。5个有真实effect/terminal来源的动作对满足冻结的0.5支持阈值和0.1 margin。状态沿原经验证分支重放，原OBSERVE兄弟坐标未训练且为0，因此这不是完整动作分类准确率或新模型闭环操作成功率。write_note宏、文字解释和目标选择仍由既有workflow承担；没有独立成功JD/Flight留出。\n\n"
  "## 可复现输入与输出\n\n"
  "SOURCE-MANIFEST-GLES-PHONE.json列自有源码，DEPENDENCY-MANIFEST列精确外部输入。公开源码不包含SDK、二进制模型、用户原始UI/便签文字或私有轨迹。private fixture虽然不含UI或原文字，仍按私有数值轨迹保留。所有准入用原文件SHA，禁止重新拟合权重或调整阈值。\n\n"
  "DEVICE-PROBE-HANDOFF.json给出ROOT唯一设备执行者可用的四个文件和app_process入口；本冻结只记录该入口已在HOST执行，新增phone-head硬件执行仍待完成。真实设备的model/core/head identity依赖实际驱动及Java运行时，不能沿用HOST身份。\n\n"
  "## 保留的失败\n\n"
  "build_trajectory_probe_r1.py在Python解析阶段失败，原因是生成器字符串替换对Java嵌套类名的美元符号做了替换解释。原脚本和失败记录保留。r2仅修构建配方的字面量生成，实际生产Java/JAR与探针Java未改。此冻结不将旧失败改写为通过。\n")
 publication=save("PUBLICATION-HANDOFF.json",{
  "schema":"hepta.renewal-gles-phone.owned-source-publication-handoff.v1","published":False,
  "source_manifest":src,"files":source+[dict(**public,publication_relative_path="PUBLIC-SUMMARY.json"),
   dict(**readme,publication_relative_path="README.zh.md")],
  "exclude":[".hepta-lock-*","private numeric fixture/offsets/episode plans","raw phone UI and receipts",
   "SDK/JDK/Android binaries","DEX/JAR/model/phone-head binary assets","credentials and signing metadata"],
  "tests_require_exact_private_fixture":"Historical tests are complete locally; public source explicitly requires separately authorized exact trajectory inputs.",
  "no_Git_calls":True})
 freeze=save("FREEZE-GLES-PHONE.json",{
  "schema":"hepta.renewal-gles-phone.HOST-qualified-freeze.v1","pass":True,
  "scope":"Independent original-stem plus frozen phone-head GLES numeric candidate; no App deployment or hardware acceptance claimed.",
  "production_jar":b["jar"],"probe_dex":p["standalone_dex_jar"],"source_manifest":src,"dependencies":dependencies,
  "qualifications":qualifications,"parser":p["parser_qualification"],"dex_backport":p["exact_canonical_D8_CAS_backport"],
  "F64_preservation":n["reference_preservation"],"frozen_holdout":pin(H/"FREEZE-HOLDOUT020.json"),
  "frozen_masked_readout":pin(M/"FREEZE-MASKED-READOUT.json"),
  "public_summary":public,"readme":readme,"device_handoff":device,"publication_handoff":publication,
  "failed_recipe_preserved":[pin(failed),pin(failure)],"freeze_script":pin(__file__),
  "production_source_edits_in_this_freeze":0,"weight_updates":0,"phone_calls":0,"actual_device_probe_pending":True,
  "business_adoption_allowed":False,"all_blockers_closed":False})
 handoff=save("HANDOFF.json",{"schema":"hepta.renewal-gles-phone.handoff.v1","pass":True,"freeze":freeze,
  "device_handoff":device,"source_manifest":src,"publication_handoff":publication,"production_jar":b["jar"],
  "probe_dex":p["standalone_dex_jar"],"hardware_execution_pending":True,"business_adoption_allowed":False})
 print(json.dumps({"pass":True,"freeze":freeze,"handoff":handoff,"device":device,"publication":publication,"source_manifest":src,"source_file_count":len(source)},ensure_ascii=False),flush=True)
if __name__=="__main__":main()
