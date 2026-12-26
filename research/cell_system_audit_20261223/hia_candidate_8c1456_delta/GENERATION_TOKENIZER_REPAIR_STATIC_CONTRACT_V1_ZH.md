# Generation tokenizer：最小修复与原互操作门静态提案 V1

状态：未应用、未构建、未运行测试。固定产品来源为 8c1456bad6b6169c68591fece26f2da111d82b06 / tree 0eee3be764888bb671106e596637bb9e5044f2e7。本文给 root 可审的最小候选与原测试合同；物理 runtime/probe 尚未固定，不冒称可立即派发的完整执行请求。

## 1. 已完成的语义、argv 和输出核对

真实旧 producer 来自 23c415fe69500410fabdec59966d56da13f184d8，blob63886beb15c459d5db76ede7dee0acc7b095c863，17052B / c9d49344342b614e4d3afa3cd28cffa36dcd3e4c535586f40185c47c2d402a77。新 script 为 blob e6c3542f8f48c6c8a79891a3a460737f01759dbd，18594B / 05f3b47a061bf94cb0c60a26a442150a14ac9dab6364292e0c81903dfe8a6677。完整22982B差分和两份源码已读；仅排版变动，标准库 AST 去位置相等，函数形状、常量相等。metadata job 1a2a78e85d1-d253-1acca 实际0，只解析/哈希/写报告，没有导入或执行仓库模块。

原操作 inspect/count/serve，artifact-root/runtime-root/manifest 三路径及 manifest-sha256/provider-id/model/revision/profile-sha256 五选择字段都不变。strict UTF-8、完整 payload、special-token policy、精确 runtime inventory、完整 manifest、artifact/model/normalization 拒绝条件、worker control frame 与响应 schema 都未变。pin 文件中 retrieval artifacts 只是用于拒绝混同的来源；本门使用自己生成的 qualification-only causal BPE，不需下载或打开这些检索模型资产。

但完整 producer 文件哈希参与 artifact_owner_sha256，进而进入 tokenizer_version。新旧绑定的字符串/摘要应不同。语法树一致只支持该次 pin 改版有明确源码依据；旧 observation/receipt/PASS 均不能改名复用。

Rust read_pinned 在 worker 创建之前核独立固定 PRODUCER_SHA256。当前原常量仍 c9，而同树脚本实际05f3，故现有同树互操作正向分支确定首先拒绝。此结论是静态推导，不是已观测测试失败。

## 2. 两路径最小候选

生产只有 generation_tokenizer.rs 的一行固定常量 c9→05f3。510B补丁为 audit-analysis-v1/MINIMAL_REVIEW_ONLY_PRODUCER_PIN_FIX.diff。保留独立 admission pin；没有运行时自行对任意给定脚本计算一个“预期值”来授权。

第二路径只在现有 scripts/test_generation_tokenizer_manifest.py 加入14行（两个stdlib import和一个test）。其文件候选为 repair-proposal-v1/test_generation_tokenizer_manifest.py，8712B / c46171055a3f30d05304a9519d282b8cd090964d2781f682d4a549bf610b4a29；1150B差分为同目录 PERMANENT_SOURCE_PIN_REGRESSION_UNAPPLIED.diff，SHA93e9a4b4d77952dd4f649c43320b602e38753ab445b7722bf063f28e00768fc5。

新增 test_rust_producer_pin_matches_complete_repository_source 从同 checkout 读取明确 Rust 路径，要求恰好一个64位十六进制 PRODUCER_SHA256 声明，再用独立 hashlib.sha256 比对实际 producer 完整 bytes。缺声明、多声明、Rust旧pin或脚本后续变化都不应静默通过。这个测试不写常量，不生成许可，不使用 Rust include_bytes，不新增跨 Bazel 的代码包含依赖。原八项 admission 测试保留，形成九项；它不依赖实际 tokenizers runtime，不把 metadata 一致性当功能通过。只做源级提案，未 import/运行此候选。

## 3. 原实际五例互操作门

完全复用固定 8c14 的 scripts/test_generation_tokenizer_rust_interoperability.py 和原 Rust example。五例顺序为 positive、asset、manifest、producer、runtime，四负例都在实际 Rust prepared 后只改变各自私有目录的完整原输入，再要求 readiness/count 拒绝，最终 checked_close 和实际进程组消失。不存在“新脚本未调用但用reference计数”路径。

