# 静态资源账与未执行计划

状态：SOURCE_ONLY。以下为源码计数推导与预算，不是模型实际测量；RESOURCE_COUNTS.json 保存完整字段。实际执行若获准，源码要求所有 exact counters 完全相等。

## 1. 原图工作

2 seeds × 3 arms × 32 updates = 192次训练，每次一个B4原enumerate和一个selected-root backward。另有2次shared-initial和6次final观察；每观察用同一forward对train/eval两个law评分。因此6初始化、192更新、200F、192B、208次assessor。

B4每forward：encoders4、initializer1、rates20、readouts84、actor5，共114；全计划22800。原B8的118不能沿用，encoder实际按row调用。

D=768、W=12时，每公共row的weight MAC：
DW+8W²+20(9W+1)(2W)+84(2WD)+5(9W+1)5
=169DW+8W²+(40W+25)(9W+1)=1613701。
bias additions：W+8W+20(2W)+84D+25=65125。
全forward weight MAC=200×4×1613701=1290960800，bias additions=52100000。

backward预留每次两倍对应forward Linear weight MAC：192×2×4×1613701=2478644736。这是input-gradient/weight-gradient矩阵项预算，未测量完整backward FLOPs；bias reductions、非线性、loss、softmax、autograd及内存搬运不包含在该数中。无输入梯度的层可能少于此矩阵预算。

原body参数：encoders36912、mode_embedding48、initializer1248、rates10560、readouts76800、actor550，总126118，29张量。六次输出层重标定触及460800 words。

## 2. 评分与公共输入

每split实际先算四模态误差：4×8×21×4×768=2064384 squared-error cells；208次共429391872。包含提示模态的误差，之后才mask，不能只报三模态。

四棵递归各5个内节点，valuation_nodes=4160。Jensen按5nodes×4children×4cues×8worlds计算，variance_cells=133120。cell计数不是完整FLOPs。

public_materialized_words=2457600，template_materialized_words=153600，public_template_copy_words=614400，mode_index_words=800；target_materialized_words=5111808。public-root SHA输入4930200 B另计。梯度clone、norm square、proposal和parameter commit各24214656 words；attempt200、step192。

均值STOP基线只拟合一次：24576 scalar terms、3072 mean coordinates。16worlds四模态误差49152 cells，按四cue复用；均值payload24576 B，不增加F/B/模型初始化。

## 3. 张量身份读取

参数P=126118×8=1008944 B。公共tape：
features98304+observed32+predictions2064384+path_logs672+actors800=2164192 B。

每split retained assessor tensor共265560 B，按实际对象/视图分别pin，不按底层存储去重。细目在RESOURCE_COUNTS，包含targets、误差/L/G、cohort terminal、logs/path law、四递归nodes/actions、roots及Jensen数组。

| 阶段 | 读取公式 | B |
|---|---|---:|
| training | 192×(7P+6×2164192+4×265560+6144) | 4054299648 |
| evaluation | 8×(5P+5×2164192+6×265560+6144) | 139721472 |
| updates | 192×2P | 387434496 |
| initialization | 6×2P | 12107328 |
| checkpoints | 8P | 8071552 |
| 合计 | | 4601634496 |

总量低于16GiB cap。model_hash_bytes仅指数值tensor内容核验，源/数据与public-root输入另计；JSON、RNG快照与Python工作不是零成本，也未转成完整CPU指令账。成功路径read_pinned输入881186 B，基于本包6620 B freeze与13源码；部署传输另属outer owner准入。

## 4. 内存、输出与期限

单公共prediction payload2064384 B；单split broadcast residual逻辑payload16515072 B。未实测Torch RSS/allocator或autograd峰值。计划硬帽2GiB、CPU100、Torch/BLAS单线程，外层1800s、内部绝对1680s。

普通输出按Writer单记录caps求和67467648 B，低于112MiB：

| 类别 | 最大B |
|---|---:|
| 192 training attempts | 50331648 |
| 8 evaluation attempts | 4194304 |
| 192 step records | 1572864 |
| 6 initializations | 786432 |
| 8 evaluation summaries | 262144 |
| 8 checkpoint manifests | 262144 |
| 8 weight payloads | 8071552 |
| 6 arm-complete | 393216 |
| source acceptance | 512000 |
| data admission | 512000 |
| runtime | 512000 |
| mean baseline payload | 24576 |
| mean baseline JSON | 32768 |

独立16MiB failure/finalization区还包含成功时的RUN_RESULT（至多2MiB）。失败tensor cap8MiB、state JSON1MiB、data prefix512000 B，连同final result仍低于16MiB。normal+reserve总硬帽128MiB=134217728 B。

内部finally不能保证OOM或外层硬终止之后仍写全失败件。外层必须保留原stdout/stderr/退出码及已完成前缀。扩大帽、更改布局或容差需要新freeze，不得覆盖原失败。

## 5. 实际执行边界

EXECUTION_PLAN是未派发的可审argv/环境，不调用H、建立owner或声称已部署。Root仍须独立核源、数据、环境、owner请求、摘要和结果获取合同。旧natural768许可与成功回执不直接授权本候选。此计划不称native episode总账或生产资格。
