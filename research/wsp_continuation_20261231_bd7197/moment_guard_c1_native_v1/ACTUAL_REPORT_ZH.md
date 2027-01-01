# C=1 两状态矩守卫：实际 HIA 执行

## 已完成

唯一运行 bd719729-moment-guard-c1-native-v1-once 外部 exit 0，子进程已回收。101 次原生入口均返回，53 次候选核验、106 个坐标检查和 20 次恢复有逐次记录。独立审核保存原件通过，没有重复执行目标。

[Runtime 固定目录](https://github.com/TrillionniumFoundation/hepta-runtime/tree/9869ecf1361c42d997e8cad50432c2345b08cdc7/experiments/weight/hia_moment_guard_c1_20261231_bd7197)包含全部 377 文件（3597585 字节），保留旧源版本、构建、ELF/对象、唯一实际运行、外层监督和独审。精确身份见 [RUNTIME_SOURCE_BINDING.json](RUNTIME_SOURCE_BINDING.json)。

## 数学与真实内存

目标是 G∈[-1,0] 的两个条件状态，2×6 F32 布局为第一行 [d0,d1,1,1,0,0]，第二行 [f0,f1,2d0,2d1,1,1]。固定有限 d∈[-1,0]，投影将 f 限制到 [ceilF32(d²),|d|]，从同一个 d 重建共享 2d。恢复保留 parent 原字，包括原有无效矩和负零。

预算是最多 8 个改变的 F32 字，不是 posterior 的 RMS 加权 L1≤4 或 Pocket 的父权重范数预算。C=1 coherent-parent 最小实数矩阵 L1 定理另有前提，不覆盖所有运行上下文。报告区128字节、目标/scratch各48字节，共224字节；parent48与command16另计。

HIA Core 为6函数、37块、4525操作；编译器固定 f33d8da316de8fdf27b504371f1a5310997ff548，直接机器码 ELF149216字节。生成与编译宿主为Python；目标数值和事务函数为HIA原生。构建目标加载0，正式运行加载1。

## 实际路径

| 路径 | 次数 |
| --- | ---: |
| 有效 guard | 40 |
| 无效 guard | 24 |
| commit | 12 |
| restore | 20 |
| 预算、旧身份、ABI alias、命令、长度拒绝 | 各1 |
| 合计 | 101 |

12次commit中9次改变目标、3次无操作；20次restore中10次改变目标、10次无操作。19个例行上下文恢复前后guard一致；21个上下文最终目标均恢复为parent原字。全部候选检查在复制目标前完成。该性质基于串行独占有效buffer，尚不构成多线程或崩溃原子提交。

外层含末次fsync用时0.9872038709982007秒，worker body0.7748182190007356秒，Bash real1.04秒；worker CPU user0.203755/system0.132494秒，maxRSS14520KiB。外层自身RSS26752KiB单列，不冒称进程组峰值。没有与不同工作负载比较加速比。

原生恢复20，宿主应急恢复0；新模型、head、训练、NDU评价、收益样本与生产采用均为0。

## 独立审查与证据边界

独审核对259个worker文件、101条有序intent/return/目标链、状态、修改范围和恢复。保存F32字用Fraction解码1582次，核53次L1、106个平方界和98个前驱界。没有重跑kernel、worker或收益law。canary等活体内存现象依据原运行记录；未保存完整canary图像，不能声称事后重新观察原进程。

完整ZIP为754102字节，SHA256 aa797d771d1178404417bf1b5df709ebb1d4267d1006b51c03a4317984b9cf97，待并入下一Library版本。首次生成启动因缺少/usr/bin/time退出127、未开始Python；后续唯一实际生成使用Bash time。外层v1在运行前补入退出后日志大小检查为v2。失败和旧版本均保留。

正常Colab的qiqian只读检查要求显式绑定现存runtime，ready=false；未借用。全账户检查任务终态UNKNOWN，未重放。此前正常Colab HMM已成功并释放runtime；本次小核本地执行不表示643MB私有checkpoint云输入路线已合格。

## 与全局目标的连接

此组件修复指定域的矩表示。它不证明这些矩属于Pocket真实策略，未计算真实金融收益。固定完整初始联合law与动作/资源/reset策略时，仅改变不参与决策的价值估计不会改变真实G。实际NDU改善须另行绑定同law的策略选择和费用。

完整Agent planner、一般形状/支持域、MCP owner、并发/崩溃恢复和真实checkpoint质量仍须闭合。当前生产采用与下单为0。
