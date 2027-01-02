# 指数语义反馈参数场：固定七组首次运行结果

日期：2027-01-02。真实执行后端为 HeptaRuntime ROG CPU。
本报告记录一次固定功能运行；其后仅核验已保存原件，没有重跑科学函数或测试。

## 1. 结果与执行身份

七组固定测试全部通过，controller、worker与metadata门均通过。
实际原API调用78次，53次返回、25次预期异常；观察器故障为0。
外层两次实际写文件、三次实际磁盘读回均完成。
一次读回发生在低预算reader随后拒绝之前，其I/O照常计入。

- HeptaRuntime job：1a2d6703487-2493-1ce1。
- 一次性请求键：pft-semantic-exponential-first-20270102-05110-v1。
- 发布的运行源码：[30cdad2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/30cdad2f7fa9ab9b7a4acca0804e280397192ac6/tools/parameter_field/semantic_feedback_exponential_once_v1)。
- 科学源码：[5d39098](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5d3909835183d3df271ad209c88fe82950eb1208/tools/parameter_field/semantic_feedback_exponential_v1)。
- execution freeze SHA256：2ec311cf21616eb3929e33a3858b340bafa46c8a4f9c7f264aa9f20a21a91a64。
- science freeze SHA256：564b9e5f4dc1c709b9b062225e8833db0d2b02cdc083170e4b9cdd09ed872740。
- 17文件源码胶囊：56,151 B，SHA256 5f8305eeff7d7102d168663df26f889ce206229a4f4b45a91fac1417bf77293b。

首次发布遇到研究分支已有并发提交。读取差分确认其在旧head之后新增7份层次概率实现，
root以4f637ecfd1f05ec2f159179dba1d51c7885ec564为parent追加运行源码；
没有强制覆盖这些新文件。创建但未移动到分支的16b608对象不算发布成功。

## 2. 模型与本次具体改进

该profile使用语义指数族，固定encoder输入、H和物理参数：
\[
v_j=HB_j,\quad
q_j(t,x)=\beta_j-v_j^\top x/\lambda-\sigma^2t\|v_j\|^2/(2\lambda^2),
\quad R=\sum_j\operatorname{softmax}(q)_jB_j.
\]
对应语义反馈forward drift为\(-\nu HR\)。
它与另一个Gaussian补偿driver构造是不同、分别声明的族，不能混写符号或套错训练条件。

本次采用手写有限数据、两分量、两类输出和固定候选。
时间0、x=0的两个标签权重为1与9，总权重10。
它验证的是解析区间、完整统计、实际保存候选、下降/保留验收及明确拒绝。
没有训练encoder，没有搜索候选，没有新增真实语义数据或质量实验。

实际writer文件经真实磁盘读回，再由原reader构造Field；
该读回Field作为verify_candidate的候选参数，且被返回为selected。
完整原记录核对得到：

| 实际记录 | 精确值 |
|---|---:|
| 合并参数平方变化 | \(21/262144\) |
| 全时盒域logit振幅上界 | \(1/64\) |
| NLL下降的可信下界 | \(19223/5242880\) |
| 使用 \(e^{-x}\ge1-x\) 得到的保留下界 | \(63/128\) |
| 要求的最小下降 | \(1/1000\) |
| 要求的最小保留 | \(49/100\) |

下降下界来自同parent梯度区间与二次majorizer；
本次没有额外调用log NLL来重算一个浮点“实际收益”。
它证明此固定候选在所声明目标上的正进展，不证明全训练收敛或真实语义质量改进。

## 3. 七组完整结果

| 固定组 | 内容 | 实际状态 |
|---|---|---|
| 01 | 精确语义反馈、R、Z与drift | passed |
| 02 | 非零物理时间参数化及共享梯度 | passed |
| 03 | 真实保存/读回后的候选验收与选择 | passed |
| 04 | merit、保留门拒绝及保留parent | passed |
| 05 | 零权重no-op | passed |
| 06 | profile域及工作预算拒绝 | passed |
| 07 | 严格bytes表示、一般有理beta及非法存储拒绝 | passed |

这些是7个功能组，不是7个训练任务或7份独立统计样本。
全部原异常保留类型、args、属性与traceback，没有因它们是预期拒绝就省略费用。

## 4. 原调用与磁盘计量

