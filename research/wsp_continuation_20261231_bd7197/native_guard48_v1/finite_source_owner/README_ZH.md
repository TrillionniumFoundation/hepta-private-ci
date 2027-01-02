# Guard48 固定边界原生资格源包

状态：源码与手写病例准备；没有运行作者、构造二进制病例、调用参考、官方 Core verifier/compiler、SDK、VM 或 native。

本包接已有 Guard48 作者/ABI/证明（CI tree 50a2ac7a954eda99fcee22bb63456cac348ccea8，freeze d1f912ca67cb09354dae31878c48964d0859ae0339075a3f1bf96a4196bfd83b），以及作者独审 b0462430a0d406d3f7878aaf80b98b7892472e29。只继承已原字复制的作者、旧 Core helpers、packet transport、证明和来源；未改旧 tree/ref。

48 手写目标病例分为 28 行保护、20 原父 RMS 预算；8 个额外 host transport 类型/长度拒绝。26 例完整算术 oracle，6 例格式拒绝全哨兵 oracle，16 例输出丢弃；N=0/N=1、grid432/433、F32/F64 次正规、±0、原父预算等号/相邻字和最后一列均覆盖。

先阅读 PROTOCOL_ZH.md、FINITE_ORACLE_PROOF_ZH.md、PLAN.json，再审 source/ 与 CONFIG_TEMPLATES.json。生成、派生 Core 审查、fresh metadata、资格四个门独立。REQUEST_TEMPLATES.json 中 null/占位符和 false 明确阻止未绑定执行；Root 唯一创建正式 admission/请求并派发。

标准 Session.evaluate(built,built) 计划 96 VM + 96 native、2 次 target compile。输入仅手写位模式，没有真实 708 行、checkpoint、模型、标签、RNG、训练、score、参数 owner、adopt 或 lease。原普通 329f SDK 的源码/环境列表在 fresh metadata 中重新验证，不代表 installed service/selfhost 授权改变。

所有失败前缀和实际外部终态均需保存。原始 SDK capability URI、日志与 store 只进私有保全；公开文件须显式投影。实际 raw native buffer 没有由标准接口保存，独立 expected bytes 与实际 SHA 不能混称同一种证据。
