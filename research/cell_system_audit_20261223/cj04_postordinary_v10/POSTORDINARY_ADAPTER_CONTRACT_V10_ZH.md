# V10 后置适配合同：独立于 V9 ordinary 执行授权

本版本仅接续 V9 新目录；旧 V8 四辅助源、request、两次静态审阅和全部原件不改。当前没有 V9 full 的成功结果，也没有 native/finalize/collect 的 GO。V10 不能凭提案、只读诊断或缓存宣称 full 已通过。

## 绑定

confirmed_continued_ordinary_v10.py 由 V8 原检查器作窄改：
1. 读取固定 EXECUTION_REQUEST_FULL_V9.json，并调用 full_continuation_origin_v9 的纯原件校验。V9 源/原命令/16旧helper/253旧输入、第三次取消完整原件均须一致。
2. ordinary-v9-full/RESULT.json 必须实际PASS，并同时保留原V7 SESSION身份、旧12项target链、第三次取消记录、原累计预算以及真实full结果与native ignored SKIP。V5/V6成本按原checker核；V7 full取消占用已经处于原连续SESSION，不重复加，也不删掉。
3. 当前阶段 ROOT GO 必须直接钉住成功V9 full的原runtime request/started/exit/witness。nonce、invocation、argv、request digest均匹配；exit0、非cancel、非timeout、完整持久输出缺一不可。
4. 不在 native/finalize 时重新开启 ordinary 的历史预算；只核当时实际完成样本小于原截止，保留各后置阶段原独立限额。

## 执行范围

run_native_after_continued_v10.py 与 V8 原版唯一差异是导入新检查器。原ignored单例、预注册16 f0/4 Reader/0 VM/0训练、原MEM库/bridge、600s/4GiB/CPU100、未知结果不重派、partial census、前后sourceguard均保持。没有新案例或重复旧数值资格。

run_finalize_after_continued_v10.py 也只换导入。原23路径scope、scoped fix/fmt、范围外完整留痕和精确恢复、最终源清单、0格式后测试保持。执行仍需root在原native实际完成后独立GO。

## 收集

collect_evidence_after_continued_v10.py 从原V8 collector窄改：
- ordinary权威结果改为V9 full，完整模式仍要求五个真实成功终态：V7 Worker、V7 Agentd、V9 full、native、finalize。前两者核V7请求身份，full核V9身份；不得把三个阶段伪装同一执行版本。
- 加入第三次取消诊断树、V8/V10静态目录、V9提案小文本；原V7 full失败目录已在evidence全树中保留。ROOT_REQUEST_DIFF_STDOUT_V8.raw及其原runtime元数据归档，标为只读静态比较而非科学资格。
- 原V5/V6已发布包和V7取消/V9提案包各固定完整hash、原地保留，不把整包递归再包；各原失败/成功命令日志、状态和source快照均按原件纳入。
- 新delivery-v10和ORIGINAL_EVIDENCE_V10命名避免覆盖V8；原512KiB连续字节分片、完整tar回读校验、完整失败来源与metadata区分仍保留。

V10只新增四个后置helper，另钉住V9两个已冻结helper；原20个V8 runner和254项static前缀保留。产品36源和95guards、库、环境、目录权限、默认安装与工具投影均未改。actual scientific/native/test imports为0；冻结器只做ast.parse、字节/hash、协议字段对照和归档。root负责逐阶段真实GO和最终发布。
