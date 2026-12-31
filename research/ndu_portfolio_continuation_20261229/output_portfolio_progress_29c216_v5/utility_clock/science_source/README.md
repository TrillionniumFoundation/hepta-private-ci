# Objective-clock semantics reference v1

独立的14例精确算术参考与16个完整变异；不修改Q4、旧八图、旧失败或任何模型。

## 实现

- exact_math.py：Fraction、Q96根、严格有限rank图、实际费用时序及补偿。
- construct_cases.py：登记14例的构造与两层风险溢价记录。
- verify_saved.py：独立原始pairwise方差、端点平方、完整图/路径/费用/变异关系；无构根与producer import。
- run_reference.py：逐例构造、独立核验、完整JSONL前缀保存。
- read_saved.py：fresh独立进程，完整读取producer原件并复核；不重跑构造。
- capture.py：小型本地资源、source前后、root review与不可退款写帽。

完整证明和边界见PROOF_ZH.md；固定输入和16个修改路径分别在FIXED_INPUTS.json和MUTATIONS.json。
INPUT_CONTRACT.json逐项列固定scope、输入pin、完整case与拒绝清单；原父阶段草案也保留，
但其中未来13参数点/encoder/训练的范围不属于这次算术参考。

## 运行状态

本源码未运行。SOURCE_MANIFEST、root templates与normal模板保持actual=null/approved=false。
只有root完整审阅并创建真实批准review后才可运行。生成阶段成功不替代fresh saved和root外部生命周期准入。
源码包携带父理论原文；本包风险算子是登记正支持的小核，不是任意支持集优化器。

## 原件

producer必须完整保留SOURCE_BEFORE/AFTER、root review、原MF、两份原输入、
14行CASES、16行NEGATIVES、RESULT、INDEX、RECEIPT。每个negative都包含完整变异case而非只有pin。
保存reader绑定root明确给定的producer INDEX/RECEIPT SHA，并重读全部producer文件/目录前后。
source原始正文由本完整source ZIP保全；actual目录保存全source pins/tokens，不重复复制每份源码。

构造阶段不使用float。只有资源计时使用平台时钟；数学全是规范Fraction/整数。
正例中的beta>0两层风险恰有理，另一个非平方单行专门验证Q96 outward区间。
非精确风险孩子的再嵌套不在本小合同内，明确拒绝，绝不取中点冒充。

## 正式本地入口

交付目录的FORMAL_NORMAL_TEMPLATES.json给source/out/review/日志的独立位置。
先填真正review SHA到argv，再用shlex.join生成完整shell；不要直接替换已加引号的占位串。
source复制与AST可作元数据准备，运行两入口都属于需要root明确审批的首次实际。
producer和fresh reader须使用同一份已完整复制的source目录；在两者之间不改源码或文件元数据。
reader review只有在producer真实exit0、完整日志和所有文件已核后才填实际INDEX/RECEIPT pin。
root必须另保留reader自己的外部请求、终态和完整日志。

不含installer、远程平台调用、任意runtime接管或Git操作。
