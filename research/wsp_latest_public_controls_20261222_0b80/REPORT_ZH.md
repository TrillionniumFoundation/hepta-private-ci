# 新增公开对照：重新发现、保护泛化与跨模型编辑

观察日：2026-12-22。固定公开仓库后，完成一次保存标量复核；没有重新运行这些作者的大模型或原始矩阵实验。

## 1. 现成编辑重放与重新发现必须分开

OpenWSP 固定在 `8d09276736034f6874bb40e7019247c9541a5551`。其 GPT 编辑过程最终 MATH-500 摘要为 258/2,000，即12.9%；作者发布编辑的本地校准为253/500，即50.6%。每题分别采样4次和1次，不能直接当相同样本量的配对比较。前者有1,685个达到长度上限；只看正常结束样本的251/315会把总体表现描述得过好。读取的两份原JSON都保存，不重放缺少的逐题轨迹。

[live原摘要](https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/live-runs/codex-20261103/math500/summary.json)；[现成编辑校准](https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/results/calibration_p50c/summary.json)。

对Hepta的判断：本轮SCAN成功重放一段已发现程序，是实际能力证据；它不能代替“新Agent在未知checkpoint上自行发现同等编辑”的实验。Planner、最终程序和评价器应分别记录查询、成本、失败与数据曝光。正常结束条件不能作为剔除失败轨迹的理由。

## 2. 保护约束在拟合输入上成立，仍可能不能迁移

Weight Space Lab固定在 `434b79df88bc7ca8268cb449974699f63b4858f5`。从公开平方范数重算两模型、各六臂，先求和再开方；接受门直接比较精确十进制有理数的平方比，避免显示舍入决定通过与否。

| 模型 | candidate拟合偏差 | reserved偏差 | uniform90%偏差 | candidate独立probe残差 |
|---|---:|---:|---:|---:|
| Qwen3.5-4B | 1.6462% | 152.6219% | 10.0901% | 90.1066% |
| SmolLM2-360M | 2.9858% | 334.4058% | 10.4397% | 92.1631% |

两者均失败于reserved总偏差、最坏身份、probe残差和uniform对照四门。此处是层输出改变量，未生成答案；reserved也是复用身份的开发证据。公开标量不能独立验证底层矩阵、输入或原作者回滚。

[研究说明](https://github.com/yusufcakmak/weight-space-lab/blob/434b79df88bc7ca8268cb449974699f63b4858f5/studies/protected-write/README.md)；[原标量证据](https://github.com/yusufcakmak/weight-space-lab/blob/434b79df88bc7ca8268cb449974699f63b4858f5/studies/protected-write/evidence.json)。

对Hepta的判断：严格保护子空间、低拟合误差、参数变化很小都不能替代新输入验收。这与我们自己的64/1024确认负结果方向一致，但属于不同模型和任务，不能合并为同一统计样本。

## 3. 旋转迁移可借鉴的具体机制

Kohsuke Ide等的12月9日工作区分无梯度的旋转写入与仍要训练的next-token diff。前者用配对隐藏状态拟合旋转，再回归写入差量；它仍需前向、校准和选择。固定代码 `ceedcf8a739e6d7b7a1102df2f118c80c00a440b` 的逐层写入保留实际dtype舍入，重新测实现的差量，并用代理选择lambda。它没有给出任意任务、任意模型间的保证。

[作者原文](https://kohsukeide.github.io/blog/posts/weight-edit-files/assets/weight-edits.pdf)；[映射源](https://github.com/KohsukeIde/next-token-diffs/blob/ceedcf8a739e6d7b7a1102df2f118c80c00a440b/experiments/rotation/rot_fit.py)；[逐层实际写入源](https://github.com/KohsukeIde/next-token-diffs/blob/ceedcf8a739e6d7b7a1102df2f118c80c00a440b/experiments/rotation/rdiff_apply.py)。本轮已读这两个完整文件，以及rot_common的Procrustes函数；0该方法模型执行。

下面是针对Hepta自行写出的线性层条件推导，不是作者大模型实验的复现。若源、目标使用相同语义的输出，并对所有待验输入满足隐藏表示 $h_t=Rh_s$、$R^TR=I$，则可令目标读出修改 $\Delta W_t=R\Delta W_s$，因为

$$h_t^T\Delta W_t=h_s^TR^TR\Delta W_s=h_s^T\Delta W_s.$$

这同时保持该修改的Frobenius范数，但不自动保持目标模型的相对参数预算。若实际关系为 $h_t=Rh_s+b$，还多出 $b^TR\Delta W_s$；除非读出允许补偿bias且确实写入补偿，否则中心化拟合不等于可执行权重变换。有限样本拟合近似等式，也不证明未见输入的等式。

对Pocket4与Neuron，连共同输出语义都尚未建立：PRICE/ACT和六种Neuron动作不是相同任务，隐藏表示也不是已验证的同构。因此当前不能把49或147字patch经一次矩阵旋转就称为跨系统修复。可以先在同任务、同输入、已对齐接口的版本间验证行为差量迁移，再讨论跨架构。

## 4. 为什么有限保护约束不能单独识别未见输入的行为

以下为独立线性代数推导。拟合输入为矩阵 $A$，保护输入为 $C$；$Z$的列构成 $\ker C$ 的一组基。所有满足 $C\Delta W=0$ 的修改可写为 $\Delta W=ZB$，拟合约束变成 $AZB=D$。

若$B$是一个可行解，存在 $v\in\ker(AZ)$，且新输入 $x_*$ 满足 $x_*^TZv\ne0$，那么对任意输出向量 $q$，$B$与 $B+vq^T$ 在拟合和保护输入上完全相同，在新输入上却相差 $(x_*^TZv)q^T$。因此这些有限等式约束本身不能识别该新输入的改变量。最小范数选择只选出一个解，没有凭空获得真实任务标签。

硬范数预算可能进一步限制甚至消除可行扰动；若已有可行解具有正预算余量，且上述投影非零，足够小的扰动仍可保留所有约束并改变新输入。若新输入投影属于 $AZ$ 的行空间，则改变量可由相应拟合行的线性组合决定；目标任务是否也满足这个组合关系仍需语义或独立数据支持。Planner应把这类可识别条件、实际浮点误差和动作间隔分别处理。

## 5. 本次执行与归档身份

唯一执行源码 `recount_public_once.py` 6,827B，SHA256 d415b0a6a80774ed9025ccea2d585bcd80a7d23c129f4e83bd8ed8c4d38eda3d。冻结协议1,904B，SHA256 8740ee8390d8e4e6364f7c8df363f88fc23ba9d2eeae19576d83815952d891b1。读取3个固定文件共50,035B；原protected证据SHA与作者recount声明一致。

进程原始exit0，CPU .086898875秒、脚本wall .076809952秒。输出11,426B，SHA256 ba433f74e2c0a69803e398281745086feac37d8ebd6c70ba50743284d7c27c17，已完整读回。全部原始标量、12臂全部结果和执行回执保留。0模型/矩阵重算、0权重编辑、0训练、0生成、0新PMF；结果只验证公开汇总算术。