正向固定七份 payload：ab、a、b、é你好、含NUL/换行/反斜杠/引号的字节串、ab重复602、完整 canonical JSON。各用 Context 与 provider 两个真实 trait 计数；example还核三种非法 payload、wrong attempt、原 expiry 不刷新。独立 oracle 只服务这份明确单merge人工词表。成功输出明确 production_model_binding_qualified=false、actual_memory_consumer_qualified=false。

原脚本每例父时限40秒；stdout/stderr各16KiB；收尾wait2秒；五例串行。原固定 Python worker 总wall30秒、CPU15秒、RLIMIT_AS 1GiB；单 readiness/count 截止1秒；完整 payload 上限32MiB。这些都是读到的源码约束，不是凭旧PR正文推导新host已达到。

原私有fixture使用 TemporaryDirectory，正常退出会删除其临时材料；原输出保留actual argv、实际结果、probe SHA与host信息，但不是完整五目录永久归档。若需要比原测试更强的原件保留，应独立明确 wrapper，而不能声称原脚本已经留下全部临时文件。

## 4. 实际输入已知与未绑定项

当前8c14 helper exact_tokenizer_artifact.py为10276B / ee765db159a6b3f0d1ee8ad3cd291681963911e295fd3e1a77c04315422e11a7；pins JSON为4684B / edf1736e10d94e9718f0533aab6082fbedf266fb1684af16bde066342f3a683c，分别与 producer 常量相同。25个 runtime file pin 合计10,578,023B，其中 tokenizers/tokenizers.abi3.so 10,376,544B / f93e70f7225aee9912df95d43526a0739ee38f536f9f875acadf796d00da5f5d，tokenizers版本0.22.1。完整表在 GENERATION_TOKENIZER_REPAIR_INPUTS_STATIC_V1.json；这不是实际本地runtime已观察的声明。

尚需 root 固定：独立 checkout、原树/候选/锁与工具实际pin；完整25文件物理runtime目录与inventory；实际Python和Cargo/profile/env；新构建 example 的完整ELF；唯一h key/argv/limits及执行前后源码。没有寻找/下载替代轮子，没有假造一个物理目录。

命令形状如下，尖括号项不是可直接派发的值：

```text
<fixed-python> -I -B <isolated-root>/scripts/test_generation_tokenizer_manifest.py
<fixed-cargo> build -p codex-hepta-context-compiler --example generation_tokenizer_interoperability --locked
<fixed-python> -I -B <isolated-root>/scripts/test_generation_tokenizer_rust_interoperability.py --runtime-root <actual-pinned-runtime-root> --rust-probe <actual-new-probe-ELF>
```

源码本身没有固定整个五例 h job 的外层限额。提议新的功能门外层为300s/2GiB/CPU100/nice10/0retry，保留内部所有原时限；这只是供root审阅的新wrapper限额，绝不冒称历史原h参数。构建限额/profile由root结合实际工具缓存单独冻结，当前没有可继承的已审新ELF。第一次失败保留原件后停止，由root决定后续，不自动改pin、刷新期限或fallback。

## 5. 成功判据与身份范围

九项 manifest 全通过只说明源码 pin 一致性和原 admission 合同；实际五例需要同一新ELF/当前producer/25原runtime、实际h终态0、完整结果、5例全部成功、skip0且cleanup成立。任何历史五例PASS不替代这一轮。case数、两trait计数和worker操作分别报告，不能把它们算HIA f0或生产模型资格。

本提案不改模型、计数策略、独立授权边界、physical identity/currentness或清理逻辑。它只修确证同树接线失配并加永久静态防回归。root唯一实施/派发/发布；本代理未修改共享checkout、refs或target。

## 6. 审计参照 main 的新观察与发布范围

主报告的703项“new等于main”固定指8ff72549f6972c29fa4466e1b77be918ad353b83。root随后观察main已到6e2a66bf908d12252a455a612e60fa613c7c654e，经5d7c75b4/56dc7b08/6e2a66bf三项privacy整理。这里记录为root提供的后续观察，未自行fetch/读取该三提交源码，不改旧固定对比清单，也不称8ff是当前main。

发布只选本次source审阅结论、固定Git IDs和计数/覆盖。旧比较响应、旧research/raw archives或bound artifacts中可能含已被main撤回的原始内容；不得据此提案重建或重新公开。原大页仅保留为受控本地取证，不自动纳入公开交付。
