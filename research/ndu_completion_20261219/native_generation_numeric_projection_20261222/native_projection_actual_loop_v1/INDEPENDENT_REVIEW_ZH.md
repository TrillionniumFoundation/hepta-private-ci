# NumericProvider → 原 AppServer loop：限定源码复核

## 结论与范围

本次 302 行新增用例、模块附着及必要相邻接口中，未发现确定的新源码阻断。具体 NativeProjectionStepProviderV1<NumericCellPort> 直接交给原 run_generation_with_provider，没有用旧 TestProvider、人工 completion 或假 NDU receipt 代替。它补充的是此前分段覆盖缺少的同一循环源码对照；编译、实际执行与默认 CLI 部署仍未验证。没有修改任何候选。

仓库为 TrillionniumFoundation/hepta-private-ci，正常基线 7e2a6b898b55eaf77a1cf73427f97c5a07122700；必须叠加完整基础候选 db41dfbc5db3375c15d9802cc23b32b036724ff8。本次索引 100f07adaf7020333b79ed5e5adadbb1d2bead2d 为 3589 B，SHA256 6ba242fdc9d99b0c1b29c5ed59d7d3657ceb1a64cce0a5799f612c5753ea5694。

## 精确变更

新增 native_generation_projection_loop_tests.rs：blob d443df5e74b2367ba00c532b21f7b74feb3de432，17200 B，SHA256 0459fda21325f3205849def966b1cde9a4eb6bab60492ef566cb0d882ed26955。

附着父 native_generation_projection_tests.rs 是基础候选的 27af54c76c1f79cb5095ccc79b6a6adb7fdfe78b，并非裸正常基线已有文件；附着后是 559b22567b12a80d1774298feadbe89a14c178a2。独立对 ATTACH_LOOP.patch（dc5dbe0255ef474052581236e029521b18ea85bb）做零模糊正反重构：1 hunk、+3/−0，均与完整原字相同。新文件 302 行，总 +305/−0；没有生产、Cargo、BUILD 或原测试正文变更。

## 接口和生命周期核对

- 固定模型包含原 profile 全部五个 head，包括本轨迹未执行的 state1/emit。两步实际菜单是 abstain/refine0/refine1 与 abstain/state2/emit；测试核完整集合，不只核所选项。
- 原 Q24 encoder/reader、NumericCellPort、NativeCellHost 及 Cell 的独立 Unix FinalUse、commit、witnessed readback 均被实际调用。第二次 prepare 释放上一绑定后才写新 Cell；未复用陈旧共享借用。
- 同一次原 AppServer loop 接两个不同的本地 SSE JSON。只有真实执行返回成功、通过原 projection/validator，Refine(1) 才令 state0→state2，第二次 Emit 才返回 Completed。测试核实际 output、预算、动作、请求数和最终摘要。
- 第二次 query 核当前版本、state2、remaining1、第一次真实输出摘要、previous_candidate，并解析原 prompt 的 JSON envelope；没有用转义文本的模糊匹配替代完整输入绑定。
- FinalUse 无新增 encoder/reader。证据中的原 owner record 仍为 Dispatching、无 turn/output；真实完成后的 current record 为 Released 并带相同 observation。request 相同，revision 前后有序，保存的 owner digest 与原记录相符。
- 保存的是 evidence/record 的 owned clone；最后使用结束后 drop durable，再冷重开原 journal 精确核两条记录。冷读没有第三次派发。原日志持久失败不被改写成 effect 成功。
- 显式导入 pretty_assertions::assert_eq；附着后的私有模块可访问原 helper，返回值/借用签名及异步调用位置相接。

## 独立整数 oracle 与费用

oracle 从实际保存 query UTF-8 原字节开始，未再次调用生产 encoder。128 字节一行，活动行数 a=ceil(len/128)，本 fixture 限 1≤a≤32；每行前两字节乘 2^16 得 Q24 words，其余行、mask、坐标重建后比较完整 980 B HCSQ。报头 identity/expiry 使用保存证据；此字节对照没有被当成独立语义授权证明。

Q/K/V 为零，local 为 ±Q 或零，故每活动行 mixed 为 ±first_byte·2^15；ties-even 均值得 score，再乘 256 得精确 Q32 utility。原 contribution/evaluator 的全部本步候选、资源和拒绝集合均被检查。行优先权重、Q24 缩放、负号对称与 causal pairs 的收费相接。

| 新数值工作 | 两步实际公式 | 上界 |
|---|---|---:|
| encoder MAC | 256(a1+a2) | 16384 |
| reader dot MAC | 8(3a1+2a2) | 1280 |
| attention products | 3a1(a1+1)+2a2(a2+1) | 5280 |
| query conversion bytes | 两个完整 query 长度和 | 8192 |

完整 work 结构按两个实际 query 推导后比较，恰 2 Encoder、2 Reader、2 Cell commit、2 Native send。原 Cell 推理、镜像 hash、Unix authority、CLI/AppServer 子进程、本地 SSE、序列化及磁盘不在上述算术上界内；physical_generation_cost 保留 null，不能补零。

## 必须保留的边界

原 DP 仍选 Refine(1)，而该 fixture 中其数值 utility 为负、Refine(0) 为正。现有 NDU 接点只核所选动作属于当次可行集合，不要求 advisory 或全局最优。本用例保持这一语义，不能据此声称 NDU 已重解 DP 或实现 continuation 最大化。

本地 SSE 是确定测试输出；Q24 参数是执行真实函数的定值测试权重。即使未来通过，也不证明预训练模型、任意权重、语义 encoder、全模态生成、默认 CLI 部署或物理总成本。原 worker 40 项及过去结果不能替代这条新例。

实际执行须以完整基础候选加本 overlay 编译真实 worker-host --lib artifact，先 --list 中下列全名恰一次，再 --exact：
sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding::projection_cases::native_loop::native_projection_real_app_server_loop_persists_numerics_and_completes

HEPTA_COGNITIVE_TEST_CODEX_EXE/runfiles/cargo_bin 的实际 executable 与来源仍待 Root 核实；本包只是目标参数，没有新 Owner/H 请求，也不能由旧 integration artifact 代替。actual_build、actual_test 均为 null。

## 读取记录

23 个不同 Git 对象、246452 B 首末全文与 SHA256 相同，详见 READ_IDENTITIES.json。新包正文全读；必要模型/query/provider/原 loop/持久化路径已核。相邻大测试文件仅核所用 helper、导入和模块链，没有冒称重审其全部无关测试。未进行 AST/import、Cargo、测试、模型、H、host 写入或 ref 更新。
