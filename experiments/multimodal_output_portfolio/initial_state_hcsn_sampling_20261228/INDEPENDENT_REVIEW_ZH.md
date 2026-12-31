# HCSN 路径采样：独立静态审阅

日期：2026-12-28（America/New_York）。结论：**绑定版本的静态审阅与 AST 解析通过，可以交真实 Torch 环境执行资格脚本。** 本次没有在本地运行 Torch，脚本中的运行断言未在本审阅中执行。实际执行结果由 QUALIFICATION.json 与 HeptaRuntime 回执另行记录。

机器可读记录见 [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json)。

## 源码身份

| 文件 | SHA-256 |
|---|---|
| model.py | 27ed91e4d24b6bad2469c23b63d3335d1cfbc5472084671c1e08cae0b484e9c6 |
| qualify.py | d8749606006b4c2c2d15794287c55f12c7f90eb8a6dd65432b66273157709f8d |

审阅包括原始 sampler/qualifier 全文、冻结 E2 父类、上游 affine coefficient 与 channel 相关函数，以及上述最终两文件的增量。科学源没有被本审阅修改。

## 计算图与数学关系

所选动作通过非原地状态更新保持连续计算图，actor 的 score 仍依赖初态与反馈状态。长度 k<H 的路径计入一次 STOP 概率；完成 H 次 refinement 后直接终止，不再计入额外 STOP。继承的精确枚举与旧 run 接口只允许 H=2。

令 W=exp(eta*C)，D 为已执行路径的总导数，S 为完整路径 score。固定 b=1 后，root surrogate 给出

    sum(W*D+(W-1)*S/eta) / sum(W).

乘 detached 的 exp(eta*(empirical_root_cost-fixed_shift))，恰还原

    exp(-eta*fixed_shift) * mean(W*D+(W-1)*S/eta).

在固定参数、新鲜 on-policy 数据与合法微分交换条件下，后者是 shifted partition 目标梯度的无偏样本均值。root 比值仍有有限批次偏差；surrogate 的数值不是评价损失。eta=0 走独立期望成本公式，最终版本已补非有限 surrogate/均值拒绝。

root 与 partition 的极小点关系要求固定风险参数、原始输入 law、目标、shift 和同一可行参数集。训练 encoder 时，编码结果属于参数计算图。分别添加相同正则或 weight decay 一般不保持该等价。

## 资格设计覆盖

- 四个 observed context 各 21 条强制路径，共 84 条；repeat/flatten 顺序与冻结 E2 图一致。
- 四个 context 各采样 97 条路径，共 388 条。路径频数除以 388，使用一个全局分母；root 和 partition 的常数正确。四个输入 encoder 都进入对照，任何未接图参数使资格失败。
- H2 固定 context 配额只用于计算图等价检查，不是 IID 统计置信实验。检查涵盖 eta=0、1、1e-8 的 root ratio 与 eta=1、shift=.25 的 partition。
- H32 对 32 步和 7 步轨迹复算预测与完整 log law；另以四个 observed modality、共 128 请求检查隐藏标签不影响路径、预测和 log probability。
- H4 更新从四个固定合成 context 中独立均匀、有放回抽取 128 个索引，是声明的离散输入 law 下的 IID 输入抽样。脚本要求全部参数接图、更新后参数有限且实际位移非零。

配置范围为 H=1..128；本资格脚本实际设计的 horizon 为 2、4、32。128 个隐藏标签不变性请求运行在 H32，不能写成 H128 执行资格。

## 结论范围

已提出的 eta=0 返回检查、四 encoder 覆盖、长路径与隐藏标签 log-law 核验、更新参数接图检查均已纳入绑定版本。增量审阅未发现新的 shape、频率、常数或停止概率错误。

新鲜采样、共同支持、微分交换和数值域仍是调用方条件。当前输出属于冻结媒体 encoder 的特征空间；原始媒体 encoder 图、自然 decoder、自然学习效果和完整 foundation model 性能需要各自的证据。
