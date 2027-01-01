# Native memory Cell：本地资格验证与持久 next-use

## 当前整合与历史来源

下列固定来源、构建摘要和测试数字记录历史实测版本。当前适配器的 store 身份只保留实际 driver、model、manifest、build-evidence 和 adapter 字节绑定；已移除未经验证的 product/compiler Git 常量标签。新的产品 commit、tree、编译器与可执行文件来源由实际构建及运行回执分别记录，build-evidence 仍是 host-retained provenance，不提供独立执行授权。

两个历史 manifest 和原验证脚本保留原始身份。adapter 自身字节摘要已变化，历史 store 继续要求其原归档 adapter；不改写旧 identity 以接纳新代码。run_adapter_identity_validation.py 在原 run_operation_validation.py 全部通过后，以其真实 completed-owner 的独立副本检查当前身份可读，以及历史 adapter 绑定在 readback/execute 两个入口均拒绝且 store 字节不变。该补充检查不替代任何原案例。

本批已完成实际 HIA native 构建、整数 ABI 验证、Rust owner 冷进程 next-use，以及 operation 与实际 representation 的原子提交/恢复。对象是合成冻结 Q12 参数模型，不是已学习 MEM 头迁移、完整七类能力或 RSI。

## 固定来源

| 对象 | 身份 |
|---|---|
| 产品基线 | `e20ab931d1ebe5c4facf218a1e08df998b90c58c` |
| 基线 tree | `23107367b11edf0446ef16029c72a89f9c549547` |
| 基线远端分支 | `source/hia-product-integration-7b2979`；发布前 GitHub compare 为 identical，0 ahead / behind |
| 独立发布分支 | `research/seven-cell-memory-qualification-20261219-37580` |
| 最终源码 commit | `e86862f626c57ae1cd24dfe3188af4d6605a54fe` |
| 锁定编译器源码 | `TrillionniumFoundation/Hepta@ef784f65c50bcc3c72ffffbb715caadcf0f96b44` |
| Rust / Cargo | 1.96.0，x86_64-unknown-linux-gnu |
| 锁定 bootstrap / B1–B3 输出 SHA-256 | `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a` |

[最终源码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e86862f626c57ae1cd24dfe3188af4d6605a54fe)与[产品工具链锁](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/toolchain.json)固定可审。构建、缓存副本、状态和 nextest 都在独立目录；未修改共享安装、现有 HIA 分支或 main。`SOURCE_MANIFEST.json` 列出实测文件摘要；四个补丁经 `git apply --check` 和实际应用，重建出的七个文件逐字节等于实测源码。

## 源码切片与产品边界

| 切片 | 实际 diff | 行为 |
|---|---:|---|
| driver identity | +24 / −0 | 增加 feature、实际 executable 摘要及数值 profile；保留原 CLI |
| native naming offsets | +14 / −2 | 两个 checked_add 的 unwrap 改为字段明确的 fail-closed 错误；保留强 lint |
| native identity reply | +7 / −6 | 固定 32-byte 回复按 8-byte 块解码，转换错误返回 NativeBoundary，移除 expect |
| Cell qualification | +495 / −0 | Cargo +7、lib +4、新模块 +83、新 example +401；复用原 journal/codec |

`qualify_cell_builtin_memory_with_clock` 仅在默认关闭的 `memory-cell-qualification` feature 下编译，example 也要求显式启用。不启用 feature 的 example 构建已实际按预期拒绝。入口先持久 admission，只调用内置 MemoryCellModelPortV1 一次，再沿原 decide/commit 提交。

feature 是资格验证选择，不是服务授权机制。入口不取得共享 compute permit，也不验证外层 Circuit lease。原 infer_cell_with_clock、inference.control、journal 格式与 commit codec 均未改；decision receipt 仍为 DENY_ALL。普通 Agentd 请求未接到新入口，不能称为 production recovery。

## 新 helper 与 admission 重建

helper 摘要参与 Cargo admission，因此修改后实际构建了新输出，没有改写旧 build report 伪装兼容。以下 product/compiler 只替换原绝对工作目录前缀，flags 与实际记录一致：

```sh
python3 product/hia/build.py --hepta-root compiler --output native-lintfix-v1
python3 -B product/hia/tests/test_memory_cell_q12_dot_abi.py --library-dir native-lintfix-v1 --build-profile current-locked --report evidence/staged-abi-lintfix-v1.json
```

