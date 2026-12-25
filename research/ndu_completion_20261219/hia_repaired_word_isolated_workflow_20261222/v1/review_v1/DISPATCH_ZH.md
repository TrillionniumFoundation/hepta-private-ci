# 固定隔离 12＋4 的派发说明（仅供 Root 审阅）
1. 新根固定为 /home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1；本稿没有执行任何请求。所有实际 effects 仍由 Root 唯一派发。
2. SOURCE_BINDINGS.json 2361 B / 13e735c811fc548e766881aef3d73993c3f2fb470e49fe0900d2eadbe1666d37 绑定 10 个直接输入；V3 原绑定继续逐字核 20 源/工具，整棵 4453 文件树由原实际 manifest 前后核对。
3. Root 发布源码并核回字节后，create-only 生成 RUNTIME_SELECTION.json；默认 extra_site_root=null，只查 sysconfig 两个标准 site。若 Root 已有一个已知候选 site，可在首次 probe 前明确填入；不得因失败自动换根或重跑。
4. 计算该小文件实际 SHA，填 DEPENDENCY_REQUEST.template.json 的唯一 __ACTUAL_RUNTIME_SELECTION_SHA256__。该请求 90 s / 512 MiB / CPU100，内门60 s，只标准库读 metadata/原字节，不 import Z3/HIA 或执行 linker。
5. 原 key 固定 ndu-hia-repaired-word-runtime-discovery-282018167c22-v1。采原 start/status/read/双 EOF，RESULT 必须 passed=true、H actual0/complete/durable/confirmed；任何缺项保存失败，不派发 workflow。
6. ADMISSION.template.json 已列原 materialization RESULT 和31资格 RESULT 的精确身份与 Root 报告的原 qualification H；Root 需与原完整终态核对，不从本文重新制造终态。
7. 只填 ADMISSION.template 的 dependencies={bytes,sha256} 与 dependency_control={job_id,request_digest,exit_code,output_complete,durable,terminal_confirmed,stdout_eof,stderr_eof} 为此次实际 probe；然后 create-only 写 ADMISSION.json。不允许 null 通过。
8. 填 WORKFLOW_REQUEST.template.json 唯一 __ACTUAL_ADMISSION_SHA256__；SOURCE_BINDINGS 的 actual SHA 已写入模板。原 key ndu-hia-repaired-word-isolated-282018167c22-v1，660 s / 1 GiB / CPU200，内部600 s，不换 key/版本/预算。
9. 发起前正常只读核 dependency_probe_v1 为本次实际目录，run_v1 尚不存在，原修复 tree/source 不变。入口自身 mkdir(create-only)；已存在即失败，绝不覆盖或自动恢复执行。
10. 成功要求原 H actual0、完整持久确认/双 EOF、RESULT passed、所有子进程实际0/ECHILD/group absent、完整输出与最终源/全树/runtime 不变同时成立；RESULT 的早期快照不是最终 H 成功替代。
11. 35 effect steps 中任何非预定错误即停止，原 running/unknown 请求保持；没有重试、adopt、lease、rollback、installed runtime 切换或旧 flow17+。
12. 完整 run_v1 包含当前 state、每条原 stdin/argv/stdout/stderr/owner receipt、正常 hia_read 原件、RESULT 和 OUTPUT_MANIFEST。公开投影前 Root 再按既有私有字段规则处理，不能以仅汇总替代失败原件。
