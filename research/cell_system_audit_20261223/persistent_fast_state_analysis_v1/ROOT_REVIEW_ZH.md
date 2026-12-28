# Root 数学与源码审阅

已全文审阅条件稿、来源清单及部分同伴代数记录，并核对保留 MEM 原码。快态幅值、记忆增量、参数反馈与持久记忆完整状态的命题边界正确。原点增长常数 L0 与增量常数 ell_m 不能混用；相同学习规则不能替代相同实际参数序列；c>0 的残差界不能直接叫原点标准 ISS；HOLD 的不变对象是数值记忆投影，不是 revision/sequence 等全部字节。

联合 Jacobian 的单位记忆块、祖先信用受 B_t R_t 持续驱动、同步旧状态的非负二乘二小增益等价式及显式反例均已纸面复核。该推导没有给现有所有 Sparse/Reader 或参数采用闭环证明统一收缩，也没有证明任务收益或 RSI。

原始 ISS 术语已由 root 打开 Sontag 2020 综述第 1–2 页核对：[Input-to-State Stability](https://sontaglab.org/FTPDIR/2020_sontag_iss_encyclopedia_systems_and_control.pdf)。只用于定义术语，本文离散不等式与反例在原稿中自证。

该提交包含解析推导和原码快照；未新增数值仿真、编译器/原生调用、模型调用或正式实验数据读取。
