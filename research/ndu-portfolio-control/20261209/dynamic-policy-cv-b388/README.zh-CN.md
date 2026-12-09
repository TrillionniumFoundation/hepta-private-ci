# 动态多模态 portfolio 的 joint proper-risk CV：独立资格候选

本目录有可执行的真实动作路径和完整梯度资格程序，尚未执行新的神经请求或优化器更新。原固定三步 8 臂训练研究保持原封。`PROOF.zh-CN.md` 给出随机 STOP、live state→actor、原全局 hit score、terminal text 积分和 Gaussian CV 的完整一阶接线及限制。

## 实际执行了什么、尚待什么

已执行的纯 Python/Fraction 组件覆盖两个参数点、1,250 个四粒子完整世界；raw 与 leave-other-path 的期望梯度严格相等，并区分六种错误写法。固定动作全集实际枚举为预算 65/115/190 下的 1/23/247 个 word；选择器拒绝缺失候选和 TEST 行。组件没有 Torch、神经、媒体交付、随机数或更新。

`path.py` 调用原 sampled 模型、完整 service reserve 和真实 codec。每个粒子独立抽取 actual categorical actor 动作；模型看到原七字段公开输入、当下完整实现 state、预算和已付费公共一致性 feedback。随机 STOP 计入 actor score，强制 STOP 不消费 actor/RNG。每次内容动作真实执行原 sampled-v5 Hepta core，最后仍交付 PNG/WAV/APNG/文字四个原始文件。原 latent 噪声只作审计，不附加给 actor。每个 actor/core/state/raw emission packet、费用和失败前缀保留。

`objective.py` 显式补回 actor 项。父 proper loss 的严格六字段 factor guard不修改；一个检查完八字段扩展的投影只传入原六字段，另保留 live actor/prefix score。raw 的 actor 系数是 c_i，CV 是 c_i−b_i；b_i 仅来自其它三个完整粒子。同路径 Gaussian proxy不从 actor 系数减掉。原三种媒体 Gaussian CV 与 target/text-RB 的定义不变。

下一资格固定 72 个四粒子 case：mask 1/8/15 × budget 65/115/190 × 8 次创新。共144个完整配对梯度，另在预登记的一个 case 上计算1个完整 actor-score 分量，核 actor和generator路径均非零。actor加generator共59块、978,071标量，两个critic冻结。三个原 shared×3 parity对各两条路径，加两条带verify的结构路径，完整总人口为296条真实路径、1,184件媒体、145次完整autograd，零clip、零优化器。actual core/actor计数依真实动作决定，最大501/480。

固定最小预算时，有些参数不存在导数路径。None以原bitmap保留，仅为协方差运算作数学零嵌入。首个replicate的原向量按None省略相应NPZ条目，其余完整向量的全部坐标均进入float64在线矩；每个replicate的None、范数和hash保留。不能把零嵌入写成该参数的前向路径已执行。

本资格不执行强固定族的FIT或质量比较、不训练critic、不更新actor或generator，不得因此宣称动态胜过固定。后续真正质量研究需要在完整FIT人口里选择每个注册预算的固定word，然后冻结全部端点、选择与来源，再评新确认case；本代码的有限固定族并不覆盖任意依输入条件化的开环程序。

## 执行接口

必须使用完整、同一运行环境下的数值v5前置资格四个原receipt：RESULTS、ADMISSION、COMPONENTS、KERNEL_V5_QUALIFICATION。原parent manifest为`a48728f2…3799e`，原CV manifest为`13b9de4d…05e3`。当前ROG前置环境是Python3.12.3、Torch2.10.0+cpu、NumPy2.2.6、CPU float64单线程；其他backend需要它自身完整前置资格，不能用不同环境的云回执替代。

```bash
python -B qualify.py \
  --source /input/numerical-source-v5 \
  --cv-source /input/complete-cv-source-v5 \
  --ancestors /input/original-ancestors \
  --data /input/original-3571-file-qualification \
  --qualification /input/same-runtime-complete-cv-v5-receipts \
  --output /new/dynamic-qualification
```

源码、人口和前置资格在开始与结束都绑定。任意原数值拒绝或接口错误停止并保留前缀；没有替换seed、隐式重跑、删去最小预算或换成固定策略的fallback。运行需要单独的HeptaRuntime请求身份；先前固定8臂的输出不可替代该资格。优先Colab/Kaggle；当前云私有输入路由失败与已批准Linux fallback的事实由runtime另存，不伪称本地CPU是云GPU。

已有ROG fixed资格195路径/96梯度用时47.53秒；这里增加388,103个actor参数，但很多实际路径更短。预估科学执行90–240秒仅用于排队，归档和传输另计，不能代替实际计时。

## 目标边界

主资格仍是每个硬service预算下的完整joint MMD² proper risk。可选线性service目标已实现但本协议权重为0；实际耗时只记录，没有假设其可微随机律。完整NDU递归、分布风险约束及一般非凸全局最优是另一个目标和证据层次；不能将当前proper-risk score系数直接用于非线性条件harmonic值。终端文字在动作之后抽样使当前RB合法；若生成token再次影响未来决策，需要重新处理该条件结构。
