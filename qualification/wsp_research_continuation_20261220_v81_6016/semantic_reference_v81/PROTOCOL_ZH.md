# V81：语义 sidecar Python 参考实现与有限功能资格

本包冻结时只有源码和输入引用，尚未运行资格用例、真实父模型或完整 tap 表。唯一可执行请求限于 **32 项合成功能／源码身份资格**。它读取固定 R3 整模型压缩字节及三份原源码来核身份、编译原函数 AST，不解压模型、不构造 NumpyPolicy、不导入 NumPy、不做原 body 前向。完整 177-world／10,740-state worker 不在此次资格请求中执行。

## 实现与真实绑定

`exact_words.py` 用有界整数/Fraction 解码 F32/F64 words，并明确实现 binary64 RN-even；`semantic_taps.py` 实现 V78 同定义的五种 causal tap；`artifact_binding.py` 绑定整父工件、三份原源码及 sidecar；`semantic_policy.py` 在原 predict 返回后添加 WAIT/READ 残差；`full_tap_binder.py` 绑定完整保存输入并提供后续完整表 worker。资格源码在 `qualification_cases.py`，唯一入口在 `qualify_once.py`。

sidecar 是一个限定 safetensors-compatible 容器：8 B little-endian header 长度、至多 4096 B JSON header、恰好 40 B payload。唯一 tensor `semantic.q12` 为 F32、shape=[2,5]、data_offsets=[0,40]；行序 WAIT/Q1、READ/Q2，列序与 V78 五种 tap 一致。flat 7/8 必须是 +0 word，负零也拒绝。可编辑槽位为 0,1,2,3,4,5,6,9。

`Sidecar` 保存完整 immutable raw，构造时由 raw 重新核完整文件 pin、header、父/source/program metadata 和十个 words；words 为 init=False，不能独立传入任意 words 与另一文件 SHA。header metadata 同时绑定 parent 整工件、parent source bundle 和四份实际 reference 源集合。

`SemanticPolicy` 构造父模型之前核四个实际加载模块：有界 source 原字及聚合 SHA、原源码函数/方法 code object 与同字节新编译 code、导入对象身份、静态 literal 及 decimal grammar。生成的 dataclass 方法和标准库仍属于解释器范围，不能由四源自证。本实现不是恶意 Python 解释器下的安全证明，也不是 native owner 回执。

父 reference 装载器只取已绑定源码中的两个 public_features 函数和原 deploy 的完整 class/helper AST，不改写函数语句。静态 global 依赖要求完整相等：legacy 为 np/float/range，joint 为 np/legacy_public_features。原模型固定为 162023 B R3 research initializer，SHA `90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff`；它不是 E6、Pocket4 或新的几何中心。只有后继独立许可的模型实验可调用实际构造器。

## 数值与 producer 语义

公开 JSON 小数由整数 decimal→binary64 RN-even 解释；在线 float 按真实 word lift；整数必须可由 binary64 精确表示。五个 tap 保持 V78 的精确有理数定义，只读取公开时钟以及当前 history/pending/broken，不读取 future payload、teacher Q、raw_laws 或目标身份。

F32 系数精确 lift，八项乘积及通道残差精确求和，与原 q_r 的 binary64 精确值相加后作一次 RN-even。零残差直接保留原 q_r 字节，包括 signed zero；q0/q3/q4/q5 和全部其他 parent 字段保持原值。wrapper 对 producer 输入做有限 plain snapshot，只调用一次原 parent.predict，再作残差变换。

新增分支的量化/求和误差和八槽预算没有自动被旧 RN32 reserve 或原196-head半径覆盖。本包不分配 global 余量、不选择系数、不生成真实候选。所有结果保留 `native_owner_verified=false`、`original_global_budget_evaluated=false`、模型/NDU未资格。

## Full tap binder 源码范围

输入引用全部来自本地已恢复原件：preparation 7448981 B、world archive 5311128 B，另有原 retention/base contract/cases/compiler。未来运行逐件核完整373成员、335输入、13165 packed IDs、18251保存行元数据及全部组成员，不把数值 A/RHS 解码成浮点数。run_full_taps 自己先调用 bind，不接受 caller 手造 BoundInputs。

完整选择固定为177世界、10740状态；成员展开后19036 inherited+5086 root+294 box=24416比较。后继表需177次有界world解压/JSON解析、1239公开word lift、10740状态函数、53700 tap值、14930组内特征相等比较。精确算术源级上限130119，保护cap150000；history记录与schedule加法各≤64440。Fraction numerator/denominator各≤4096bit；单world解压≤1MiB，固定总量45033579B。所有数量是冻结工作范围，不是已执行结果。

后继输出177份逐world私有tap表和完整summary，不生成系数；正式科学入口、CPU/wall、输出上限将另行冻结。原世界及具体状态数据不进入公开Git。

## 32项纯功能资格

覆盖IEEE正常/次正规/负数word lift，normal/subnormal midpoint ties、最小normal边界、overflow，decimal公开值，完整sidecar身份/父绑定/构造约束，两个固定槽的非零与负零拒绝，NaN/Inf、shape和extent拒绝，五tap及READ结构零、观察时间，零残差逐字保持、head-major正负残差，snapshot，两状态合成world完整长度/比较身份，四源实际code closure，整父原字和AST globals，以及wrapper一次parent-call静态结构。

合成异常输入只是本地纯函数用例，不是remote/provider故障注入。合成sidecar只在内存中存在，不写为参数工件。资格不运行真实父构造器、完整binder/tap worker或模型。

唯一资格资源为单进程CPU soft4/hard5秒、AS256MiB、FSIZE2MiB、alarm8秒，外层timeout10秒+1秒kill grace，使用固定解释器 `-I -S -B`。输出目录必须不存在；INTENT、逐项CASES.jsonl、RESULT、TERMINAL均create-only并fsync。源及父原件前后重核；失败保留真实前缀与成本，不自动重试。

REQUEST_FROZEN 和 EXECUTION_REQUEST_FROZEN 是唯一待根节点审阅的资格执行身份。source preparation、有限组件资格、完整tap科学运行和实际模型质量评价分别记账，不互相替代。
