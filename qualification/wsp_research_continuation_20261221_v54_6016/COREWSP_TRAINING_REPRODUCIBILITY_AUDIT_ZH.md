# CoreWSP 三公开 fixture：训练基线的一手可复现性审计

状态：仅论文、发布代码及输入来源静审；没有导入目标模块，没有初始化网络、构建模型、运行梯度、forward 或 AUC。本文不宣布论文梯度基线已复现。

## 1. 固定一手来源

论文：[arXiv:2612.01168v1](https://arxiv.org/html/2612.01168v1)，重点 §4 Controls in CoreWSP's architecture。官方仓库 [CORE-COgnitive-softwaRE-Labs/corewsp](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp) 本次正常 GET 的 main 固定为 996acb066e45753a0e597afefd0709a8b194ee98；完整递归树 142 项、truncated=false 已保存。以下文件均从这个 commit 取回，核对 Git blob 身份及完整 SHA256，来源记录在 primary_sources/，不以搜索摘要代替原代码。

README.md、docs/reproducibility.md、experiments/README.md、src/corewsp/reproduce.py、tools/export_paper_results.py、configs/paper.yaml、requirements-lock.txt。

repo 的 README 与 reproducibility 文件明确区分公开程序的重执行、表格汇总与尚未移植的次级研究。这里“缺失”只指此固定公开 release，不推断作者没有私有实现。

## 2. 论文合同与实际可核实现

| 项目 | 论文文字 | 此 release 能核验什么 | 当前结论 |
|---|---|---|---|
| 架构与预处理 | 固定所选网络的预处理和层宽，再改变权重获得方式 | network.py 定义 pre 和 ReLU 层；三个 program.py 与五折 evaluator 可直接读 | 结构与数据边界可复现 |
| scratch 优化器 | Adam，学习率 0.001，最多 20000 steps | 未发布该控制的训练入口 | 不能据此声称复现相同训练循环 |
| 初值与重复 | default initialization，三个 seeds | 没有初始化框架、版本及具体 seed 的训练源 | 可另行固定明确补充初值，但不称相同 default |
| 停止及重训 | development fold 0 早停，再用全部 development 重训 | 未给出可执行早停/重训实现 | patience、metric、评估频率、min_delta、best-step 到重训的规则未在所审来源确定 |
| 稠密/稀疏 | 全连接与原非零连接 mask 两条控制 | 正文报告两条；当前 repo 没有二者 trainer | 本方案先固定 dense，增加 mask 必须另计臂和预算 |
| 三 seed 汇总 | 三次训练 | export_paper_results.py:load_extras 只接受三个 variant=scratch 的 test_auc，并计算平均 | mean-of-three 可核；不是选最佳 seed，也不是平均预测后重算 AUC |
| 数值精度 | further-training 段落明确 float64 | 该句属于另外的 100-step 探针 | 不能自动当作 scratch 控制原精度 |
| 后续微调 | 独立的 100-step 双学习率探针 | 该次级研究也未移植 | 不与 scratch baseline 混为同一实验 |
| 表格复现 | 主表指标 | reproduce.py 从 paper_results.csv 读数；可选重评分的是锁定 CoreWSP 模型 | 表格数字重算不等于重新训练 gradient baseline |
| 梯度数据出处 | 作者分析结果 | export 从外部 analysis/grad_train/*.json 取 scratch AUC；它不是 release trainer | 结果出处有记录，训练过程仍不可独立重建 |

其他未在所审 primary 来源确定的细节：batch/sampling、BCE 是否带权、Adam beta/epsilon/weight decay、标准化拟合范围与常数列处理，以及标准化如何进入保存后的 pre/first-layer 参数。不得用常见默认值填空后称作作者实际实现。

## 3. 三 fixture 的可比性

固定数据为 churn_split4（3333 行）、credit-g_split4（667 行）、blood-transfusion-service-center_split4（499 行），均为既有五 development folds。程序和数据已公开且已曝光。新结果只能称 development 诊断，不能称新 test/OOS 或 30 任务论文总体复现。

原程序按训练折计算类别统计、阈值与预处理参数。新对照必须使用该折程序输出；不能用 full-development 模型的 pre 做五折控制。原 program 的结构和某些 literal 曾由能看全部 development 的 agent 选择，这个历史选择暴露无法在此次折分消除，两臂共同继承。

官方 evaluator 每任务五次 train-fold build/held-out forward，再一次 full-development build。AUC 的五折平均与 pooled OOF 必须分别保留。三个完整 development 模型不能偷换任一训练折模型。

## 4. 成本四层

1. 已完成 program 的 Agent 构造，包括探索、LLM、候选轮次与选择。本次不重做，实际逐任务历史成本没有回执则 unknown，不写 0。
2. 给定 program 的统计和构建。run_build 实际费用包含监督统计、pre 与公式写权重，不能叫“无需计算”。
3. 给定结构和 pre 的梯度权重获得。标准化、初始化、所有 forward/backward、Adam、导出及三个 seed 全计费。
4. 评价与保全。preprocess/forward/AUC、完整字段核对、存储读回与日志另记。

官方 export 给 gradient 行引用 locked 模型的 inference-time 记录。这不能提供新的训练时间，也不能恢复完整 LLM 构造成本。只有本次重新计时阶段才能写成本次实测。

## 5. 补充控制定位

后续方法明确固定新的初始化、标准化与 1000-step 停止合同。同 source/folds、同逐折 pre 和层宽；三 seed 全报告，不择优。它是补充控制，不是缺失 trainer 的“精确复现”。

资源匹配范围是给定锁定 program/结构、同实际环境和相同冷阶段 CPU 上限的构造/训练控制。不能称 LLM 端到端生成与 Adam 端到端训练等总成本，因为当前没有新 LLM 构造臂。

## 6. 准备过程

仅获取/保存文字和核对字节。一次把多份工具响应拼入 shell 参数的保存被 exec-server 以 Argument list too long 拒绝，未建立进程；随后按文件分别保存原 source。它不是目标执行失败。另一个长文稿写入在消息边界 aborted before dispatch，无写入、无科学。没有打开 Fresh6。