| API | 原调用 | 原返回 | 原抛出 |
|---|---:|---:|---:|
| field_row | 12 | 3 | 9 |
| parent_statistics | 10 | 7 | 3 |
| retention_bound | 1 | 1 | 0 |
| verify_candidate | 8 | 8 | 0 |
| write_field_bytes | 4 | 2 | 2 |
| read_field_bytes | 11 | 2 | 9 |
| exp_negative_bounds | 32 | 30 | 2 |
| 合计 | 78 | 53 | 25 |

248份完整原值capture、197条事件全部持久化，另有78条调用关系记录。
15次原抛出带有正的已捕获预算消耗。
没有显式budget的null快照不代表消耗0，仍须读完整返回/异常记录。

writer原返回的disk_readback_performed=false和stored_bytes_authenticated=false未被改动。
外层磁盘记录另外证明这次受观察的同值文件读取；
它不认证训练数据、提交作者、任意外部存储或原生执行来源。

- CALLS.json：86,492 B，SHA256 4adef54fb05fc633fa3a309dd07fe06c8fa891e6553ec495673156dc57b73159。
- CAPTURES.jsonl：492,881 B，SHA256 6a91a21ca35cdd490571e19d29b2e4a267b71947a644fe2afb2a76290bd17d27。
- EVENTS.jsonl：45,260 B，SHA256 a4cc7c84b0f58412b69e3c82d0f27e0be749fab7e6d60cd0d6926544adcffac1。
- 实际候选文件：539 B，SHA256 b77745c63b6c2e134b5280206271bf932d41f7fe3139122ac108ae884cef4d79。
- 一般有理beta存储文件：515 B，SHA256 1b29f00aa6a68bf13d9880df4b222f534fda3c74c981c079c5b5e504420d5b80。

## 5. 观察到的成本

| 口径 | 单次实际观测 |
|---|---:|
| 完整controller进程wall | 0.3444524829974398 s |
| OS回收的子进程user CPU | 0.1193 s |
| OS回收的子进程system CPU | 0.020862 s |
| OS子进程peak RSS | 29,632 KiB |
| worker写最终回执前wall | 0.142568231 s |
| worker写最终回执前CPU | 0.036254407 s |
| root原件metadata复核wall | 0.06108708499232307 s |

运行环境为Linux、Python 3.14.4、binary64 mantissa 53。
这些单次值包含Python、观察器及存储开销，不是稳定性能基准。
原API时间嵌套包含子调用，不能相加；粗计时分辨率下的0也不表示原调用免费。
原件复制、上传、下载和Git发布是另外的工作，不包含在上表controller内。

优先云资源的原请求仍未确认分配：
12:28 UTC的只读Colab回查为RECONCILIATION_REQUIRED，
Kaggle原访问返回401。本次实际使用ROG，未把CPU结果记作Colab/Kaggle/GPU运行。

## 6. 保存原件与独立读回核验

外层原始证据ZIP含54个成员：
271,320 B，SHA256 b4d3d93587a2dd24d0e60d2dca2e9e15f8a1e6e98f92e85929aa27d91ce0d6a6。
内层原运行ZIP含34成员：
106,199 B，SHA256 840a1f29b24c75c4c0b14d8fc35da7a80bc2fac959433b2de1e0f1860f69cf4e。
完整任务结果：
59,146 B，SHA256 b21f4b077bb25a5b3479d3903744e081f0131c09ed8b7ea2413074b1ca995b98。

root从ROG按固定文件版本逐块读取原ZIP，逐块及整体核对SHA，
再核对全部54成员、内层34成员、两层重复原件一致性及完整嵌入回执。
只加载冻结的metadata checker一次；科学模块导入0、科学重执行0、测试重跑0。
元数据核验通过不自称独立科学验证器。

保留的公开交付包括原任务JSON、原ZIP、root metadata checker源码和回执、
本报告以及实际candidate文件。原件与完整异常可检查，不只提供成功摘要。
原生采用仍为false，新增共识credit为0。

## 7. 下一层研究边界

已闭合的是当前有限语义场profile的首次功能运行、同值磁盘接线和完整证据保留。
完整候选生成、有限区间算法停止、真实任务的独立收益、
紧凑heat circuit实现与native PoN消费/结算仍有各自的证明和工程义务。
这些工作继续推进；本次7组通过不会替代它们。
