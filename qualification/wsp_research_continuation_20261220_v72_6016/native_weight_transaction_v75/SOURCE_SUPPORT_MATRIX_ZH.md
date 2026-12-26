# 原生权重工件事务：已核能力与缺口

## 结论及证据层次

当前可实施的是一次合法的 F32 单张量、1024 元素以内的不可变工件编辑，再对该确切工件调用原生逆操作。现有 API 不把一系列分片调用合并成原子 cohort，也不提供本任务完整 3072 元素更新的合法总量合同。新增的 rank4 safetensors 基线可以作为一个已经存在、布局固定的新隔离工件；这不等于现行生产加载器已经承认 rank4 扩维后的执行语义。

本报告区分三种来源。其一，当前会话暴露的工具名称和描述，仅证明调用入口存在。其二，hepta-runtime 固定 Git 版本 588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1 的源码，用于说明代码边界。其三，之前实际成功的 desktop 隔离 Runtime 及其协议、工具合同和执行回执，用于绑定本次拟复用的具体二进制。该二进制没有与上述 Git 版本建立构建证明，不把两者混为一份运行资格。

源码原件在 primary/，相应 Git 工具原响应在 retrieval/。原 desktop 配置、二进制及历史工具合同的此次只读结果在 discovery/。本报告本身没有启动任何模型工具或 native Runtime。

## 支持矩阵

| 能力 | 源码或实际接口的边界 | 本次使用 / 尚缺 |
|---|---|---|
| 模型布局与完整文件检查 | rea_inspect_model 提供 safetensors 张量目录、头部摘要、描述符观察身份，可选择完整 SHA-256 | 拟对新 rank4 基线执行 1 次；不加载或推理模型 |
| 固定字节替换 | weight_artifact_patch 接收一个张量的 1..1024 个不重复元素；核完整源摘要、原字节、有限值、边界与原布局 | 拟替换 model.scorer.1.A 的索引 0..1023，F32[4,768]；张量总尺寸大于 1024 不妨碍合法子集 |
| 不可变发布 | 原生 Rust publisher 保存完整模型与逆补丁 manifest，文件和目录同步后以禁止覆盖的目录 rename 发布；源文件不变 | 一个候选目录是该次事务的原子可见单位；不是运行模型当前指针 |
| 原生逆操作 | weight_artifact_restore 重新验证原工件和 manifest；仅对 patch 工件生成新 restore 工件，其全文件摘要必须等于原父工件 | 拟执行 1 次，恢复 16364 字节 rank4 基线；不删除或覆盖候选 |
| 文件 / 存储约束 | 单模型最多 2 GiB；现有 store 8 GiB、128 个目录及 manifest 512 KiB 上界；使用现有 store 锁 | 不清理旧工件或放宽额度；若被正常守卫拒绝，则保留失败 |
| 同 shape 编辑 | 单补丁保留文件大小、header、dtype、shape 与张量 extent | 本次 baseline 与完整 candidate 均已是 rank4，头部原字相同；没有执行 rank2→rank4 迁移 |
| 同一文件的 cohort | 固定源码 weight_artifact_cohort.rs：最多 32 个成员，**全 cohort 合计最多 1024 个元素**，禁止重复张量名，明确拒绝 tensor sharding | 3072 个 A 元素不能分成三个 member 或三个公开事务来声称同一次原子更新；当前会话工具目录未暴露 cohort 调用 |
| exact norm | weight_norm.rs 对不超过 1024 个有限 F32 差值做 576 位整数平方和，再与精确分解的 F64 半径平方比较 | 现有总数门也位于该核心中；不能只放开外层解析器。单 patch 接口本身没有请求级 NDU/global norm 合同 |
| F64 | 固定 Git 的 weight_tensor.rs 已支持单补丁 F64；当前会话与原 desktop 合同仍仅描述 F32/F16/BF16；cohort 数值转换仅覆盖这后三种 | 不推断当前二进制已支持 F64，也不把 F64 单补丁能力延伸成 F64 cohort norm 资格 |
| 单层数值前向 | 当前 weight_linear_forward 是有限规模的 Rust F32 顺序累加参考 | 本任务不调用；不能代表 Torch/ROCm、整个 HeptaTrader 或生产收益 |
| HIA 代码 adopt/rollback | 代码 slot 的 generation/epoch 与评估、依赖闭包、CAS、在途租约属于代码版本机制 | 不是 safetensors、优化器状态、Belief 状态或运行模型 owner 的同一事务；已有 412 个功能案例不重复执行 |
| F64-Q147 OwnerState/CommitPlan | 已保存 Python 核心验证完整 head、49 个 Belief 不变、固定方向与精确预算；真实 publication 需要外部已装 owner publisher | 旧有限资格未产生实际 owner 发布，不能拿 callback/mock 冒充生产参数事务 |
| AI Agent 自主策略 | Agent 可以依据既有目标、精确可行性界、原始残差提出修改，再调用合法工件接口 | 自动找到有收益的电路、全目标最优编辑、生产质量资格及实际交易收益仍须独立证据 |

