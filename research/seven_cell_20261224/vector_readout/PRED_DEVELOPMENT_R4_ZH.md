# PRED R4：资格结果之后修订的 466 窗开发性小样本比较

日期：2026-12-25。本协议编写时 R3 的真实单次资格已失败，R4 尚未真实执行。
R3 原件和原 14 个冻结文件保持，R4 使用新驱动及新空输出目录；结果不能追记成 R3 通过。

## 1. 已知事实与唯一科学准入变更

R3 官方 ZIP 的 SHA256 为
`b99aeabcbd6cc86f642da3a79d90883425798f58abd3b3302da2fa19dda73768`。
原 48,204 行规范化为 40,575 行，合并 7,629 个重复行，有 2,588 个时间缺口。
严格连续共同窗口为 fit 466、selection 426、final 1,866；final 有 85 个非空 ISO 周。
R3 的 fit 最小 512 未满足，因此已在拟合前停止；fit、selection 评分、final 评分均未发生。
R3 的资格失败不是模型负结果，亦不能因本修订而抹去。

R4 **唯一科学准入变更为开发性 fit 最小数从 512 改为 400**。
466 是已观察到的固定事实，不是新增可调超参数。selection≥256、final≥512、final≥12 周不变。
真实运行必须精确重现上述三段计数、行数、重复行数、缺口数及全部原 85 周列表；任何差异停止。
这是条件于已知资格结果而修改的方案，不称原始数据访问前预注册，也不授予项目级未见独立确认身份。
源码与本协议审阅、发布后方可授权一次真实运行；此前只可执行人工 fixture。

## 2. 科学计算完全复用 R3

`experiment_metro_r4.py` 直接调用冻结的 `experiment_metro_r3.scientific_run`，不复制科学循环，不 monkey patch。
原解析、`windows`、`iso_week`、存储、signed adapter 等 helper 继续由原模块提供。
新的 bootstrap 只负责来源复用、父记录核验、新资格门和结果用途标注。

以下设置全部保持 [R3](PRED_DEVELOPMENT_R3_ZH.md) / [R2](NEXT_PRED_PROTOCOL_ZH.md) 原字节和语义：

- 原 naive CST 时钟、重复归并、冲突剔除、缺口不插值；全局 `167+6k`、完整 174 行窗口。
- 40/20/40 时间划分；selection/final 各 purge 174 行；不跨段借历史或目标。
- S×N×P 八拟合、C 成对处理共 16 条件和四基线，维数、24/168 历史与状态更新时点不变。
- fit-only 统计、N1 原 24 小时半衰期、预测后 EMA、每段和缺口重置；目标不裁剪。
- λ=1、bias 不惩罚、源单位损失权重、一次闭式拟合、不在 selection 后重拟合。
- Q24/输入±1/系数±8/signed affine、全部原 oracle、前缀不变性和四个新进程恢复检查。
- selection 规则、同分顺序、全部条件保留、两 horizon、主效应/交互/周配对与成本范围不变。
- 先保存并哈希模型、选择、索引、全部预测和检查，再独占创建原 `FINAL_SCORE_ONCE.json`，仅评分一次。

若任一臂越界、oracle/恢复失败或其它原资格失败，保留失败并停止，不删臂、缩短窗口或放宽其它数值门。
R4 不改变原预算、基准重复数、执行时序或实际采用规则；选择基线时新增 head 能力增量仍为零。

## 3. 真实来源只读复用与父源冻结

真实 R4 不调用下载函数。`--archive` 必须是保存的 R3 官方 ZIP，摘要严格等于上面的固定值。
`--r3-results` 提供原 `run.json`、`source_access.json`、`qualification.json`、`canonicalization.json`。
驱动验证原 run 为 `data_eligibility_failed`，fit/selection/final 均 false，原来源及源清单身份匹配，
且无 `fit.json`、`selection.json`、`predictions.npz`、final marker 或 final 结果。
原官方 URL、首次下载时间和来源内容完整保留在 R4 的嵌套 `original_r3_source_access`；不生成第二次下载身份。
重新解析同一 ZIP 后，规范化元数据须逐项等于父记录，重新计算的 R3 资格也须完全等于原记录。

原源清单 `results/metro_r3_source_freeze.json` SHA256 固定为
`4d478a44f1546abff5f0c9cd476b03dcaebaec5f4c34b4770f9224d31a84f422`。
R4 清单必须恰好绑定其原 14 成员、该原清单本身、额外 `build.py`、本协议及新 R4 driver，共 18 个文件。
14 个原 SHA 不得替换；R2 原摘要也再次独立检查。`build_signed.py` 与原 HIA 已在 14 项内。
运行方以 `--expected-manifest-sha256` 固定 R4 清单，并记录发布提交、环境、实际构建 receipt 与镜像 SHA。
父记录四份小 JSON 的原字节摘要写入新 run；原父记录和 ZIP 均不写入、不覆盖。
真实父记录四个摘要也在 R4 清单与驱动中固定，实际读取须逐字节匹配；规范化内容摘要为
`498d2e4f391b5fc406f20e899cfaf2f55845f0d0f5e8a9dcd334fe2a46e02368`。

新输出目录必须不存在，并与整个 R3 结果树分离；程序拒绝复用父目录、其子目录或其祖先。
运行须在新 Python 进程中开始，沿用父模块原 I/O 计时器，不清零或替换父函数/科学全局。
R4 的 `run.json` 明确 `conditional_on_r3_qualification_revision=true`、`independent_project_unseen_confirmation=false`，
并分别记录 R3 的三个 false 与 R4 实际进度，避免把两轮混为同一成功实验。

## 4. 合成验证与解释边界

本地验证只用人工 CSV/ZIP：先由原 R3 驱动产生拟合前的资格失败，再由新 R4 bootstrap 复用该人工档案。
合成 fixture 包含 fit 落在 [400,512) 的情况，检查共享完整 16 条件/四基线、恢复、final 冻结与重复输出拒绝。
另检查不足 400 的输入停止于拟合前、父记录/ZIP/计数不匹配不能到达科学入口，原 R3 文件及结果不变。
`--synthetic-fixture` 只接受原父记录同样标为 synthetic 的资料，并拒绝把已知官方档案标成 synthetic。
真实数据的固定计数门仅对真实运行生效；合成结果不得计作 Metro 品质或真实 R4 成功。

真实执行继续优先使用 HeptaRuntime 的 Colab/Kaggle，沿用 R3 已说明的隔离 CPU 退路和资源边界。
本协议是较小 fit 样本下的限定开发比较，降低准入数量没有改善统计辨识能力。
全部既有曝光历史与资格后修改必须随结果披露；正结果不证明独立域泛化、在线改权、七 owner 接线或 RSI。
