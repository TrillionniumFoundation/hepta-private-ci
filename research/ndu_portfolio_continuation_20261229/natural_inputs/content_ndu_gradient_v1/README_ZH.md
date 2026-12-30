# 真实 HCSN 内容损失接入隐式 NDU：28-forward 固定资格

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot content-ndu-gradient-v1 --destination /tmp/content-ndu-gradient-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `content-ndu-gradient-v1` | `frozen_repo` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

## 已完成的范围

唯一科学执行已完成，原作业为 `1a2c420f58d-49c7-1b12b`，权威状态 succeeded / exit 0。使用冻结的两份真实 HCSN 模型、各四个预定训练样本和原 checkpoint 的 CPU FP64 副本；没有优化器更新、重新训练、native 求解器调用或样本选择。公共原件只读复核完成 994 项检查；随后独立的已存 Tensor 复核完成 3331 项检查。两次审计均未执行模型、反传或标量求根。以下数值和工作量保留原资格结果；独立 Tensor 审计的范围另列于末节。

资格证明的是现有完整计算图可以把内容损失经隐式 NDU 的一阶导数反传到输入投影、HCSN 主体和原 decoder。**本阶段初态仍是原来的 boundary=ready=0.5；不是新输入到初态 encoder 的执行证据。** 图像和语音是两个独立 batch，效用单位各自声明，不代表共同语义情境或已经统一的四模态质量偏好。

## 固定样本上的实际数值

| 项目 | 图像 | 语音 |
|---|---:|---:|
| 每次 forward 的真实训练样本 | 4 | 4 |
| 原参数总数 | 68,592 | 285,024 |
| 可训练标志为真的参数数 | 66,480 | 282,912 |
| 原末层 gate/out inactive 参数 | 2,112 | 2,112 |
| 此 batch 原模型平均 MSE | 0.0496109868910511 | 0.00577755150986092 |
| 声明单位下 NDU | -0.293949662808236 | -0.248079651125292 |
| 六项方向差分最大绝对误差 | 8.369519514288618e-11 | 2.348010260411226e-10 |
| 本协议下弱方向标记数 | 0 / 6 | 0 / 6 |

图像继续值为 `-.25 - MSE`；语音继续值为 `-.25 - .5 * valid-sample-MSE`。上表 MSE 从保存的逐例继续值代数反解，并非本次审阅重新解码或重新评估像素／PCM。两列 NDU 不能据数值大小比较模态质量。样本全部来自先前固定的训练来源，本阶段没有打开新 holdout 来宣称泛化。

每个模型的三个 active 参数组都得到有限且非零的梯度：

| 梯度组平方 L2 范数 | 图像 | 语音 |
|---|---:|---:|
| 输入投影 | 0.003143156570753414 | 1.092265453218756e-6 |
| HCSN 主体 | 0.0007123616449138263 | 1.022026104695917e-6 |
| Decoder | 0.0002434430769093022 | 3.474324768184797e-6 |

原四个 inactive tensor 的 .grad buffer 保持空；它们仍执行的前向运算已计费。完整 input、encoded、两层的四个状态分量、latent、reconstruction、continuation 的九类梯度记录都有限、存在且非零。语音有效样本 mask 外的输入导数和输出损失导数均精确为零。

## 独立链式核对与方向差分

每模态一次隐式反传和一次显式 alpha 加权内容反传，共比较 36 个参数 tensor；六个参数组的最大绝对差和 L2 差均为零。显式 alpha 使用固定等概率四原子分布、真实继续值和本次返回 U 计算；只读审阅再次核了均值、方差、alpha、根方程残差与保存记录的一致性。图像残差重算为 0，语音约 5.55e-17；这是本次 FP64 诊断，不替代向外取整的严格根误差定理。

每模态对输入投影、主体、decoder 各一条预定方向，在 `2^-10` 和 `2^-12` 两个步长执行完整模型正负差分，保留全部 24 个扰动 forward。原门为 `2e-8 + 2e-4 * max(|AD|, |FD|)`，另明确标记低于 `1e-7` 的弱方向；本次没有此标记。12 项差分均满足原门，没有改变方向、seed、样本或容差。

