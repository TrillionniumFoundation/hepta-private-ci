# 428e 原增量 Z 坐标修复 whole-NDU 门：独立静态审阅

结论：在以下固定范围内未发现阻止 ROOT 发布新正常工程事件的静态问题；不是编译或测试通过结论。
本审不启动事件，不修改旧事件、产品源码、H 或 Git ref。

## 固定对象

- 候选包：d3dec6953a70b27f386ec2cf592879c336bc3d48。
- helper：6c91bb11ba0f0d88294489234713cccb88dcc55a，356 行，25,309 B。
- workflow：acf384006372ec36f6c1d704fe3402946b02071a，114 行，4,713 B。
- RUN：078c260ede6e343a9767297163c7b17fac81f57e。
- 协议：5b8c1237880f20ec9246f1efd0080bec429a4a45，82 行。
- 精确差分：0c48a731a6d1154c37dc1b8ef0dd38c0740f69a0；来源账：befba9c80c7e0efc2efac6fa64b795d422560f11。
- source：428e2a64f20735bbf05ddaa560ee40251677462e；tree：03dcc28c9ed65df522990ad613663e0672bbdc25。
- base：7ff9f589df37f749516012f453e64ed727470555。

## 实读与独立重核

完整读 helper、workflow、协议及差分；按字段核 RUN 的全部 70 项和来源账的边界。
独立正反重放 17 个 helper、7 个 workflow 文本替换，以及 RUN 的 8 个字段替换，均逐字还原原件。
16 个辅助函数正文与旧 e758 框架逐字一致；未执行这些函数。
70 项路径唯一，总 1,049,348 B；与旧70表按 path/Git/bytes/SHA256 比较为67同、3更新。
本轮正常 Git compare 再核 source 相对 base 为 ahead1、12路径、恰两Rust；不是把作者摘要当实际 compare。
正常 source 路径取回两项 Z 后像、evaluator_tests 已应用 fmt 后像及 NDU Cargo，逐原字独算身份与 RUN 相符。
未重新逐行语义审阅全部54个 NDU 源，不把70针的字节闭包等同全仓语义审计。
独立纯数据记录 bfe787e17fbb1d93757787e7251bcb6d28c5efd0 含101项通过和一次文本提取器的先前失败记录；该失败没有执行候选。
已独审的产品修复/样本含义沿 ac726e1b6996aee1c50d4954b981f66fbfc11ed7；本包不再更改该修复。

## 命令、必需叶及后处理

完整 just test --locked -p codex-hepta-ndu 无过滤；必须原命令 exit0，并在完整JUnit中唯一匹配四个必要叶且各自无失败/错误/跳过；不把必要叶门冒称另行全XML零skip门。
旧 scalarization 两叶保留，新增真实 regression increment/rate 与拒绝重复白化但保合法 converter 两叶，当前总 testcase 数仍未知。
两个新增叶已在固定 source 的实际 tests 文件重新核到；旧153项成功不外推为新源成功。
测试后要求全工作区与pins不变，再 just fix -p codex-hepta-ndu 和 just fmt --base 固定7ff。
后处理仅允许 coefficient_profile.rs 与 coefficient_profile_tests.rs；evaluator_tests 虽更新固定pin，不进入允许变化集。
完整NUL diff、存在文件的 formatter-owner 范围及 DENY_ALL/grants_any/cfg 原行门保留。
postprocessed_content_tested=false：实际后像需另审，测试前成功不覆盖后像语义。
本crate实际Cargo无业务CLI预构建需求；本门未引入codex CLI，不对未知依赖作自动补命令或重试。

## 生命周期、预算和失败范围

45分钟job、36分钟gate、2040秒共享命令窗与1200/600/120秒 test/fix/fmt 均沿原合同；short30、cleanup2、final90不变。
每次命令受剩余预算约束，独立进程组清理不明即阻止后续命令；短私有TMPDIR、真实source、工具版本和attempt1门保留。
线程数1不表示物理CPU配额；观察8GiB磁盘不等于预留；self/reaped-child RSS不能相加。
snapshot仍160路径、单件8MiB、单快照64MiB；固定70针并入实际dirty/untracked，不静默裁剪越界。
JUnit先保留完整原件再进行8MiB验收；失败原件保留不承诺硬8MiB上限，实际ZIP接收应核真实成员/展开大小。
最终日志、receipt、manifest可能受取消/磁盘/清理故障影响；always upload不是完整原件保证。
workflow为独立新RUN路径、独立concurrency且不取消既有任务；engineering SHA须不同于固定source，旧事件不改。

## 判定边界

可以交 ROOT 进行最终来源核验并决定正常单次发布；尚无新编译、测试、格式化或性能事实。
本审只做 Git 读取/纯文本与JSON身份核/新blob保全；0 AST、候选import、科学执行、H、tree/commit/ref mutation。
