# 受约束 fresh online 的独立准入与封存评分

## 范围与预声明

本实现对应 `constrained_online_v1`，不修改已冻结的自由生成 online scorer。
固定比较 `ndu/uncertainty10/eta_1_256`、`always_initial/raw`、
`always_refine/raw`。每个输入、每项策略都真正重新生成 initial；精修只在该策略的
initial 已回收、控制决策已持久化后执行。控制器的 λ 来自既有 train/calibration
拟合，在线阶段不重新选择权重、特征、风险系数或策略。

32 个固定测试输入来自四位参与者，每人八条。生成器只能接触损坏输入；本文代码
定义在读取任何真实 sealed target 之前。拟合、选择和在线执行程序不接收该评分标签。
`ONLINE_REPORTING_PLAN.json` 是额外的只读报告定义，原有四参与者协议与
`cluster_summary.py` 保持原字节不变。

## 在唯一标签读取之前完成的检查

1. 原件清单只允许 17 项固定原件和有界 gzip 分片，逐文件验证大小和 SHA。
2. 对五项绑定后 bundle 文件、预声明 source catalog、11 个实际依赖模块，以及
   cloud AST 中的原始 JSON、模块文本、runner 文本和身份逐项核对。
   最终 PLAN 只允许补入已声明的 gate、marker、输入和源码身份。
3. 输入逐字节对应已锁定的 participant-disjoint 选样。gate 必须是预声明的
   uncertainty10 主策略、十维有限权重、严格相等时停止，并绑定完整 critic 的 SHA
   与 36 候选、12 选择族的 pre-test marker。
4. 验证原始 pinned tokenizer 字节、精确 NFC 配置及 ASCII 固定点回执，独立重建
   全部 85,170 项合格字节 token，要求 94 个单字节覆盖。验证真实 backend 与
   CPU generation-configuration 回执。泛用 Unicode 拼接不在此合同内。
5. 按 slot 和 action 恢复每个完整 gzip 记录，校验每片、总 gzip、decoded 原字节；
   独立重放全部 token 的字节位置、已知字符、孔位字符、末尾 EOS 和完整有限 score
   支持集。用冻结 binary64 公式重算保留的 normalized-score 统计。不能以清洗或
   known-character 投影替换 raw。所谓统计量只是一组可观测 score 的确定函数。
6. 每个 slot 都要有自己新生成的 initial。用同一标准库推理模块重新计算 choice，
   不读取 refinement 的质量或任何目标。对已精修分支核对先前 raw prompt，严格匹配
   durable decision ticket。历史 prefix 使用最终 DECISIONS 中相应前缀并设置
   `complete=false` 重建，不能错误地拿最终完整文件代替早先的 prefix。
7. 96 个 slot 按固定轮转完整覆盖。128–160 个实际 call、attempt、记录和所选分支
   必须一一对应，未知物理完成数为零。未执行的奇数 ordinal 正常缺席；没有实际
   观测的 refinement 不进入对照数据。

原件哈希绑定字节身份，不声称对运行主体作了独立身份认证。Provider collect、
八个原始 tar 与 release 回执由单独的 runtime 回收层验证；本 scorer 消费其已经
逐成员恢复的原件，不把本地语义准入冒充一次新的云端执行。

## 费用和报告语义

每条策略的 `actual_cost` 包含它新生成的 initial 和实际执行的 refinement。
这与同一 192-call 轨迹上的离线 prefix replay 有不同的物理费用语义。
共享模型下载、预检和加载不按策略任意均摊，整个运行 wall 和 policy 区间之外的
wall 单独保留。CUDA event span 包含相应区间的主机空隙，不解释成纯活跃核时间。

generation wall 已含 score reduction 和 whole-output validation，这两个字段仅是
内含诊断。output persistence 从构造完成的 raw row 之后开始，包含已知输出 checkpoint、
gzip、归档刷新和 index 写入。policy interval 包含初次生成、决策持久化及可选精修，
在自身最终 policy receipt 写入之前采样。不能将这些重叠区间盲目相加当作总耗时。
准入检查 call、persistence、control 的被包容关系以及所有 policy 区间不超过全程 wall。

评分保留三个策略在 η=0、1/256、1/64 下的全部全局 CE、每位参与者八条的质量与
费用汇总，以及四个 cluster 等权摘要。四位参与者的 CE 算术平均与全体 32 条 pooled
CE 分别报告。固定主策略对两个比较策略的质量、调用费用和诊断时间差分别按参与者
保留，再给等权平均；三个 same-seed 策略对的 initial raw、token IDs 和最终 raw
相等次数同时在全体与每位参与者层面保留。

不进行赢家选择、bootstrap、显著性检验或总体置信界。32 行不被视为 32 个独立总体
单位。这些是固定 cohort 的描述结果，既不证明全模态语义对齐，也不证明 foundation
模型已经训练成功。质量为既定 ASCII 文本指标，费用是实际 token 与观测时间。

## 入口与失败记账

在所有要求的输出、权重和决策冻结，并得到主流程开启 sealed scoring 的指令后：

```bash
python -B -m constrained_controller.score_online \
  --artifacts ORIGINALS_DIR --bundle FROZEN_ONLINE_BUNDLE \
  --selection-manifest SELECTION_MANIFEST.json \
  --targets TARGETS_sealed_test.json --out NEW_SCORE_DIRECTORY
```

必须使用新目录。`ADMISSION_PASSED.json` 在首次标签读取之前持久保存完整准入、
源码与输入身份。成功输出 `ONLINE_SCORES.json` 和 `FOUR_CLUSTER_SUMMARY.json`。
失败产生 `SCORING_FAILURE.json`：在读取 API 前失败记 `attempted=false/read=false`；
进入读取后但未成功返回验证结果时记 `attempted=true/read=null`，不能声称未读取。
已成功完成的标签读取记 `read=true`；如部分结果已写出，也明确记录，不覆盖失败历史。

本地验证仅使用人工调用、人工时钟、人工 backend/CPU 回执和人工标签。真实的 pinned
公开 tokenizer 原字节用于检验独立重建和传输身份；测试不调用模型、安装运行库或
读取真实评分标签。人工回执能够通过 schema 准入并不替代实际 backend 检验。真实
online 原件仍需重新通过整个流程，之后才允许产生科学评分结果。