实际命令、返回值、stdout/stderr 摘要在 `evidence/core-v3r1-run.json`。新 build.json 为正常生成的 `codex.hia.native-build.v1`，native-selfhost、83 模块、compiler_fixed_point=true。B1/B2/B3 均为 679,927 bytes，输出摘要与锁定 bootstrap 相同。`naming_cargo_helper_sha256=888e48420df781e0caf79917f1e5b201d56fb642e94d77116cbce6b25c254cc0` 与新文件相符。build.json 为 556,758 bytes，SHA-256 `8e68691fc694dde1528265384476eaee6665df5823fd625f912b8121b102aab3`。

构建仍选择原 `gnu-ar-crsD` archive backend 和 `gnu-objcopy-f0` object naming；不声称本轮执行了独立 native ELF naming 分支。编译器、bootstrap 和三个 Q12 算术内核未为通过验证而修改，已安装工具服务的外部 ABI profile 也未升级。

## 实际构建、lint 与测试

Rust 命令在 product/codex-rs 执行，RUSTUP_TOOLCHAIN=1.96.0、CARGO_BUILD_JOBS=4、CARGO_NET_OFFLINE=true，CODEX_HIA_NATIVE_LIB_DIR 指向新 native-lintfix-v1。缓存/target 独立，进程 nice=10。未放宽测试超时或原始案例。

```sh
just fix -p codex-hepta-neuron --features memory-cell-qualification --frozen
just fmt
cargo clippy --frozen -p codex-hepta-neuron --example memory_cell_operation --features hia-native,memory-cell-qualification
cargo clippy --frozen -p codex-hepta-neuron --example memory_cell_operation --features memory-cell-qualification
cargo build --frozen -p codex-hepta-neuron --example memory_cell_operation --features hia-native,memory-cell-qualification
cargo build --frozen -p codex-hepta-neuron --example memory_cell_operation --features memory-cell-qualification
just test -p codex-hepta-neuron --lib --test-threads 4 --features memory-cell-qualification
just test -p codex-hepta-neuron --lib --test-threads 4 --features hia-native,memory-cell-qualification
just test -p codex-hepta-types --lib --test-threads 4 --features hia-native
```

just test 实际使用 cargo-nextest 0.9.154。最终两 profile Clippy 均退出 0，保留原 lint；日志仍有非阻断 warning，未声称零 warning。三个库回归集合分别 **312/312、333/333、104/104，全过且 0 skipped**，它们不是统计独立重复。

新产物上的原 staged ABI 门为 **151 原始案例、1,446 次 native 调用，0 failed / skipped**；含 207 次边界拒绝、24 个合法 clip 边界、256 个并发案例。原 131/151 门源码均未改；本批实际重跑的是 staged 151 门，不把未重跑的门计为通过。报告仍为 whole_product_qualified=false。

| 最终实际测试 binary | SHA-256 |
|---|---|
| hia-native + qualification | `a8e8c4fb61df2ad78850c8bfdd026854f0a5a4838b03f0f5a4a6de4c04b0bd32` |
| reference + qualification | `fa7f18538cc813584961b2b0a39e5687a61ce6101ea944f546b1d2d535dd41bb` |

这些是实际构建物身份；共享 backend 名称本身不足以证明 native。也不保证不同路径/环境重建出逐字相同的 debug binary。

## 冷进程、原子回执与真实调用

run_core_operation_validation.py 对最终两份 binary 使用新目录运行，**23 个真实子进程、6 组断言全部通过**。预定拒绝与 crash exit 属于案例，不是 23 个进程均退出 0。覆盖精确 clipped representation、冷读原 receipt、下一 operation checkpoint 连续性、state 推进后重读最初 operation、输入/runtime 冲突，以及三个 crash 窗口。

模型完成但 commit 前退出 73：保持 **UNKNOWN**，拒绝相同或新 operation 再 dispatch。commit 后退出 74，或完整 journal frame sync 后/独立 witness ACK 前退出 75：冷读原 representation/policy/checkpoint/model cost，再执行真实 next-use；Q12 模型不重做，不新增 tick 或 operation。

最终 native binary 的独立 GDB 取证直接观察 codex_hia_memory_cell_q12_dot、codex_hia_memory_cell_q12_clip、codex_hia_memory_cell_q12_logits：新操作 **[1,1,1]**，新进程冷读 **[0,0,0]**。这用于证明路径，不是性能比较。冷恢复仍重放已有 sparse tick 核验状态，hia-native 可能调用 sparse kernel，因此不称为零计算或完全不执行 native。

Core 去重键是固定 scope 下的 operation ID。caller request_id 属于原 observation，受 semantic request digest 绑定；内部模型 request ID 仍由 scope/operation 派生。这不是新增的全局 caller request-ID 唯一性注册表。

