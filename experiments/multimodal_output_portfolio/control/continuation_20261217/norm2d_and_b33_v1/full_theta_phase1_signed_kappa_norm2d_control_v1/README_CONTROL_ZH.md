# 5-lane 与阶段观测版：控制交付及原 stage 状态

本目录只交付已冻结 stager、完整前后差分、文件元数据回执和控制边界。科学包仍为 `full_theta_phase1_signed_kappa_norm2d_observed_v1`，其 22 件、436607 字节及原 INPUT / PROCESS 完全保留。

## 1. 已完成的文件闭包

科学 DELIVERY 为 Git `0983686a0c6de8e1218d7f182523a741f896b8c1`，7153 字节，SHA256 `30cc23b3afddca68a8bb02572d7ab7002a893473f54b510575ee3f336d2ab7c7`。stager 为 Git `c8ed847dbae074539a4f2f0a5514710e848c66de`，8465 字节，SHA256 `05b4b3725856b3f83ea342e3de6bbbcbf62d8110f5a406cf1b30b19ec0abdbea`。

本地工具恢复后，作者从此前正常 Git 全文回读缓存补存缺失文件。纯标准库文件元数据检查 `75845d` 正常 exit 0：22 件科学 payload、科学 DELIVERY 和 stager 共 24 件，完整字节数、SHA256、Git blob 均逐项相等。完整清单见 `LOCAL_MATERIALIZATION.json`。这一步没有导入、编译、执行任何候选源码；没有 H、模型、求解器、codec 或 ref 调用。

科学 DELIVERY 中“编制时本地离线”的说明保留为历史状态；本目录的新增回执记录后续补存，不修改该冻结 DELIVERY。

## 2. 原 stage 的 UNKNOWN 与退役

ROOT 报告唯一原 stage：

- job：`1a2964aea0e-d253-1960`；
- key：`ndu-signed-kappa-norm2d-observed-source-stage-v1`；
- 初次结果为 `launch_unknown`；
- 原 ID 的 status/read 报告远端作业目录缺失；同 key 的原请求只重用该原作业；
- ROOT 随后使用原生 `process_retire_unobserved`，报告 `future_original_launch_fenced=true`、`retirement_publication_confirmed=true`，历史状态仍为 UNKNOWN。

上述平台事实在本控制包中明确标为 ROOT 消息报告；作者未取得并独立绑定原始 retirement 回执。远端目录缺失不能证明历史上没有执行，退役也不把历史 UNKNOWN 改成成功或失败。

本包没有替代 key、替代 stage 请求、科学启动请求或自动重放。ROOT 正独立审阅另一种纯元数据运输方案；其真实原件和新准入证明应另行接收。科学来源、INPUT、PROCESS、单 CPU0、1 GiB cgroup、180 CPU / 240 工作 wall / 250 发布 wall 等冻结条件不因此改变。

## 3. stager 的改动和独立审核

`SOURCE_DELTA.patch` 从原 8107 字节 stager（Git `4954a6f40011e6b4e24b7620e28dec2ed47369e3`）到本次 8465 字节 stager，共 3 hunk、9 行新增、7 行删除。它更新独立任务路径、schema、完整 INPUT / PROCESS 身份和两条实现/预算元数据门：

- 单次 norm 使用一次 2D scatter，固定 56 次 norm；
- CPU 亲和仍为 [0]，工作 wall 仍为 240 秒，完整观测边界数为 428。

原 15 件 stage 文件、145 件模型输入 bank 闭包、48 件原生 F32 梯度完整哈希、原科学 unit 状态门和独占目录/文件写入语义均保留。stager 不导入科学模块、不计算模型或求解器。

ROOT 全文审核和 T 独立 peer 均已接收。T 的 stager peer DELIVERY 为 Git `637b925193eb89ddfbe2d8f9221bef91fcc21d16`，报告为 `a1285605c903aad94411a84854bb8ab948975484`；peer 完整正反应用差分并核对原文，未发现静态阻断，执行次数为零。

## 4. 为什么此包不冻结一个替代 launch helper

旧 `build_requests.py` 的 launch 路径要求真实正常 stage terminal、完整 stdout 和完整 ROOT_STAGE，并把原 stage 输入哈希逐项绑定。当前原 stage 历史 UNKNOWN 且已退役，不能用本地文件齐备、目录缺失或源码 peer 替代这些实际准入条件。

`GENERATOR_ADAPTATION.json` 保存后继 helper 所需的精确科学常量和原 helper 身份，仅为非可执行变更表。它不选择运输方案、不产生任何 key。ROOT 确定并独立接收新运输方案后，若需要新的 metadata helper，应另行冻结其实际准入语义；不能给旧 helper 填一个虚构成功回执。

本目录的交付状态是：源码和文件闭包完整、静态审阅完成、原 stage 平台历史 UNKNOWN 且报告已封阻未来启动。新科学结果尚不存在；原 signed-κ v1 的 exit 1 / INCOMPLETE 前缀和其正常独立数据接收保持不变。
