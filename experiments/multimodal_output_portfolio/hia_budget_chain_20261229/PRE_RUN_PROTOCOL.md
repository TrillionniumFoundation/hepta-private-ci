# HIA 实际返回余额串接：预声明协议 v1

状态：源码冻结待审，没有新增 native 执行。此阶段只验证整数预算返回值的 host 接线，不训练、不重新求解连续策略，也不把 HIA 预算守卫说成自然输出的最优策略。

## 固定输入与真实接口依据

原100例 HIA_WORKLOAD.json 为23634B，SHA cb65e264efd4717793acb4ffb0cdc3cc0f7f55d7e7ab10280e0fd951d27938b3；HIA_CASE_MAP.json 为3946B，SHA e53f6e40909f68326c1d9c6926ec0391fa09564c5881ab75030ff3bb6ae754d3。它们来自 execution/ndu_budget_rounding_actual_rog_v1/results，原文件不修改。20个计划固定为策略索引0/4/32/55/59 × 整数预算1/12/24/u32::MAX，各含early和4个条件late。

使用已经限定验证的 remaining 原生ELF，SHA e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d。正式measurement的schema来自旧artifact a-56386c6de7a749d09cef2ef57c3c4fbf，SHA3731619a019564d125c33776526536c4ff5d6407fca5ea6567292467dd73b622。其51正常返回只是接口依据，不计入本阶段20/80结果。小样normal_text.json的SHA28e6f923338eaecbf0bb37800388fdda1190418f95fd0068217aeb30042bb74b，raw_prefix.txt明确只是前缀。

原workload设warmup_iterations=1/repetitions=1；本阶段两个派生workload显式设warmup_iterations=0/repetitions=1。正式schema artifact SHA53b877e2c946727c3a95baccdf74eda8bcc32674626fb85fc2113cfbd665a48f已声明warmup最小0，故不靠忽略warmup来报调用数。正常完成时100逻辑case、baseline/candidate两lane合计200 native调用。固定baseline lane作为carry来源，candidate作为同步核对，不能事后选择较有利lane。

## 顺序与唯一数据来源

1. chain.py prepare对两个原件逐字SHA、100case的五参数u32算术及20项map全核，再输出20case EARLY_WORKLOAD.json和EARLY_PLAN.json。只改执行次数元数据，不改调用参数。
2. runtime用正式HIA provider创建early context、保留请求/响应和上传workload身份，完成core_admission、behavior_equivalence、encoding_check、lowering_refinement四项原有门，再正式evaluate。没有helper直接调用ELF或绕过provider路径。
3. hia_read逐页拼回完整early measurement原字节，核官方artifact SHA；保存三字段artifact reference和正式context response。摘录、重新缩进的JSON、原prefix不得冒充原artifact。
4. chain.py derive验证context关联、两lane真实ELF、complete/returned/termination、各20个returned u32、mismatch=false、无warmup且仅一次。实际值唯一取自 native_runs.baseline.normal.report.observations[i].values[0]。每个carry直接成为该计划四个late案例的第一个参数；map的expected只能检查，不能生成carry。其余四项支出沿用固定原件；新的expected由actual carry减精确支出独立计算。
5. 只有derive成功后，runtime才能用新LATE_WORKLOAD.json创建late正式context并再次保留四项门/evaluate的原回执。完整80case measurement同样按官方SHA取回。
6. chain.py verify重新读原件和early观测、重建整个late workload与DERIVATION，要求与已封存文件相同，核80个late实际返回以及两lane所有来源身份，生成CHAIN_RESULT.json。任一步失败保留原件、失败类型/traceback，不覆写输出，不跳过case。

四个late是对未来target四种互斥情形的逐分支验证；每个都从同一已观测carry开始，并非在一条实际轨迹上把四份支出连续累加。20+80是资格案例数，不声称已运行自然多模态生成。

## 入口、预算与发布

prepare命令：python chain.py prepare --workload ORIGINAL_WORKLOAD --case-map ORIGINAL_MAP --output NEW_DIRECTORY。
derive追加 --early-measurement RAW_BYTES --early-reference ARTIFACT_JSON --early-context FORMAL_CONTEXT_RESPONSE；phase改derive，output仍是同一目录。
verify保留上述early参数，再追加 --late-measurement RAW_BYTES --late-reference ARTIFACT_JSON --late-context FORMAL_CONTEXT_RESPONSE；phase改verify。所有artifact reference包含正式id/sha256/uri。原正式context请求须绑定对应上传workload artifact，响应context与measurement相等；runtime同时保留该上传/请求/响应链，发布前独立审查。helper不代替四项provider检查。

helper仅stdlib、不启动进程/训练，单次1CPU/128MiB/10s。正式native评估各阶段最多1候选、256MiB、native wall上限120s、total wall上限180s，失败不自动追加预算或重跑；实际provider预算约束及所有耗时须另存。完成计划的总native wall上限240s，不占用GPU。科学执行仍须root审完冻结批准。

发布小包保留helper/protocol/freeze、派生workload、20到80的DERIVATION、官方context/proof/build/evaluate/artifact身份及完整measurement/CHAIN_RESULT或可核的保留位置。所有源/输入/输出以精确SHA列出。只可宣称观察到的actual-return→host-u32→actual-input接线；完整机器语义、任意HIA程序安全及自然模型性能均不由此成立。
