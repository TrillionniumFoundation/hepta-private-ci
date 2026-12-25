# 外部 Native harness：固定编译、执行与费用协议

当前只交 source-only。原生代码、旧 Rust tests、fixture、interval solver 均不在本轮重跑范围。
root 发布此源码后，才可明确授权相应阶段；本目录不自动写授权、不推 Git、不安装 Rust 或联网修复依赖。

## 阶段 1：仅物化新目录

MATERIALIZATION_AUTHORIZATION.json 字段：
schema="hepta.native-readback.materialization-authorization.v1"；
parent_authorized=true；published_source_commits=[实际发布身份]；
source_manifest_sha256=本目录实际 SOURCE_MANIFEST.json SHA；
native_checkout=完整干净且 HEAD=ca4bf923d0be4ce3679f4a067134b1d0a81513c3 的绝对目录；
producer_dir=/home/qian-qi/.cache/ndu-native-finite-bellman-reference-282018167c22-v1；
producer_result_sha256=0854ed4573296160f79a70cd3530a64eb474c83ec73087a55b28ca65a706e963。
固定命令：python3 -B prepare.py。此步核验发布源、Native Git/关键 blob、Native Cargo.lock、既有 producer 结果及全部消费产物身份。
它只创建独占 prepared_v1，复制自身 Rust 源码、渲染外部 Cargo manifest、复制原 Native 锁文件，并生成六案例的两类字节输入。
不会编译或运行任何 Rust，也不调用原 Python fixture/solver/interval；Git 命令只有只读 rev-parse/status。
root 必须保证 Native checkout 在后续构建全过程不被并发修改；原仓及 finalized sources 不能被写入。
预算：60 秒、256 MiB、100% CPU；阶段身份固定为 ndu-native-readback-materialize-282018167c22-v1。

## 阶段 2：离线锁定两份外部构建

core 与 state_id 独立处理，先 core。在各自 prepared_v1/<stage> 的 Cargo.toml 上调用：
rustup run 1.96.0 cargo metadata --offline --format-version=1 --manifest-path <该绝对 Cargo.toml>。
这一步允许 Cargo 在外部副本锁文件中加入新 harness root 并裁剪无关包；不能触碰原 Native Cargo.lock。
stdout/stderr 应完整落盘，metadata 上限 64 MiB；命令错误或超限均保留原失败，不修改依赖重试。
随后运行 python3 -B verify_lock.py core 或 state_id；它要求所有依赖的 (name,version,source,checksum) 身份属于原 Native 锁文件，仅允许新增该 harness root。
LOCK_ADMISSION.json 绑定外部 Cargo.toml/Cargo.lock 和原 Native 锁身份；不把 Cargo metadata 当作编译成功。
每 stage 预算 90 秒、1 GiB、100% CPU；Rust 1.96.0 必须预先安装，缺失保持 blocked。
离线 metadata 可能因 cache 不足而失败；禁止改成联网、换版本或调用复制的 Native 实现绕过。
编译前还必须核对已渲染 Cargo.toml、Rust 源和 shared/wire.rs 与 PREPARED.json 中的对应字节身份。

## 阶段 3：只编译外部指定 bin

core argv：
rustup run 1.96.0 cargo build --locked --offline --manifest-path <core/Cargo.toml> --bin hepta-native-target-readback-reference -j 1。
state_id argv：
rustup run 1.96.0 cargo build --locked --offline --manifest-path <state_id/Cargo.toml> --bin hepta-native-state-id-readback-reference -j 2。
cwd 固定为 prepared_v1；其中复制了已核读的原 Native .cargo/config.toml（当前只含 Windows 目标 flags），避免假定依赖 workspace 的 Cargo 配置会自动继承。
CARGO_TARGET_DIR 必须分别指向本新目录中的 core_target/state_id_target；CARGO_NET_OFFLINE=true。记录全部实际 argv、cwd、工具身份和显式构建环境。
不得调用 cargo test、nextest、原 just tests、Rust tests 或任何旧二进制来代替新 harness。
core 上限 300 秒/2 GiB/100% CPU；state_id 上限 900 秒/4 GiB/200% CPU。全部新构建产物总量上限 8 GiB，由外部 owner 在阶段内监控；不删除既有共享缓存来腾空间。
phase 失败、timeout、锁身份改变或源改变即停止该阶段；不换 target/编译模式反复冲关。
只在实际编译 job exit0、双 EOF、原 Native source/lock 未变、外部源/lock 与准入身份相同后记录二进制 SHA256 和 compile receipt。
实际 H job、stdout/stderr、资源计数和编译来源证据是 receipt 的依据；单填布尔字段不是编译证明。

compile receipt 的必要字段：
schema="hepta.native-readback.compile-receipt.v1"、stage、exit_code=0、binary_sha256；
source_manifest_sha256、prepared_sha256、native_commit、toolchain="1.96.0"；
tests_executed=false、locked_dependency_identity_verified=true、native_sources_unchanged=true。
此外保存实际 job_id、argv/cwd/环境、两个 lock SHA、LOCK_ADMISSION SHA、外部源码前后 SHA、输出日志/资源/终态身份。
两个 stage 分别需要真实 receipt；core 成功不自动解锁 state_id 的编译和执行声明。

## 阶段 4：各一次固定 readback

RUN_AUTHORIZATION_core.json 或 RUN_AUTHORIZATION_state_id.json：
schema="hepta.native-readback.run-authorization.v1"、parent_authorized=true、stage；
source_manifest_sha256、prepared_sha256、binary_path、binary_sha256、compile_receipt_path、compile_receipt_sha256。
固定命令：python3 -B run_readback.py core 或 state_id。
runner 不执行 Cargo；先核验源码、prepared、二进制和 compile receipt，再独占创建 run_<stage>_v1，按六案例原顺序启动相应 Native binary。
每例 stdin/stdout/stderr 各上限 128 KiB，每例最多 10 秒，全 stage 90 秒执行预算，外部 120 秒时限，512 MiB、100% CPU。
保存所有实际 stdout/stderr、exit code、字节 SHA、墙钟和累计 CPU/RSS；峰值 RSS 是进程/子进程统计，不伪称精确单案例内存。
第一个失败后，余下案例记 not_run_due_prior_failure；此前成功不改写。返回码非零、输出不完整或字节不符不能算作通过。
若所有 readback 已过，只声明本轮固定六份输入的具体 public API 兼容性；一般浮点误差、全图模型、全局选策和 backend 字段保持未闭合。

## 阶段身份、不可重放及剩余项

建议稳定 key 前缀为 ndu-native-readback-<stage>-282018167c22-v1，每个物化/锁定/编译/readback 动作各有预登记独立身份。
H UNKNOWN 保留原 job/key，不以换 key 重启。已有 prepared_v1、LOCK_ADMISSION.json 或 run_<stage>_v1 不覆盖、不清空。
本轮源码未编译，Rust 语法/类型错误或跨 crate 依赖问题尚不能排除；若后续发现缺陷，另做小于 500 行的新版本 source review，保留原失败。
当前 API 可见性已确认；完整 checkout、offline resolution、实际编译和真实 readback 都必须后续逐项得到证据，不能提前报闭合。
