# R4 v2 工作与资源差分

科学菜单完全复用原 frozen R4。仍为 180 CPU 秒/240 wall 秒工作、189/250 累计出版，1 GiB 真 cgroup、swap0、CPU5、nice15、H timeout255；父与唯一 LP child 同一 cgroup，子 CPU 计入累计预算。输出上限512MiB、单科学文件8MiB。child12/20工作、15/25出版及原caps/options逐项不变。实际任何耗尽均是有限未完成，不作完成时间保证。

冷验仍 90CPU/140wall工作、99/150出版、H155、1GiB/CPU5。原24树/288坐标/3不变性报告与完整字节接收不缩减。旧 R4 并未进入冷验，不能称其未执行冷验成功。

修复本身只增加一个内部整数 type/range 检查并把既有 Fraction 约分放在正确层次；科学矩阵/梯度/方向与真实端点工作不加减。相同输入若此前能进入合法计算，内部值和规范编码所代表的数值相同。实际 n120 的原路径根本没有走到 solver，不能对该失败声称既有数值轨迹等价完成。

回归是另一个已冻结的标准库数据任务（DEL c57d7a31…），6CPU/10wall工作8/12出版，不加到新科学预算，也不在新科学中调用。它不是新的模型实验或额外候选。

## metadata 运输

固定40件完整目标文件，1159069B；34件从旧v1已存在同针 source/input只读复制，6件新完整Git原件经.transport输入。17个旧source对象不重写；只在新root写独占目标。

新运输目录需8件文件，共278507B：6个变更对象、STAGE_PLAN、stage_only.py。没有大JSON业务stdin；metadata与science request.stdin都为空。stager原代码仅改root/plan针/完整字节总数，仍453次完整读取、总60468517B（包括plan），读取帽128MiB/1024，10CPU/55wall工作、12/60出版、H65。

复制过程只读取既有文件，原R4 failure/actual根没有写入。新40目标不得存在；若stage失败保留前缀，不自动重试或修改旧证据。全部源码/INPUT/证据再核后，ROOT仍需先接受focused回归，再唯一发新science key。
