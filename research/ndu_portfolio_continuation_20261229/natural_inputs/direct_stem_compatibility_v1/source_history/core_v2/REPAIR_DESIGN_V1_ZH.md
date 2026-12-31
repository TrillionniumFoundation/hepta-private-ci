# Direct-stem 源版本兼容修复候选 V1

## 当前结论

这是固定提交 82655405824dbd8bd56d55fd86ae0d11ae35d849 上的 SOURCE_ONLY 修订候选。原仓、旧归档、旧资格和旧回执均不改。本阶段只保存源码、精确 patch、AST 与源身份；没有导入新模块、创建权重、读取 checkpoint payload、运行 Torch／HIA／模型或资格。B01 的源码组合问题已有可审补丁，运行闭合仍待独立资格。

原 program.py / consumer.py 的入口要求上游 model.py 的 SHA256 为 ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26；当前同提交实际为 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3。两条入口先做严格 source guard，因此默认源组合静态可演绎为被拒绝。本候选不把这句话写成一次已发生的执行失败。

两份 model.py 的身份并不相同。当前模型的负 gap affine integral 使用较慢 decay 避免中间正指数溢出；同一数学理想式不保证 F32/F64 位级输出相同。形状相同也不表示旧模型 generation 或缓存可以改标签后继续。

## 明确的兼容矩阵

| 记录或执行 | V1 历史 profile | V2 当前 profile |
| --- | --- | --- |
| 工件 metadata schema | direct-orthonormal-programmed-stem.v1 | direct-orthonormal-programmed-stem.v2 |
| 上游 model SHA | ae37b71c… | 3e9df1af… |
| 编译器身份 | 本审计原 program.py 3561face… | 新 program.py 的实际 SHA |
| profile 定义 | 原 UPSTREAM 字典逐字语义保留 | source_profiles.py 的完整 SHA 另入 metadata |
| 清单检查 | 支持本审计已固定的历史编译器版本 | 支持当前候选的精确编译器与 profile |
| 归档全字节检查 | 支持；不导入 Torch、不准入执行 | 支持；不导入 Torch、不准入执行 |
| 新 load_direct_stem 执行 | 显式拒绝 | 当前源码完全匹配后才允许尝试加载 |
| 用原 V1 bundle 执行 V1 | 仅由原冻结代码与实际 ae37 源组合决定 | 不适用 |
| 自动转换／修改旧 metadata | 没有 | 没有 |

这里只识别已固定的 V1 compiler 3561face…，不声称兼容任意历史程序版本。ae37 上游完整字节没有在本次审计中恢复，本候选不会用推测内容重建它；旧 manifest 的元数据核验不要求运行旧模型，实际 V1 模型执行仍须提供其原完整 bundle。

## 四处源码改动

### 1. 新 source_profiles.py

该模块只依赖标准库，定义两个固定 profile、两个工件 schema、旧 compiler 的精确 SHA，以及新 source directory/commit/Git blob/SHA。调用者不能传入“任意可接受 SHA”。

check_upstream_files 严格核 config.py 和 model.py 的整文件字节。checkpoint_profile 逐字比较 source 声明；V1 只认固定旧 compiler；V2 同时核新 compiler、profile id、profile 定义文件 SHA。未知 schema/profile/组合直接拒绝。

### 2. program.py 的新建工件使用 V2

UPSTREAM 改为显式当前 profile；新增 metadata 的 source_profile_id 与 source_profile_sha256。旧参数赋值算法、DCT、head probe、config、tensor specs、边界和 construction 声明保留。参数 assignment 标签 analytic_dct_renewal_stem_v1 仍表示同一赋值公式版本，不表示当前数值 runtime 是旧版。

DirectProgram 仍先严格核上游，再产生参数。没有 hash allowlist 弱化，没有把旧 metadata.source 换成新字典的迁移入口。重新 build 是新的构造与工件，其实际输入、输出与成本须另留证。

### 3. consumer.py 拆分三种不同事实

inspect_direct_stem_manifest 只检查真实 manifest 的结构、身份、config、布局与计数，报告 artifact_all_bytes_verified=false，不读取 Tensor payload。

verify_direct_stem_archive 使用原 CheckpointReader 流式验证每一 chunk、payload hash、非有限值、数量和布局，报告完整归档核验，但 execution_admitted=false。它可以验证已知 V1 归档，不要求把 ae37 当作 3e9 来执行。

load_direct_stem 只准入当前 V2 profile；source/config/compiler/profile/layout 全部核完后才导入 Torch 和构建 meta module。原参数 CPU 赋值、shape/name/owner/dtype 检查、无 buffer、RNG 不变、无未赋值参数和 forward_checked 的显式 state 检查保留。V1 不能因为数值数组相同就穿过 V2 执行门。

这三类报告仍不认证过去的 CPU 执行历史。来源证据、构造 receipt、文件保持不可变和正常的外部 owner 准入仍是独立要求。

### 4. HIA optional upstream comparison 显式版本化

native_renewal.py 新增固定的 --source-profile 选项，当前默认 3e9 profile；旧 ae37 profile 仍可明确选择，并必须实际存在匹配 config/model 字节。若请求了 upstream comparison，source 检查移到任何 native work 前；compare_upstream 在 Torch 导入前再次核验。

旧 MODEL_SHA 常量仍作为历史值保留。NATIVE_SHA、PROFILE_SHA、Q24 算术、quantize、NativeRenewal、独立 affine/RK4 数学与数值阈值均未改。正常／失败 qualification 报告 schema 改 V3，比较报告明确 selected profile 和两文件 SHA。没有 --source-root 的 standalone native 算子不要求存在模型源码，也不因此获得 dense-network/native 等价声明。

## 原源与旧入口保护

source_history 保存固定 HEAD 的 program、consumer、native comparison、upstream config/model 与本次依赖；ORIGINAL_SOURCE_PINS_V1 同时列 GitOID 和 SHA256。source_repo 是独立候选，不覆盖 publication checkout。

旧 session_replay_v1/v1_1/v1_2 的 protocol、NUMERIC_SOURCE_PINS、base_manifest 与历史输出不更新；它们仍应按旧源 bundle 验证。此次变更不会把旧 0.1B session 资格改称新 profile 的资格。新资格应使用独立 smoke 工件和独立会话绑定。

本候选不提供旧缓存到新数值实现的转换。新 snapshot 应绑定新 manifest、新 consumer SHA、原显式 encoder/preprocess/projection 和实际 numerical profile；原 session_state_v1 仍只是本地研究序列化，不增加 owner/fencing 权限。

## 具体验收与尚未闭合项

资格方案见 QUALIFICATION_PLAN_V1_ZH.md：必须从新源码真实 build/load，逐参数对实际数组，执行明确初态与分段 state，导出 checkpoint 和 state 后在新进程回读。V1 的真实 manifest 只作历史核验；不可通过手工把 V2 改标签来冒充旧实际工件。

源码静态门证明改动范围和身份，不证明上述函数已经通过。后继必须冻结环境、实际输入／输出、完整子进程预算、失败保存与新的 RUN；由唯一 runtime 执行，不自行扩展到 0.1B/0.5B/1B、GPU 或完整 HIA 长资格。未提供旧原件时，其对应门须显示 unavailable，而不能制造旧数据。

这项修复不会闭合同语义四模态、七类 cell 训练、条件 law 校准、默认 Agentd 安装或完整 HIA 成本。它只使 direct-stem 的版本关系可明确审查与执行资格化。
