# 当前 HIA 工具合同对多模态 NDU 的实际作用

本件记录2026-12-18 UTC的只读合同审计；没有重新编译、执行、性能测试或生产采用。范围是当前工具保留的manifest、完整backend及完整Core规范，不外推所有HIA仓库和新分支。

## 1. 原件与覆盖

catalog SHA256：61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。

| 原件 | 完整bytes | 独立复核SHA256 |
|---|---:|---|
| DIRECT_BACKEND_PROFILE.json | 1843 | 8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee |
| CORE_PROFILES.md | 56879 | 3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65 |
| MANIFEST_WORKER_ORIGINAL.json | 8443 | e56e72732c3d4440baae0becd89be461ea81c7ed1febaf24ea47753f2b06ba2f |

Core两页直接拼接，不插分隔符；完整原字节与manifest目标SHA吻合。manifest首次读取publication_changed后，仅观察原x230 job 1a1bc68b35c-138b0-249并取回其原status和完整stdout；原时间属于保留的历史worker执行，不改写为本次编译时间。

独立opcode catalog读取仍不完整：原job 1a283d9c503-774e-1d3b为operation unknown，后续原目录不存在。没有新建替代执行。下面的50项操作结论来自已完整取得的backend profile清单，不冒称已读完该独立catalog。

## 2. 当前合同能支持什么

| 层 | 实际保留合同 | 对本研究的意义 |
|---|---|---|
| 独立Core | v1–v8类型化整数/布尔、owner/loan、byte buffer、chain、call | 可实现有界整数控制和状态所有权；版本/consumer/资源域分别验收 |
| 当前直出profile | hepta.hia.program.direct-linux-x86_64.v1；target=x86_64-unknown-linux-gnu | 合同声明object emission无外部发射工具，shared linker=GNU ld；不是本次新机器码运行证据 |
| 外部ABI | integer/bool scalar输入，至多一个scalar/unit结果 | 不等于任意tensor或encoder/decoder ABI |
| 50项操作 | 整数、布尔、选择、owner/loan/buffer/chain及内部call | 清单没有F32/F64、tensor、GPU/NPU操作；不能据此宣布全模态训练核运行在HIA GPU上 |
| 资源 | native child wall/CPU/address-space限制；exports≤128、stack frame≤65536 | 有明确限额，profile明确无VM tick→native时间保证 |
| 自举/全域refinement | self_hosted=false；universal_backend_refinement_proved=false | 只记录此profile状态，不外推其他仓库/分支全部进度 |
| agent消费 | 冻结workload/objective/cost/context，经真实评估与权限采用 | 源码摘要不是执行/部署权限；unknown外部cost保持null |

Core正文明确standalone排除foreign calls、async tasks、atomics/MMIO、floats和32-bit word model。RISC-V LP64D是ABI名称，不自动引入HIA浮点类型。规范中的历史LLVM路线与当前direct-machine profile须分别阅读。

## 3. HIA的具体接入位置

当前最直接的价值是预算状态机、整数count、有限动作选择、来源/代际核对、停止和拒绝规则、owner生命周期。这些步骤能使用已声明的整数/字节所有权能力。既有有限选择器的native/VM原件仍按原范围保留，本轮没有重跑，也不把该结果提升为整模型收益。

新严格经验CE参考使用192-bit网格和受限大整数/Fraction。Core的8/16/32/64-bit整数不自动等价于该实现。迁移必须实现并验证多字整数、向外取整和显式余项，再与完全相同的输入位字比较；截成64-bit后不能沿用原误差界。

encoder/generator/decoder与训练反传的tensor核另需明确数值和设备合同。接现有张量运行时是可研究的工程路径，但须记录真实设备、精度、布局、内存、同步与费用；外围控制写成HIA不会自动把张量核变成HIA原生。HIA可先承载控制层，同时保持NDU数学定义与真实生成过程的边界。

## 4. 与真实owner、总体误差的衔接

owner adapter应从LedgerWriter的真实Decision/Outcome导出count、原Q32观测值和明确终态边界，并冻结eta/unit/objective/dataset/target/model身份。HIA消费时仍须保留owner重新验证和真实权限，不能把caller map当成已授权critic。

严格数值包络只处理声明输入的经验CE，不能替代总体采样、真实joint law或数据权限。若HIA返回定点近似，其误差需按同一观测单位进入动态递推。native/VM相等、源摘要相等与实际actor改善全局NDU分别需要证据。

跨语言入口应冻结维度、位字/端序、count上限、真实成本、取消、来源失效拒绝和回滚代际。未来tensor实现还需固定数值模式和设备实现，不能只绑定模型名称。

## 5. 规范中实际发现的跨目标矛盾

CORE_PROFILES.md native targets段先写primitive v1–v8覆盖x86-64/AArch64/RV64，并指向v8 returned-loan QEMU qualifier；紧接着又写v8 AArch64/RV64 emission明确拒绝。这两段的版本/目标表述冲突。

本轮没有擅改另一仓库的规范，也不挑选其中一段宣称跨目标完成。当前tool profile明确限制Linux x86-64，按该profile使用。规范与对应实现/原件须另行对齐；QEMU object执行也不证明物理GPU/NPU或真实设备时序。

## 6. 本轮关闭与保留

已完成：当前完整backend/Core身份化读取、完整原字节独立hash复核、NDU具体接入边界与规范矛盾定位。

仍待真实验收：新owner接口编译/集成、HIA数值实现与严格参考同输入比较、跨模态encoder/decoder合同、tensor设备backend、端到端资源及质量收益。B5保持分项状态；存在直接机器码profile并不等于全模态大模型已原生训练和推理。
