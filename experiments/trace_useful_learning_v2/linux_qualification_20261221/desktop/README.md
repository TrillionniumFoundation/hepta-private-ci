# 固定组合源码的 Linux 首次验收：取消状态证据

此包封存 desktop 的真实首次 Linux 验收。真实同源 Codex CLI 构建成功；worker 正常 just test 在产生 Nextest 测试结果前收到取消，退出 −15。**这不是 Linux 验收通过，也没有以 Mac 的 UnsupportedPlatform 分支替代 Linux 成功路径。**

## 已观察状态

| 阶段 | H job | 真实终态 |
| --- | --- | --- |
| 同源实际 CLI 构建 | 1a29b89855f-d253-73d2 | succeeded，exit 0 |
| Linux worker provider/host/bridge | 1a29ba3e518-d253-75f6 | cancelled，exit −15，timed_out=false |
| Native route | 未启动 | 无结果 |
| Agentd restore/Circuit | 未启动 | 无结果 |

源码固定为完整树 ee850c3f8d29da5bac7260d9399b173acfb3f6f8、codex 树 0040786aab89b22d17cdd5331437fe5abdd838ad，manifest SHA256 c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3。安装时与取消后均对全部 13,585 项复核路径、类型、Git 模式、字节、SHA256、Git blob 与重建树；源码与 Cargo.lock 未变。大源码 tar 和 CLI 本体保留在原独立目录，此包以真实 SHA/大小引用，避免重复包含 1.45 GB 二进制。

CLI 使用 Rust 1.96.0 和 cargo build -p codex-cli --bin codex --locked --offline 构建，wall 1623.742 秒，子进程 user CPU 2347.620 秒 / system CPU 317.239 秒。其 ELF 仍在、重新哈希一致，SHA256 eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a。它是真实 exact-source CLI；以后若跨主机复制复用，必须标记 desktop 构建来源，不能冒称新主机构建。

worker 运行约 908.335 秒后被取消；请求预算 7200 秒未用尽。保存 unit 日志报告 CPU 1596.978 秒、MemoryPeak 8,685,993,984 B、swap peak 0。cancel-request 仅有时间、job id、nonce，未指明发起人或理由。可见日志未提供 OOM 或取消原因证据。后续 unit 已卸载时 systemctl 的默认 Result=success 不能覆盖实际 cancelled 记录。

worker log 以 just test 被 signal 15 终止收尾，没有 Nextest Summary/JUnit、四个 Linux 成功测试的结果或数值证据标记。包装器未写出 final receipt；原 start receipt、完整日志、H 终态与原 cancel/exit/witness 文件均保留。没有把缺失 final receipt 改造成成功记录。

## 缓存与恢复边界

取消后 declared target/debug 实际仅剩 CLI 与 Cargo 锁文件，deps、.fingerprint、测试 ELF 不存在。本任务没有删除这些文件。读取实际配置和正常 cargo metadata --no-deps --locked --offline 后，当前 build_directory 与 target_directory 指向同一独立 target；原 Nextest metadata 若仍在，也原字纳入并记录其中路径。**不把没有编译缓存的状态称为缓存恢复。** 缓存缺失原因与取消是否相关尚未确证。

旧四次 R2 服务取消的原压缩包及记录一并保留，仍均为 cancelled / −15，不能作为 PASS。路径准备、Git 模式额外假设、只读辅助诊断脚本失败也保留并分别解释；没有删除不利结果。

## 后续资源发现

已检查配置主机、现有工具目录与 Colab/Kaggle 插件搜索。可见工具中没有相应计算入口，插件搜索没有匹配；main、ai395、pocket4、ROG 的当前 PATH 与选定 Python 未发现对应客户端。此范围不证明所有账户/虚拟环境不可用，没有读取凭据内容。

ROG 独立 Linux boot、已装 Rust 1.96、约 46.8 GiB 当时可用内存及约 242 GiB home 余量已实际观察。root 明确授权在新目录以同源、锁定依赖和正常 just test 做一次新验收，并允许经 ABI/哈希复核后复用 desktop 真实 CLI。后续尝试保留独立 job/log/成本；本取消包不包含任何尚未发生的新测试通过声明。若再次同类取消，不作盲目循环。

## 内容与复核

STATUS.json 给出身份与结果；logs 保留完整原日志；diagnostics 保留原 durable job 记录、unit journal、源复核、缓存/metadata 检查、H 终态与资源发现记录；input 保留完整 manifest、依赖清单和旧取消包。MANIFEST.json 对包内每个文件给出长度与 SHA256。源码、日志、历史结果不因封包而修改。
