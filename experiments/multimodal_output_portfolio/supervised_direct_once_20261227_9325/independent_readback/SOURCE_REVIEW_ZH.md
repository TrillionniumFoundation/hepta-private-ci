# Direct 固定一步源码独审

本次运行前已完整阅读 run_direct_once.py、direct_support.py、direct_live.py、PROTOCOL.json、DEPENDENCIES.json，并复核 12 源 manifest 与此前独审的复用源码。按同一固定协议进行唯一一次执行；不增加候选、步长搜索或资格矩阵。

冻结 manifest：1590 B，SHA256 ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155；唯一实际任务 ID 1a2b8ca3700-49c7-99e。本文件是源码与协议准入，实际原档的独立读回另列。

## 科学合同

Direct 从同一原 58 数组文件的 B2 shared 起点恢复。旧 23 块、kernel 和新增 modal_drive / critic_weight / critic_bias 原始字节冻结。三个不活动块先检查无负零且在原盒内，再经过原零方向 proposal；FD 后、proposal 后及最终均检查完整字节。critic 的 actuator 绑定身份可以随输出参数变化，但 critic 数值没有训练。

八个活动输出权重和偏置共 16120 个参数。目标固定为两样本 uniform context CE，逆温度 4，终端使用 joint 固定 SSE/text/softmin 定义，扣除原 static15 费用。它不裁剪复用 joint 梯度，也不依据静态表里的最佳 mask 更换训练目标。

Target cache 精确读取三个已验证 joint 导出：完整已释放目标、固定 terminal 定义和原档独立读回结果。原 archive、来源、完整内容 digest、输入 cohort、mask、numeric target、text 固定绑定与 terminal 身份均检查。fresh baseline static15 输出身份必须与 joint 标签绑定的 baseline 逐行相同。两次 fresh 128-payload 表各完整闭合后才能复用 cache；旧 joint seal 和重复 seal 被拒绝。开发目标已经暴露，不属于盲评。

## 反向、固定一步与成本

实际 common_static 四步 previous-output 链逆序求导，每行以独立 context posterior 为 seed，只累加八个输出块。旧 root feature 对这八块没有依赖，故不继续其到冻结旧参数的 cotangent，不会漏掉活动参数路径。四个连续参数点验证同一预声明八块方向的两个步长；保存全部正负实际 owner 参数、标量返回、方向和梯度，无硬 codec 或 native。它是该组合方向的资格，不是全 Jacobian 逐元素证明。

每块方向 g/max(abs(g))，一次固定 1/16 原盒投影。正一阶方向导数不保证该有限步上升；正负实际收益均保留，passed 表示执行与资格通过。前后各 128 个硬 payload 使用各自实际 owner 和同一费用规则，16 个静态 mask 均作开发诊断；主目标固定 static15。旧 static0 八个 payload 逐字节不变。

协议：两张硬表各 749 named calls，四个连续 FD 图各 28 calls；六个双行静态模型图、12 次 terminal evaluation、8 次 actuator reverse、256 个新硬 payload、520 次原 codec decode（8 public + 两表各 256）；0 native、0 foundation encoder、0 原目标源读取、3 个已释放 artifact 读取。墙钟与 CPU 单列，不把同一上限预算说成与 joint 的实际计算量相同。

## 范围

两个已暴露开发样本上的独立静态训练对照，没有访问 N7 目标、没有训练于 N7 输入，不证明全局最优或 foundation encoder 训练。光滑终端导数不是硬 argmax、round 或 edit-distance 的导数。数学条件见 MATH_REVIEW_ZH.md；完整原档独立读回不由源码检查代替。