Python LocalHead.predict 是 float64 线性/低秩仿射头；本批 HMCELL3 是 Q12 hard-tanh、整数点积与符号输出，算子不同，未证明已学习 checkpoint 可直接无损迁移。Core 保存实际 owner representation：drive 截断至 ±8×2²⁴并补齐宽度，prediction 通道为零。未截断 raw logits 不在该原子 receipt 内。

原 model latency 与 host admission wait 沿现有 cost 字段保存；整个 child wall 明确为 null。冷读不用新耗时替代原计量，也不把 UNKNOWN 成本填零。本批没有完整外层计量、precommit 模型结果恢复、共享 compute/Circuit 授权、普通 Agentd 接线、性能优势或跨代 RSI 结论。

## 原失败与未观测 launch

原件保留初次 Cargo 网络失败、原 core pending 读取错误、两次严格 Clippy 失败及其后续修复，未抹掉失败。一轮较早 GDB launch 未观测到结果；同 identity 查询与取消也没有确定历史执行。确认原 remote job 目录不存在后，按原 exact request digest 正式 retire_unobserved：**historical outcome 仍 unknown，future original launch 已 fenced**。之后才在全新输出目录完成最终 binary 取证；不将取消 unknown 写成未执行。原管理回执另行保留。

## 完整证据与本地校验

| 原始包 | bytes | SHA-256 | 逐项验证 |
|---|---:|---|---:|
| native-functional-evidence.tar.xz，较早 v2 | 1,162,144 | `90603aed63fd5ce82129aad1d00b3688d2bdab7c4e37fc0474eb0e709d85aa9d` | 491 文件 |
| native-functional-evidence-v3r2.tar.xz，最终源码/新 admission/完整日志 | 1,157,304 | `6e471bb753f6094a6b31048322f760964c0051690f78add5fac3bae57bc3a9e8` | 262 文件 |

两包均固定远端 file version 分块读回，核每块 SHA/offset 与全包 SHA，再以 data filter 解包并逐项核 MANIFEST.json。原始日志含环境路径，作为受控证据保存，不能未经检查整包提交公开仓库；公开源码、本文和 SOURCE_MANIFEST 不含个人账户或远端路径。

| 关键结果文件 | SHA-256 |
|---|---|
| evidence/staged-abi-lintfix-v1.json | `e04a58d93e88cf69bc3e2e6d7a46a33fa605de029a4c5e8093ec226d5f702dc5` |
| evidence/core-v3r2-run.json | `cd2a44e23ea57474ba01864086194f4ff51ae39d7da6cb1e7986ac0e704ce3f5` |
| core-operation-validation-v3r2/RESULT.json | `e410b86c6bb185dd84ed11cece0a4ae772f07429e7381cb827547c4ebd03db27` |
| evidence/native-call-trace-v3r2-fresh.json | `fdc0bedd6479d5a9d141998aedebe4d262e743946f731f4584daa84a93f034fb` |

四个 Python 资格验证/适配脚本的实测原字节保存在包的 source/ 中。公开复现脚本位于本目录的 `native/`，在上述 Rust commit 之后独立发布：以 Ruff 0.15.13 格式化，四个文件与对应实测原件的 Python AST 全部相等。`NATIVE_QUALIFICATION_SOURCE_MANIFEST.json` 记录原始实测身份，`NATIVE_VALIDATION_FORMAT_MANIFEST.json` 同时记录公开格式化身份。没有用格式化后的摘要改写历史运行身份，也没有为格式变化重复训练或原生测试门。

adapter 在运行时读取自身文件并绑定 adapter_sha256，因此格式化也是可观察的版本变化。旧版摘要 a45dd1… 对应的已有 store 必须使用归档中的原 adapter 字节恢复，不能直接换成 5436f7d 中摘要 3debeea… 的格式化版本。公开版本用于新的 init 与新身份；原 22 进程恢复证据仍属于原字节。3debeea… 另有七类 population bridge v4 的 11 冷进程验证，两组实验身份分别保留，不能互相替代。

完成前述两个 profile 构建后，可在新输出目录运行：

```sh
python3 -B research/seven_cell_audit_20261219/native/run_core_operation_validation.py --native-binary /absolute/native/memory_cell_operation --reference-binary /absolute/reference/memory_cell_operation --output /absolute/new-validation-directory
```

旧稳定 adapter 的完整 child wall 与本批 core 的 model cost 是不同合同；缺少原完整外层计量仍应 pending。
