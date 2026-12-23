# 条件集合动作核：固定资格协议

候选为纯 CPU 动作分布，尚未执行。它不会下载权重、训练模型、替换 NDU 或改变当前 Omni 基线。

## 固定来源

执行前发布并全文回读本目录四源：`cardinality_policy.py`、`check_cardinality.py`、`THEORY_ZH.md`、本协议。生成 `SOURCE_FREEZE.json`，schema 为 `hepta.ndu.cardinality-freeze.v1`，`sources` 为各文件 `{bytes,sha256}`；导入前与运行后比较原字节。额外同目录 Python 文件明确失败。外层保存冻结与 publication SHA，真实子进程退出、完整 stdout/stderr、超时与退出状态。

执行使用既有 ROG 的 `/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/venv/bin/python`，`-I -B`，CPU Torch 2.14.0+cpu，1 线程、确定算法；固定依赖必须先读取身份，不下载安装。外层上限 180s、内存 2GiB、CPU 100%；实际解释器/库身份与耗时保存在运行产物。GPU 继续用于完整模型任务，不把此小核资格当成模型训练。

## 精确参考与数值门

独立参考使用 `fractions.Fraction` 完整枚举全部 Bernoulli 原子；不调用候选 DP、sampler 或 score。n=1…6，三个 p profile 为全1/4、全1/2、循环(1/4,1/2,3/4)，k=1…n。共63配置、963合法动作、5175个 score 坐标。重复的短 profile 不当成独立数据。

逐配置比较 log Z、全部合法概率、全部 actor score、概率和、平均 score、固定非线性终端奖励的梯度。奖励为 `7/11 + sum((i+1)*a_i/(n+1)) - |a|²/(2n+1)`。所有绝对误差阈值固定 `5e-12`，不使用结果选阈值；实际最大值与比较数量另存。

每配置使用全0、`nextafter(1,0)`、`(2i+1)/(2n)`三张外部 uniform 表，共189条确定资格路径；检查合法性、实际条件概率乘积、返回 likelihood 和固定 n 个 uniform 位置。它们不作为 IID 估计或方差实验。

n=1…8 与初始剩余调用 r=1…8 共64条完成链；每步高 uniform 逼近最小进展，r=1时全选。保存每步 k、动作基数、DP格点、uniform数与实际 CPU wall。只有剩余位置单调完成的 rank 结论，不声称真正 backbone、codec 或总 wall 获得保证。

16个预声明拒绝覆盖无效k、空输入、dtype、非有限 logits、uniform形状/梯度/边界、非法mask、无剩余forward与浮点正支持丢失。拒绝必须为实现明确的 ValueError；其它异常或未拒绝均失败。

三个负例全部保留：n=2,p=1/2,k=1时漏归一化的平均 score 为1/6；最后一步强制全选时错误独立 score 为1/2、正确值为0；空动作改为第一个argmax使三动作质量为(1/2,1/4,1/4)，与条件均匀分布的总变差为1/6。

## 证据与边界

首次失败停，不补 seed、不放宽门、不改 action law。已完成配置逐行写入 `cases.jsonl`，失败 traceback、真实进程结果及现存部分产物保留；通过时保存所有样本、完成链、拒绝与负例、环境、源码身份及逐文件 manifest。

图的逐项导数比较证明给定有限配置的实现一致性；理论需要实数概率与理想均匀原语。有限 PRNG/浮点不是实数 law 的逐位无偏实现。这个动作核不包含底层 token 概率、生成器链式导数、全局递归 NDU、资源准入或实际 GPU 时限；接入它们必须另行固定并验证。
