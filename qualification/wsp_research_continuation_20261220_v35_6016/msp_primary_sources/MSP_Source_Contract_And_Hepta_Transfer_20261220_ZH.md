# MSP 官方源码合同与 Hepta 的迁移判断

2026-12-20。作者仓库固定于 [9ed2aebf8a03c66efb418c1c19b5c4c096947ce6](https://github.com/dengzhe-hou/Model-Space-Programming/tree/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6)。完整递归树 424 项、无截断；实际完整读取并核对 12 个文件的 Git blob 与 SHA-256，共 41,830 字节。此事件只有源码阅读，没有执行论文任务、官方编辑 agent、模型或求解器。

## 1. 官方交付物的复现范围

[STATUS.md](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/STATUS.md)列有尚存的原实验室模块、路径和数据依赖。仓库未提供 agent 编辑会话与 provider 传输代码，也未提供 Uni-Mol／Cellpose 案例完整流水线。README 的重计数脚本读取已保存分数，不会重新编辑或运行模型；community 示例是两单元 ReLU 小演示，不是 23 任务结果复现。公开 Track B 测试目标也使原 split 无法继续作为新盲测。

本次分别记录论文阅读、参考源码可得、保存分数重计数、实际模型修复。没有执行 community 小例子来替代 Hepta checkpoint 比较，也没有把参考补丁算成新的 GPT 自主编辑成功。

## 2. 完整读取的参考补丁

B-W01 明确声明为非盲参考：冻结编码器，从校准前向获得 feature 和残差，以闭式线性求解器写 decoder。B-W03 冻结骨干并写 readout，记录最多 100 次骨干前向与 900 秒上限。B-G01 参考仅打开已有 route。B-J02 增加零初始化 residual branch 再拟合分支，属于结构与参数联合修改，不能作为原固定表示读出能力提高的证据。源码保留于 `upstream/reference_patches/`，与作者 Git blob 一致。

这些机制结合工具观测、模型接口、线性代数及不同允许修改对象；成功与否仍需目标和保留门的实际测量。

## 3. 零空间方法及边界

官方 [nullspace_solver.py](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/msp_bench/check/nullspace_solver.py)用浮点 SVD 选取 C 的数值零空间 Z，再计算

\[
\min_D\|AD-B\|_F^2\quad\text{subject to }CD=0,
\qquad D=Z(AZ)^+B.
\]

A 是目标特征，B 是输出残差，C 是保留特征；D 为参数增量。源码报告目标残差、normal 残差、数值 rank 和 nullity，不自行决定科学接受阈值。写入时将增量转换到实际参数 dtype，再加到原参数或替换。

以下是本项目推导。精确算术下，若 C 的列秩为 p，则 ker(C)={0}，唯一允许增量为 D=0。即便 C 有非零零空间，目标也需落在 AZ 的像空间，否则最小残差严格非零。SVD 阈值与写回 dtype 不会自动继承精确 CD=0，必须重新验证实际存储参数产生的行为。

本项目旧 50 行 WAIT 冲突事件的有理数消元已验证 49 维带符号特征矩阵秩为 49。因此，对那同一份旧 H 的全部 50 行额外要求 WAIT 输出精确不变，会使零空间路线只允许零 WAIT 增量。该推论仅针对绑定的旧 H，不能替代其他 checkpoint 的秩测量。原事件身份与成本见主报告 8.16 及原输入独审。

## 4. Hepta 应保留的行为

Hepta 通常要求动作与价值保留。所有 normal logits 原字不变可能远强于该目标。固定表示时，旧动作 a 相对合法动作 b 的 margin 为 m；读出增量满足

\[
h_s^T(\Delta_a-\Delta_b)\ge-m_{s,a,b},
\]

再处理 first-legal 严格端点、存储舍入及原生计算误差，便可保留动作。DAG、law 和支付固定时，完整策略相同也保留价值。这是现有 Hepta 线性不等式规划及原生顺序头的适用范围；改变 Belief、表示、Reset 或 law 后需重建合同。

MSP 线性求解可作为候选生成原语，其输出等式不能直接充当全局 NDU 目标。939b 的价值安全动作集合与可达根路径更贴近当前目标。新 native dual proposer 处理已冻结凸子问题，不能证明所有模块联合编辑的全局最优。

## 5. 下一项实际比较

直接编辑与 Adam 应共享 incumbent、输入、存储类型、编辑域、目标和保留世界，并明确训练损失、停止规则与调参成本。原已证明不可行的 B49 硬标签任务不重新启动。新价值安全合同应保留旧动作作为可行基线，同时报告根 NDU、全部保留状态、参数变化、真实成本与独立环境结果。参数拟合不能代替实际模型验收。

本目录 upstream 按作者 MIT License 保存；来源和逐文件身份见 SOURCE_REVIEW_MANIFEST.json。传输多出的末尾换行已移除，12 个最终文件与原 Git blob 完全一致。