每模型最终做一次恢复后的完整 forward。原权重、requires_grad 标志、输入和全局 RNG 恢复门全部通过；恢复后的 U、继续值、重建、编码、latent 和状态与基线按原资格程序逐位相等。994项公共审阅没有反序列化私有张量；后继3331项独立审计读取既有Tensor核验了恢复与差分，仍没有重新执行模型或反传。

## 工作量、资源与取证

两个模型共 28 次完整 forward，476 条真实 hook 记录。只读按每个完整 stage 重新汇总，得到：

- 69,357,568 dense forward MAC；
- 10,304 block events；
- 2,186,240 字节已返回 FP64 重建 tensor；
- stem 28 次、decoder 28 次，共 56 个神经根入口；
- 28 次隐式标量 forward、2 次隐式 backward、2 次显式内容链式 backward；
- 2,240 次已声明二分迭代，0 native、0 optimizer step。

dense MAC 不含非线性、扫描、反传、标量算子、调度与 I/O；不能把未计入的工作写成零。82 条 fsync 部分记录的序号、计量单调性、差分对及最终计数均与最终报告一致。

本次实际使用 ROG：科学记录耗时 0.963214893 s；监督器科学区间 1.225440200 s；driver 至监督完成 1.272149143 s；完整运输 2.074130904 s。这些是不同层级的测量，不用状态查询跨度替代进程墙钟。实际 affinity 为一个 CPU，Torch threads=1 / interop=1，逐进程 AS 为 16 GiB。外层请求 H MemoryMax 2 GiB；此回执没有建立整个进程树的实际 2 GiB 限制，因此没有作该声称。原内部 180 s、科学整树 240 s、外 H 600 s 合同保持。

科学树已经 ECHILD 静止才进行归档。56 个原公开 ZIP 成员、31 个来源包项、14 个科学文件、8 个私有输入及六份原标量资格前置身份均相符；公开回读目录另有三份安全 sidecar。9 个 ZIP 合计 16,204,660 B，各自小于 4 MiB，另有一个 artifact manifest，共 10 件用户产物。38 份真实私有 tensor 和 8 份输入原件均留在私有包中。审阅重新核了 ZIP 整包 SHA、中央目录及其与公开身份清单的一致性；原逐成员 CRC 和字节核验由 runtime 的实际收集回执保存，没有把它冒称为再次反序列化验证。

前置元信息显示器第一次误把 archives 字典当成列表，产生只读 AttributeError；原作业 `1a2c428a7fd-49c7-1b1f2` 保留，随后按真实 schema 读取。这个错误不属于模型失败，没有触发科学重跑或修改原件。

## 仍然开放的研究问题

本阶段没有训练新的初态 encoder，没有验证长序列初态影响的可分辨性，也没有完整训练梯度误差界。已封存的新 initial-state adapter 与本结果隔离，后继资格会单独记录弱或零初态影响。

此前图像分支的计算时间劣势、语音重建输给静音／均值基线、视频 MLP 的更低误差与更快执行等结果继续保留。本次局部梯度连接通过不推翻它们，不支持新的质量优势、共同语义效用或全模态训练已闭合的结论。

## 3331 项独立已存 Tensor 审计

原始报告完整保留在 `tensor_review/actual/results/REVIEW.json`，摘要为 `tensor_review/actual/REVIEW_SUMMARY.json`。只读审计作业 `1a2c43cc908-49c7-1b3ef` 核对91项固定原件、38份私有Tensor、每模态14份输出、原检查点恢复、六条固定方向、AD/CHAIN逐Tensor与组差、12个FD以及既有标量方程。3331条记录全部通过；新model/implicit-root/backward/update均为0。它是既有证据的独立算术检查，不能称为独立神经重放或额外训练实验，也不能把两审计条数相加当作独立实验样本数。

该审计重算最大方程残差约5.55e-17（image）、1.11e-16（speech）；与前述公共JSON审计的最后位差异来自不同已存表示/浮点求值，均是诊断，未扩大为严格实数误差证明。审计自己的实际cgroup为2GiB，但这不能回推原28-forward作业的aggregate限制。

