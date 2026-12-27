# 真实 PFT F64 校正块的类型化读取闭环

## 已实现的边界

生产源码改动只有四个文件：Hepta Neuron 新增 `pft_vocabulary_correction.rs` 并在既有 `lib.rs` 显式导出；Agentd 新增 `pft_vocabulary_shard_adapter.rs` 并在既有 `lib.rs` 显式导出。新增实现合计 349 行，两个 `lib.rs` 只增加模块和符号导出，不重写其他实现。

实际调用链为现有 `load_pft_parameter_shards_v1` → 完整原始字节校验 → 两个各 25152×9 的 F64LE 张量 → 单行 `base_logits + B * phi` → 全部 50304 个 F64 logits。B 是训练得到的词表校正；原模型的 50304×128 head 与冻结 backbone 均不由它替代。

adapter 复用真实 learning-artifacts 的绑定、布局、manifest、retention receipt、文件读取和摘要复核；没有重新实现或模拟 loader。数值层检查长度、摘要、有限性、特征约束以及算术溢出。所有输出携带 `AuthorityPosture::DENY_ALL`。

此阶段没有添加 SharedTerminalRuntime actor 请求、resident variant、CURRENT admission、Replay 授权、签名或发布调用。独立资格 crate 编译四个真实仓库 crate，并逐字包含 Agentd adapter；完整 Agentd 的依赖图尚未编译，生产 owner 尚未激活。这一验证范围不能写成“生产接入完成”。

## 源与谱系

补丁基于 `328e66142a284dcd274444601352c32578bdbcec`。PFT shard/storage/boundary binding/pinned 和 Agentd SharedTerminal/Pen 相关实现与审阅的 `a26a5fafe0f63b1bcc783fdf2ee72533194ae29b` 逐 blob 相同；owner-current reader、Neuron lib 和 types lib 有既存差异，保留不变。

`profile/FEATURE_CONTRACT.json` 固定了原 Pythia-14M revision、六个模型/分词器文件摘要、hidden-state 提取方式、原始 F32 head 路径、target positions、精确 basis 以及特征归一化公式。`VOCABULARY_CONTRACT.json` 固定完整 head 行顺序，包括 padded/unused 行，不能缩减成分词器词表长度。

basis 来自原 `9c6a95edc220021af828db888ba555263b9cc29f` 归档 COEFFICIENTS.npz 的 `basis.npy`。只读取这个成员；没有从种子重新生成，也没有读取归档中的其他矩阵。原 NPY 为 8320 字节，raw F64 C-order 为 8192 字节。恢复凭据记录了完整 Git blob、归档摘要、NPY/raw 摘要与 128×8 形状。

96 行回放只读取已冻结 FIT_INPUTS 的 train/protection z 与 phi。这是缓存到 Rust 的跨语言数值验证，不执行新的 tokenizer/backbone/feature 提取，不构成新独立样本，不访问 validation/test 或 AQ 数据。

`PIN.json` 是执行前冻结的本地资格 pin。它包含完整模型、特征、词表、两个 owner raw 参数摘要和布局。现有 `PftBoundaryBindingV1` 仅作为字节读取的既有结构使用；没有构造 `PftBoundaryOutcomeV1`，没有伪造线性求解次数或 Converged handoff。训练方法仍明确记为 200 步 GD。Generation 1 只是隔离 qualifier 中的 manifest 格式元数据，不对应任何真实 CURRENT 事件。

## 编译证据与复现

首个 compile-only 在 ROG 的独立目录进行。源先固定到完整 commit，再加入四个候选文件。`just fmt` 成功；随后四个真实 crate 和独立 qualifier 使用现有 Rust 1.100 / Cargo 1.100 离线 release 构建成功。原仓库 toolchain pin 是 1.96，本次使用现有 stable 1.100；不声称已经验证 1.96 或所有平台。第一次编译约 22.65 秒，包含源检查/格式化的流程约 27.04 秒。

`slice.Cargo.toml` 只收窄 workspace 成员，不改四个真实 crate 的 Cargo.toml 或源码。`slice.Cargo.lock` 保留实际解析的 72 个包；与原锁文件相比只增加资格 crate 本身，没有新增第三方版本。该切片不改变主仓库依赖或 Bazel lock。

`build_slice.py` 在根审核并提交源码后，可用固定 commit 的全新干净 checkout 重建。它校验 `SOURCE_MANIFEST.json` 中的四个产品文件、全部复制 crate 文件及资格源码，创建新的独立切片，使用 `cargo build --offline --locked --release`，保存二进制身份、原始日志、CPU 时间、独立峰值 RSS 和耗时；它从不执行二进制。

示例参数中的路径需替换成独立任务实际路径；`--source-commit` 必须是根冻结后的完整 commit：

```sh
python3 build_slice.py \
  --source /task/source \
  --source-commit FULL_FROZEN_COMMIT \
  --out /task/build \
  --cargo /task/toolchain/bin/cargo \
  --toolchain stable-x86_64-unknown-linux-gnu
```

构建必须由已有 H process 接口施加 CPUQuota=200%、MemoryMax=1 GiB、最长 900 秒。CLI 自身不创建或绕过任何资源 gate。首个构建的 systemd unit 在回收时已被清理，无法追认其 CPUUsage/MemoryPeak；记录声明的资源约束及可核实的 wall time，不把 unit 清理后的 infinity 字段解释成实际执行资源。

## 固定数值资格计划，尚未执行

根冻结并明确 GO 后，`qualify_cached_forward.py` 执行一次固定资格。它校验 profile、可执行文件、FIT 和两个实际 TCP peer 的 B200 NPY、原中央 B200 的完整 SHA，严格检查 dtype/shape，将两个 owner 导出为各 1810944 字节 raw-F64LE，核对预先保存的 raw 参数摘要。

参考值按原中央 checkpoint 和原 96 行 z/phi 计算全词表 logits；Rust 通过真实 adapter 独立加载两个 owner 并计算同样 96×50304 输出。验收阈值预先固定为最大绝对误差 ≤ 1e-8，所有输出有限，原 owner 拼接与中央参数逐值相同，authority 为 DENY_ALL。

16 个拒绝案例覆盖 owner 调换、retention receipt 错误、布局错误、manifest 篡改、短张量、F32 长度、payload 篡改、通过真实字节 manifest 验证后的 NaN/Infinity 张量、输入绑定错误、短 base、NaN base、Infinity phi、phi 范数错误、常量特征错误和有限输入导致的算术溢出。NaN/Infinity 测试为专门构造且重新做字节绑定的负例，确保到达真正的数值拒绝层。

资格必须在启动 Python 之前设置 `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`，再由 H process 施加 CPUQuota=200%、MemoryMax=1 GiB、最长 300 秒。它不会更改预算、补跑或调参；失败保存 FAILURE、原始 stdout/stderr 和完整文件 manifest。所有大数组保留远端精确身份，只回收紧凑结果。

完整 Agentd actor 的生命周期/撤销/源更新/过期验证及真实 encoder→phi 的在线路径仍是下一阶段，需复用既有 owner/registry，不能由这个数值资格替代。
