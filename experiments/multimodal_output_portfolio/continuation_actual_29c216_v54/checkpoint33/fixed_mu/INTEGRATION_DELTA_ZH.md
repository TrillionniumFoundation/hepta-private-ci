# f4cb89 → fixed-task μ 的最小接线差分

父源码 MF 为 `f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca`，85,915 B。精确读到的原字保存在 `provenance/f4cb/`。`INITIAL_LAYER_EXACT.patch` 是六个既有模块的全文差分；两个新模块单独保存。本文件区分已写成的初始层源码和完整安装前尚需明确的外层元数据。

## 已写成：生产和保存检查成对改变

| 父模块 / 后继 review 文件 | 变化 | 原样保留的实质范围 |
|---|---|---|
| `jw_value.py` | `endpoint_value` 用固定 task law 算 Uμ；旧 `initial_law(e)` 仅存诊断；`compare` 用同目标区间和旧 ν 分解 | `row_value` 全函数原字；每个 node 的值、费用、实际 hard ACK 与自身可行策略 |
| `jw_adjoint.py` | 顶层使用新的 qμ；两个 task-law 直接种子精确 +0；删除 embedding 上的零加法；新 objective/schema/column | `_physics`、flow/reset/Stop 递归主体、16 tick 顺序、两 kernel VJP、所有实际 origin/tape、一次 origin+input 的次序及关闭分支 |
| `jw_projection_bridge.py` | 严格接新 column/schema/objective，混合记录明确 fixed μ | 原 J 五列全部保留；按坐标 F64 加法→一次 RN32；一次八输出共享 W VJP，参数原字不变检查 |
| `jwr_value.py` | 对应新 law/endpoint/诊断字段和完整初始包络；完整当前/候选 ACK | 全行 node/fee/child/策略校验，原完整来源 |
| `jwr_adjoint.py` | 从新固定 law 独立核 q；直接项 exact/RNE/+0；embedding 与 through-origin 全词相同 | 原物理/kernel/状态 VJP 返回身份、reset 回源、一次 tape、F64 累加等所有保存关系 |
| `jwr_mixed.py` | 新 seed schema/objective；拒绝旧 ν column | 原五列与八实际混合种子、393216 返回词及精确提升关系 |
| 新 `fm_initial.py` | 固定 law、value、risk seeds、同目标 compare/旧 ν 诊断 | 复用原 72 位风险核；不改变原 kernel / codec / 目标 |
| 新 `fmr_initial.py` | 以已有 inert reader 数值关系独立验证上述初始层 | 不导入任何 producer、模型、native、codec 或 autograd |

`conditional_J_plus_U` 这个外层列名保留；它始终有新的 mixed seed schema 和明确固定目标字段，不冒充旧 `column=J`。内部 U column 另命名 `conditional_U_fixed_tasks`，使旧 ν reverse 不会被直接接入。所有 label 仍处于原 `jw_` phase 分区；新 initial-law 和 no-direct 标签在生产/reader 同步修改，不以“返回值相同”替代 ACK 身份。

## 全 profile 组装前的必需元数据

1. 在新的完整 source tree 中设置 `jw_contract.PROFILE` 和 `SEED_SCHEMA` 为 `ASSEMBLY_CONTRACT.json` 的值。原 f4cb 树不编辑。
2. 同步 `jwr_contract.PROFILE`、新 producer/reader key/root/output，以及独立 `jwr_current.PROFILE` 字面量。后者用于 node identity；漏改会造成真实身份 ABI 失败。
3. `jw_admission.model_contract()` 与 `templates/BINDING.template.json` 的整个 model_contract 必须等于 `MODEL_CONTRACT_TARGET.json`。新 fixed μ 目标不可藏在旧 `initial_reference` 文本下面。
4. 完整绑定 parent f4cb/CP31/本初始层来源，同时保留原 W/binding/F/replay/native/target来源。新 own MF 不得伪装成 f4cb、W 或任一原依赖身份。所有新增 Python 纳入新 whole-source manifest，saved tree的固定 source/view 映射随之更新。
5. Producer/saved 的 root-review、normal、input、receipt schema 全部使用新 profile/namespace；父源码、老普通 B/W 实际只作为逐项来源，不带入新的 actual=true。新的 producer source hash 在完整冻结前保持 null。
6. 明确审阅原有限资源边界仍足够。草案不增加实际图、native、target release 或 VJP 次数，不能由此推断新任务必在原 wall/内存内完成。不得把已完成旧运行的预算或 runtime 身份转移给新任务。
7. 新入口不应暴露任意 μ 参数：两任务与两个 1/2 是源合同。未来更改外部分布要新版本；不能在实际门后选择更有利权重。

本包只提供这份有明确缺口的 patch kit，没有新 normal 或可以绕过上述门的短入口。`fm_initial.fixed_law` 的 profile/schema 检查会拒绝原 f4cb 常量。完整外层组装之后还需全源和真实 current 准入，不能因本文或 AST PASS 直接执行。

## 对原 ordinary 路径和实际来源的影响

`jw_proposal.prepare/propose/select`、`jwr_proposal` 的精确两步长、word slope、F32 landing 与最终 finite-set 决策保持原算法；新梯度数值会改变候选 W，这正是实验自变量。Original J 的函数、状态依赖冻结偏好、全部五值、四 H 诊断、fees/head 不改。

父起点仍是 f4cb 绑定的原 W `3b564…`。从后来真实选中 `65d06f…` 开始是不同的初始化问题，必须显式另版绑定并重新准入；不得在本 μ 最小修订中同时更换它。

新名义 μ 不接收目标文本、hard score 或任何 trial 结果。旧 ν 诊断读取真实 text unit 词，发生在已生成/已评分的 endpoint 汇总中；其输出不反向影响生成、候选或选择。两个请求不会因此被并成同一个条件分布的 latent 场景。

## 同预算归因安排

父每个 endpoint 一次 n=2 enclosure，现在同次数改算官方 μ。父每个 actual comparison 的三次 n=2 enclosure保留计算旧 ν 归因，official μ 的 total/downstream 差直接复用 endpoint 区间。未执行的 trial 不生成虚构分解。

最多三 endpoint、两 comparison：九 enclosure（每个两个 point）和一次 current n=2 adjoint point；两 exact-zero RNE 取代原两个 dν RNE，不新增第二次反向。新 endpoint嵌入诊断 law 和新 seed合同会增加少量记录字节，必须由完整 metadata cap 与最终实际大小验证，不能把“调用数不变”说成“存储字节完全不变”。