审计wrapper的preexec环境字段原值为null：取值发生在execve应用明确env映射之前。原字段保留；`ENVIRONMENT_REPORTING_NOTE.json`单独说明源码中的OMP/BLAS线程设置及读者显式Torch1/interop1设置。没有为修正文档再次执行审计。

## 数据来源与预先选择

准备回执位于 `prepare/PREPARE_RECEIPT.json`。Fashion-MNIST固定MIT来源子集，选train行0/1/2/3，对应官方训练索引31757、9225、47149、11167。FSDD固定CC-BY-SA-4.0子集，选train行0/64/128/192，对应4_george_13、4_jackson_3、2_lucas_14、5_nicolas_27；有效PCM长度3942、3249、3629、3028，本四行未丢弃有效尾部。原source commit/blob/子集SHA/样本行身份完整保留；公开标签和行身份没有作为decoder输入。

两个模型沿原validation选择step100（image seed2953、speech seed2963）。本批均为训练数据，只支持局部图/一阶资格。准备器仅解包预声明train成员，没有读取新的holdout，不改语音原整体重建负结果，也不把四类标签构成语义配对。

## 路由、源码修订与目录映射

本轮先记录六账户只读观察，再进行tomas正式环境准入计划；计划返回NO_READY_ACCOUNT/ACCOUNT_OR_REQUEST_BUSY，没有分配或云模型执行，也没有观测到该请求的云Torch版本。经ROG实际环境预检，沿已批准原科学源完成唯一执行。`routing/`保留正式失败、实际ROG环境、范围说明和installed私有profile合同；没有借用旧任务的busy记录。

原V1源码审查发现协议承诺的每组max/L2梯度差未被摘要输出；V2只补齐该摘要，没有改变模型、方向、步长、训练数据或原私有AD/CHAIN。`source_history/`保留V1、此前方向构造取证修订及对应差异；`reviews/`保留独立V1/V2源码审查和根审。所有改动发生在唯一科学执行之前，没有伪造一轮科学失败。

本目录按原字节作紧凑归档：

- `frozen_repo/`：原包31项源与前置JSON各一份，包括14项科学文件、运输实现、原标量资格。
- `actual_rog_v1/`：其余原公开成员和3份安全sidecar。原56个公开ZIP成员全部保留，借助 `PUBLIC_ARTIFACT_MAP_V1.json`逐一映射到以上两个目录。
- `public_review/`：994项只读审计源码、完整记录和原始说明。
- `tensor_review/`：3331项只读审计源码、资源/作用域、完整原件、根审和报告澄清。
- `prepare/`、`routing/`、`transport_provenance/`：原准备、准入失败、实际环境与包装构造证据。
- `RETAINED_ARTIFACT_IDENTITIES_V1.json`：原9 ZIP、opaque source/packet及私有输入manifest的身份。ZIP、像素、PCM、权重、Tensor原件及输入manifest本体不进入Git。
- `PUBLICATION_MANIFEST_V2.json`：逐文件SHA、Git blob、原路径、快照路径和小于500新手写行的逻辑提交分组。

可复现科学入口为 `frozen_repo/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1/qualify_content.py`；原资源约束、逐项身份和私有输入仍是入口条件。仓内保存实现、协议和完整实际证据，不把缺少私有检查点的数据访问当作已解决。Opaque运输包仅留身份；其公开构件、生成器与原RUN足以审计实际流程，无须再复制一套压缩源码。

本次归档没有重新执行科学、模型、反传、求根或Tensor值审计，也没有改变任何原结果。初态编码、共同语义上下文、训练效用标定和新质量验证仍须各自有独立证据。

出版准备本身保留一次失败：首版凭证字段检查把准备回执的公开授权说明误识别为凭证；当时尚未写snapshot，也没有模型、Git或私有payload写出。V2只识别这条逐字公开说明为审计文字，其他凭证字段仍拒绝。V1脚本、配置、README、原stderr、权威exit1及精确修订保存在`publication_history/`，原科学与两次审计没有重跑。