## 本次具体原件映射

| 原件 | 完整摘要 / 布局 | 作用 |
|---|---|---|
| BASELINE_RANK4.safetensors | 16364 B；4b519b1bd8c4939810ddf75eab341f0b9c61fcd990d5723762143db22599b306 | 唯一事务父工件和逆操作目标 |
| 完整 CANDIDATE_RANK4.safetensors | 16364 B；d439ed975b4f114675cc7d206ea80abf697ec631e6f1550525008a8159a547d3 | 只提供拟替换词的原始字节；不是本次工件输出 |
| EXPECTED_SUBSET1024.safetensors | 16364 B；fb817d3cf2bcc1d52200d55a382cc99750078933dde6f676faaebd5cd02f321d | 预先按字节冻结的子集输出 |
| 选定存储区 | A 的 file offset 936，张量长度 12288 B；选定 [936,5032)，索引 0..1023 | 1024 个词全部不同，实际变化 4083 个字节；其余所有字节保持 baseline |

完整候选共有 3072 个不同 A 元素；子集只含其中一部分。子集没有接受科学前向、目标残差、NDU、有效层 norm 或生产兼容性评估。拒绝理由固定为 UNQUALIFIED_PARTIAL_EDIT / NO_SCIENTIFIC_EVALUATION / NO_NDU_OR_PRODUCTION_QUALIFICATION。完整候选的 2016 响应结果以及后来完整目标的可行性下界都是规划上下文，均不作为子集实测。

## 既有隔离 Runtime 的可核复用范围

现有 BASE 是 /tmp/wsp0b80-runtime-admission-20261221-v1，配置为其中 runtime-config.json。此次只读文件信息仍为 322 B / ecdcd136b0f37e1163053b467cac1ab67b46543f438dc9c0e7bfef5ed62147ac。现有 binary 位于 /home/qian-qi/hia-release-closure-2382-runtime-rebuilt-59ae/target/debug/hepta-runtime，63676760 B / de1c731ef7999c0ea2e253f6f15318557fe3228cf0c0f84fe33eaa0d89128c92。两者与原成功 roundtrip 的协议相同。

原工具合同文件此次从已知原路径只读取得，11615 B / 8f5c7e10c2baee0ad3d6caf4482a03daca3146e3a9445119f48788fe021358d7，与原协议绑定一致。本次仅选取 inspect、patch、restore 三个合同；启动时还必须再做完整 tools/list 逐对象相等检查，否则在参数调用前停止。

计划新增子目录 rank4_subset1024_wsp601614_v75。不得改原配置、workspace roots、权限策略、旧 release 或原任务账本。此前 Python 客户端的 active 文件 CAS 不在新方案中：新方案完全不建立 active 指针。这里所谓“恢复”始终指原生逆工件的全字节恢复；没有生产 owner 提交或生产回滚证明。

## 引用与可实施下一步

固定源码：

- [weight_artifact.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_artifact.rs)
- [weight_artifact_cohort.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_artifact_cohort.rs)
- [weight_tensor.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_tensor.rs)
- [weight_norm.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/src/mcp/weight_norm.rs)

本次可审源码、protocol、全部 1024 个具体 edits、原始字节 pin 和正常 operator 请求均在 subset_proposal/。审阅通过后最多 source-stage 一次和正常 roundtrip 一次，读取原控制器终态，保存完整原生请求、manifest、receipt 和全文件结果。3072 扩展另见 COHORT_3072_VERSIONED_DESIGN_ZH.md，不能从本次成功倒推该扩展已被实现。
