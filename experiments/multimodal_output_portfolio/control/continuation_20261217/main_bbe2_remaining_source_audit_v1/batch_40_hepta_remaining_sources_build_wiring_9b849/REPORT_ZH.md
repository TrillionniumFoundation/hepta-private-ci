# Batch 40：剩余 Hepta 源码与构建消费者

**50 件、263917 B、7179 行已完成全文静态语义审阅。** 固定源码基准为 `9b849ab60cb26677831b3fcac409317093e9585e`，没有执行项目、测试、H、模型或研究运算，没有改动 ref。

ROOT 最新已正式接受到 B35：固定树 1743 路径、DD25 快照 1745 路径。B36–B39 仍为待 ROOT 接收的已冻结候选。本批将固定候选并集从 1943 增到 1993；**DD25 候选也为 1993，不是 1995**。两个旧版 prompt 测试本次才进入固定树覆盖，但它们的 DD25 新版已在先前四文件 delta 正式覆盖；旧 blob 不能再次迁移计数。相对 B35，250 个待接受固定路径只有 248 个可同 blob 迁移。

## 实质结论

1. intelligence 默认依赖 NDU/neuron/learning/objective 等，是真实构建连接；runtime 对 intelligence/ledger 只有 dev 依赖。构建图不能替代实际数值 head、梯度、checkpoint 或 loader 的运行证据。
2. 多个 unit test 使用明确的 qualification/test-lib 替换；agentd 的认知写资格库/bin 也独立于默认产品库。测试中的 fixture 写入不算产品训练完成。
3. 旧版 prompt 测试核对 payload 到 context attachment，并要求独立 provider evidence；组合是手工 HeuristicNoCertificate fixture，没有全局最优证书。
4. Synapse shell 是全 3140 行的真实服务资格驱动，绑定 Mac/Homebrew/Xcode/固定 SSD、source 和 OCI image。它不执行 encoder 或 NDU。此次只读源码，不能把其内置 PASS、test-only acceptance 或当前没有执行的 driver 写成实测通过。

完整逐文件结论与行范围见 `SOURCE_READ_NOTES.json`；生产/测试连接表见 `TRAINING_CONSUMER_CHAIN_ZH.md`。

## F40-01：普通早期目录清理

`run-hermetic-synapse.sh` 创建 fixture root 后，要经过目录权限/ledger/hash/static-scan 等 setup，原 EXIT/INT/TERM trap 才安装。另一 `formal_e2e.zsh` 先连续创建五个临时目录，再安装 cleanup。只从脚本自身控制流看，普通早期失败不能保证回收此前已拥有的目录。

已准备两份最小完整 postimage 与逐 hunk patch：前移已有清理，初始化可空拥有状态，早期登记 trap，保留原错误状态；删除范围仍只在原固定前缀内。完整权限、source/owner/fence、签名和预算检查不变。提案未应用、未运行语法或回归测试；外层 wrapper 是否额外回收不能由本脚本证明，不声称已观察到泄漏。真实 Mac 环境前提、原命令和普通回归需求见 `MINIMAL_FIX_REVIEW_ZH.md`/`GATE_PLAN.json`。

Proxy 的正常 signal 收敛与 unexpected-exception 返回70路径分开记录为 F40-O01；父 shell 还承担容器/进程清理，本批不据此仓促推出端到端资源遗留，也没有扩大修复为网络流程重构。

## 完整阅读与环境恢复

runtime reset 前，6 个文件/33 段已经以 Git `d6bc8298214429a6221265497df9a11c2f78eaeb` 正常冻结。原 r034/r035 报告为已显示完整但未冻结完整ledger；r036/r037 报告显示截断，信用为零。丢失的原工具回执没有重建为伪原件。

恢复后，以新身份 b40v2r001–004 对这四个精确范围完整重读，其余段继续原计划。最终唯一计覆盖的 canonical ledger 是 89 个完整段：33 个已冻结旧段 + 56 个新段，逐文件严格从1到EOF且不重叠。历史四段单列，当前信用零；runtime替换时提出但没有可见结果的 r090/r091 不当成成功事件。原 history 文字中的 pending 疑问已在单独澄清记录给出实际字段；原冻结文件未覆盖。

所有源码/文档由正常 immutable Git fetch/create/full-fetch 保全；本作者此阶段没有完成本地 Library materialization，`local_exact=false`。计划路径不是已存在本地文件。

## 覆盖和限制

本批分类：34 构建配置、2 普通实现、5 测试、2 示例、7 条待原 classifier 的 fuzz/fixture/test-shell 源。此前17条加本批7条，共24条类别未决；它们的完整路径覆盖均已明确，精确路径并集不受影响。剩余固定全仓为10643个未覆盖路径，其中 Hepta目录206个；不能把剩余类别的部分计数当成精确分类清零。

DD25 是固定快照，不是 ROOT 后来观察到的 main7e606。后者四个 terminal-capture 测试改动需要单独逐字 delta/coverage 迁移；本批没有自动迁移。全仓审计尚未完成，也没有宣称所有研究/产品 blocker 已闭合。

## 后续

`NEXT_SCOPE_PLAN.json` 已固定下一50条未读路径、370990 B，侧重 HCSN 普通计算、planner、记录消费者与执行/冷加载合同。它们目前零语义覆盖。ROOT 可独立接收本批并审定两份普通修复的真实运行门；作者继续下一范围，不通过定时任务或无意义长实验替代审阅。
