# HIA 构建分组与真实 build-script 闭包：P0 修复

## 结果和范围

冻结的 15 文件候选通过 just fmt、git diff --check 与 119 项 Python 测试。真实 rustc 编译验证默认和显式 Gaussian feature 两种 bridge build-script 都有完整 18 项依赖。固定旧源仍精确复现原 25 项测试中的 1 个 closure error。

本轮没有执行完整 NDU 原生重建、全 Cargo owner 门或混合 native feature 门。CLI 测试执行真实参数解析、锁/profile/源码选择，随后在第一次 compiler Git 身份读取处注入停止；它不是完整 native 构建资格。没有性能、学习收益或 RSI 改善主张。

审查源固定为 2b83b3c2e45cca8835f81e4e4788ac985c7ed937。对 b30cb88bbd565e4e2dde58d08331a04b0d078ff1，13 原路径逐 blob 相同、2 新路径确实不存在。此目录是可重复的源码子集，不是整个仓库 checkout。合成 Git baseline 只供独立格式化确定 scope。

## 原 CI 失败与修复

NDU run 53180924776 / job 164684239989：原 native source producer、layout、archive、ELF naming/shared 命令因全局锁新加入 Gaussian 而触发原 allocator GNU 限制，在真正编译前拒绝。原完整日志保留。

Owners run 53180924742 / job 164684239760：原 target_provenance.py 静态收集两个 Gaussian include，但 cfg 模块在默认编译时不产生其 dep-info，期望 18 项、实际 16 项。原完整日志与本地旧源复现均保留。

主锁现在保留原列表移除唯一 Gaussian 项后的完整 190 模块及原顺序。紧凑 JSON 数组 SHA256 为 a091705344fa84980a5929a6a7a1fe1583bfc3f861c363bce22b6a9be6c1913c。fd_transfer/fd_sync 保持原样。14 个关键严格 admission 源与原 NDU workflow 经逐字比较完全未改。

新 gaussian_pairwise_toolchain.json 只含 Gaussian 一个模块，显式 borrowed ABI、空 platform/memory profiles 与原 bounded allocator profile。七个 compiler/target 字段必须与主锁相同，local 锁使用封闭字段集。默认选择完整主锁；只有 --local-numeric gaussian_pairwise_frame 才选择完整 local 锁。local 仍拒绝 seed-only 及原 native producer/archive/naming/shared/link-receipt 选项，保留 B1/B2/B3 和 GNU postprocessing 要求。

角色分别与各自完整锁建立双射。190 个主角色字段及顺序保持；Gaussian 原记录迁至 local_numeric_modules。漏项、重复、未注册、跨组均拒绝。local 源绑定从 13 增至 16，包括两锁与 HIA 源；Python consumer 描述符从 55 增至 56，先验证旧记录再绑定实际字节。历史 qualification/status 不变。Bazel 声明并导出 local 锁，现有 native_artifacts_gnu 目标仍选择主锁，没有虚构已资格的 Gaussian Bazel 执行目标。

Rust owned helper 独立检查 local 字段集、唯一模块、ABI、空 platform/memory profile、共同 compiler/target、主锁精确注册，以及 build record 的 local group 和主锁 SHA。原 feature/env、Linux x86-64 GNU、B1/B2/B3、ELF、archive 和 receipt 检查保留。旧 combined-lock 工件须重建。

gaussian_owned 只有函数、常量、只读 ELF 解析声明；无新增编译期外部执行、链接声明或构造器。该模块无条件进入编译 closure，未选 feature 时只条件允许该模块 dead_code。实际 link_owned_native 调用仍有原精确 feature 条件，函数内保留全部 env/receipt 检查。target_provenance.py 本身没有改动。

## 实际验证

| 套件 | 结果 | 证据目录 |
|---|---:|---|
| 原 validation matrix | 57 / 57 | gate_final |
| local role/source/feature | 18 / 18 | gate_final |
| 两锁与原 CLI 选择 | 19 / 19 | gate_final |
| 原 target provenance | 25 / 25 | gate_final_provenance_complete |
| 固定旧源 provenance | 25 项 / 1 个原 closure error | gate_final_provenance_complete |

最后 25 项补齐三个原始 policy 只读输入：固定 Cargo.lock 与两份原 apply-patch policy 源，没有解析或更新依赖。22 个必要 policy 输入及其中 9 个固定 SHA 全部一致。前述 57/18/19 使用完全相同、始终未变的 15 文件候选；所有相关测试源前后不变。

真实 bridge 编译默认/显式 feature 各有完整 18 项。原用例分别移除三个 helper 的 dep-info 得到六个拒绝，再验证真实 lease 失败保留状态。观察器仅记录真实 subprocess 返回、二进制与 dep-info，没有替换结果。完整编译原件和集合在 qualification 索引中。

独立收集器再次核对实际退出码、stderr 测试计数、packet 全部字节/SHA/Git blob、源码前后不变、旧缺漏两项与新 18 项完整集合。reference 子集 1572 文件、candidate 1574 文件。

## 原始失败保留

首次最小源缺 nextest/Clippy/policy 输入，全部缺件失败保留并从固定 Git blob 补齐。第一版新增负例误重复调用已关闭的 lease，原失败保留；后继分别调用原 products 严格检查，最后单独验证一次 lease 失败，没有改产品 closure。

首次 just fmt 的 Rust 部分完成，buildifier 全局缓存缺件。之后从主任务已验证缓存复制 v8.5.1 到独立缓存，核对 7757842 B 与 SHA256 887377fc64d23a850f4d18a077b5db05b19913f4b99b270d193f3c7334b5a9a7，再运行成功并按实际格式化字节重绑所有摘要。

fmt launch 1a2d2af3f92-5600-1b06 曾返回 unknown。原远端 job/output 目录读取不到，仍保留历史执行/效果未知语义，按原 request digest 正式封住未来原 launch。没有声称历史已回滚或 quiescence 已证明。后继在按冻结哈希复制的独立 candidate_final 目录执行，原请求未重放。所有原始回执保留。

## 组合与后续边界

两组仍使用现有 CODEX_HIA_NATIVE_LIB_DIR 单根。本轮只资格各组独立选择；同时启用生产 native 子 feature 与 Gaussian，单目录不能满足两锁，必须拒绝。未来混合消费需要显式分别验收的 artifact 根配置，本轮无自动回退。

本轮未触碰主任务 SOURCE/target 或其他进程。发布后必须继续观察原 NDU 与 native owners CI，完整 compiler/native artifacts/link/owner 结果另记，119 项测试不能代替这些门。

## 交付身份

- HIA_CI_FIX_FINAL_PACKET.json：811613 B，SHA256 ba79b711d60e04aeb2ed6ed15335c4d767e07f4746a24e0a54a4e3d7e3e271de。
- HIA_CI_FIX_FINAL_PACKET.json.gz：157991 B，SHA256 f5abc50b2b0c2ada664275c11c3a691c97b2edbea7aafbbc189251625cdc12fc，解压逐字相同。
- CANDIDATE_FINAL.patch：53327 B，SHA256 a002287b671282c6bfd6eea60ca9737fbda533b20f398ce797c0556c55943c6d。
- FINAL_QUALIFICATION.json：11165 B，SHA256 b2efe842942066f7e64138d0e804d920509c6547ca93684692e286a331805b1d。
