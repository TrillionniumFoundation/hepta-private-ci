# Terminal-table 工程门 V2：独立静态复核

结论：PASS_STATIC_WITH_ACTUAL_ENGINEERING_EXECUTION_REQUIRED；本范围未发现阻断。
没有 AST、import、编译、测试、fmt、CLI执行、H、工作流触发或ref操作；没有更改产品源码或旧运行。

## 1. 冻结对象与阅读范围

- helper 4465495754912bb02e97d955691465f0600c58b6：421行/30625B，
  SHA256 5d8b8d4f040f6438005b1cc7d27d00989e6897a392b3e992e4b1dede3ca5fa33。
- workflow effe7f0f4e00f0afb3732b0f427280df1867e559：114行/4741B，
  SHA256 55008e1f2e96c7497fcbdaea06e1fb52d7b8fcc9624b4660000c799c91a60be9。
- RUN 1c585622367e103bdf8d948a1ebd194a09355ae3；协议 b0de06229a2815edf508bf47e892271176c3c0dd。
- 精确差分 31505b6a93c5aa8e3d90f216e0f1bd925f53a5fa。
- 源码8c4bc467385f24206fce64d2c05f9e4b4758f16b/tree14ce29df470d5c07352d0cdb875ffe1744d0fd5b；
  base2bc2d45fb1d138c76a51160e2e8d8b911242f66b。

全文读421行、114行、81行协议和全部差分；解析整个532行RUN。
另从Git独取旧helper f004129a8b99afd5eaf2db4756a3f0481f1fc0fb及WF5865a34a4ae89552e0b9fb49d3fb5d19018c8f0d。
独立重放21项helper/9项WF替换，逐次匹配occurrences后，完整候选均逐字相同。
RUN的68路径唯一、总1087588B、26个changed Rust及两个engineering三元组一致。
本审查未重新下载全部68源；实际gate仍逐件hash且核真实Git tree/完整NUL diff。
新四件CLI Cargo/build、cargo-bin、build-identity原字SHA/长度已独核；
全文读CLI Cargo138/build23，读cargo-bin实际解析路径1–141与build-identity生产逻辑1–130。
旧两次失败数字作为ROOT/作者回收的背景；本轮没有重做其完整ZIP/JUnit验收。

## 2. 短目录和真实binary接线

mkdtemp在/tmp内创建独占ht-*根，检查当前uid、私有mode、直接父路径、非symlink与≤24字节；
TMPDIR/TMP/TEMP均绑定返回值，保存真实路径，不复用固定共享tmp，不删未知目录。
此条件解决已知长前缀来源，不保证任意fixture未来拼接的路径都在SUN_LEN内。

CLI Cargo确有package codex-cli和bin codex；build脚本明确ordinary build可unbound。
在相同固定checkout/locked Cargo.lock及全新target中真实cargo build该bin，
实际target/debug/codex须regular executable；全文件流式SHA/Git字节hash和读前后stat入报告。
随后真实--version正常退出且保原stdout/身份；CARGO_BIN_EXE_codex只在这些步骤成功后设置。
原cargo-bin优先读该实际env路径；Bazel runfiles模式与继承binary/release绑定被拒绝。
最终再次全字hash等于test前；不把普通内嵌unbound身份说成release签名或owner权限。
binary本体不上传，不能把其摘要误称为已经收到整个ELF原件。

## 3. 时限、失败原件与命令顺序

新有限合同是job90min/step79min，command绝对4500s；build1800/test1800/fix600/fmt120/普通30。
每个run取单项和剩余deadline减5秒的较小值；final capture另90s，owned group TERM/KILL窗口2s。
四大命令单项合计4320s，仍必须给Git、工具、hash/快照留实际余量；没有必成功或旧预算内成功承诺。
平台step/job是硬外界；Python读hash/快照/发布不是全部由command timer硬中断，协议准确保留此限度。
build_jobs/test_threads=1仅软件并发设置，不是物理1核或总CPU/RSS硬上限。
rusage分self/reaped_children，RSS峰不相加；未收割或脱组后代不冒称已计全。

每个实际命令独占session/group，保argv/log/exit/timeout/cleanup；清理未确认就拒绝后续命令。
命令次序保持build→原两crate just test→两crate fix→fmt --base；无筛选失败测试或擅增重试。
正常错误后尝试保源snapshot/JUnit/日志与最终binary观察；强杀/磁盘失败不保证全部末回执。
artifact排除work及短tmp内容，保存原日志、源、各阶段差分/状态、JUnit、numeric原行与平台outcomes。

## 4. 实际验收不能由caller字样开启

helper绑定真实engineering HEAD/GITHUB_SHA、source commit/tree/base祖先距离14、一次push attempt1、
68个实际source pin、完整workspace稀疏范围、26个真实Rust diff；未只检查非零hash。
before build/test源干净；tests后pinned字节/工作树仍不变，才接受原固定源测试。
完整JUnit无failure/error/skipped，Bellman恰68；14个必需Bellman叶、3个Agentd叶各唯一，Agentd总数从原件观察。
固定3 eta×2action六条numeric必须来自一次真实just_test stdout/stderr，保byteoffset/raw-line/extracted SHA，
原input_json_hex的SHA逐项吻合；这不替代后续B2严格区间接收器。
fix/fmt只准两crate/src内Rust变更，真实patch完整留待审；postprocessed_content_tested=false不变。
最终gate还需build与binary恒等、tests、source未变、fix/fmt退出0、最终capture、scope和numeric全满足。

WF只监听新V2 RUN、contents:read、独立concurrency且cancel-in-progress:false。
它不取消旧queued门，不重写旧失败/skip，也不授予产品发布、自然任务接受或完整CellUpdate授权。
本轮仍待ROOT唯一正常触发及实际原件；上述static PASS不是测试通过。
