# Variable24 V2R1：仅模块名修复后的新有限资格

状态：SOURCE_ONLY，未注册新artifact、未创建新context、未编译/执行VM/native。新namespace为pft971240-q16-variable24-v2r1；Root最终核对后另行准入。不得复用已拒绝的v2 context、清空原state或将旧负结果覆写。

## 原问题与最小修正

本次已实际对账的原v2注册成功，workload注册成功，但唯一context明确拒绝E_HIA_NAME，module=pft971240.q16.variable_cell_index.v2。worker正常exit0只表示拒绝报告已完整交付；0candidate/0build/0VM/0native。

固定verifier源码的_IDENT规则为[A-Za-z_][A-Za-z_0-9]{0,127}，且拒绝__hia_前缀。新module=pft971240_q16_variable_cell_index_v2满足该词法规则。原33359B Core仅替换这一处同长字面，所有4函数、27块、195操作、参数、常数、控制流、exports和ABI均原字节。新raw SHAb992e2dedbe0ecb26f0d8a8360da6a01fb8377d358bb2e494610702a3184524e，去最终LF canonical SHAbcdcca85c3d02a05d55119cbd368f8fa64299eaeda3cf46ef90e2339e2279d39。不能把词法检查或此补丁称为整体verifier已通过。

## 新身份与不变合同

完整24例workload保持55423B/SHA003585eee1ea904518e0f55e9e598981b0383675793cdf012a41255dd52d4bfd。LITERAL_ORACLE仅更新source_core_sha256元数据，全部24输出、readbuf SHA、allocation/loan和generation两u32预言不变。目标/费用原字节及原issuedrefs复用。8mutation原顺序不变；各request key只换为v2r1，全部context引用必须来自本次新成功结果。

完整原算法/24表/范围/资源/保全合同见basis/ORIGINAL_EXECUTION_PROTOCOL_V2_ZH.md；该文件是保留历史，不以其中旧namespace/rawSHA或source-only旧状态覆盖本R1身份。当前安装/6profiles与新只读manifest已逐项相同，且后续context/proof/build仍逐次门控，不因先前healthy放宽。

API为runQ16Variable24V2R1({tools,load,store,files,notify})。state key=q16_variable24_v2r1_actual_state，已有state拒绝重进。files提供6个PINS原始UTF8，REQUEST_SEQUENCE_VARIABLE24_V2R1.json须完整原件。checker为checkQ16Variable24V2R1Retained(state,plan,workload,data)，只在8阶段成功且全部retained原件收齐后调用一次，不运行Core或模型。

原error parser另作精确安全修补：structuredContent若为本合同typed rejected，则按ServiceRejected停；isError且无合法typed rejected时保留raw、禁止JSON.parse与后续操作。非错误单文本也先验JSON对象开头，解析失败明确停止。它不改变服务拒绝类别/claims，也不创建fallback或自动重启。

## 有界一次执行

context300000ms/native10000ms/AS268435456B、candidate1/modeltokens0；warmup0/repetition1。正常成功只运行48VM+48native，两build（emit与encoding重导出/重链接）分别留存计费。无adopt、模型、实际hidden、N64、allocation-failure注入或全输入机器证明。原16MiB/512页/64artifact收取门，80工具call及每operation至多原4RPC合同保持。新副作用未知即停止新的科学操作，只以原key/host/job身份对账，不换key、延预算或重跑。

成功仍只表示24固定功能/内存观测，same-implementation encoding一致不是独立ISA证明；globalledger私有，public仅本context投影；CPU/RSS不可得为null。完整负结果、所有工具错误、日志、两build/object/ELF若实际产生均保存。

## 准备核对

仅执行source/JSON/UTF8/SHA、精确字面差分与JS语法编译，未调用协调器/fixture builder/checker/服务verifier/VM/native。STATIC_PREPARATION_V2R1.json记录可反查检查；SOURCE_FREEZE_V2R1.json封全部文件。Root是唯一准入/ref写者。
