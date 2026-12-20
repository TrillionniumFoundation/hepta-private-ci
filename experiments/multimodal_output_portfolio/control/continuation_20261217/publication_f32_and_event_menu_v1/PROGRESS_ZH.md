# 两阶段 F32 构造与完整事件菜单：实际进展

本批接续 e509ad81a3be1d71a2f1f8f52642700ae2fdc48f，不更换原 checkpoint、质量下限或原失败记录。

## 共享策略从精确实数到机器参数

固定 index3 在精确实数下已通过原32质量约束。ROOT 全文审435行构造器后，唯一实际294517正常exit0，五原件12397 B齐全并逐字核验。七输入927870 B，10次log、10次atanh、10次整数精确RNE，575项计数检查。实际CPU0.157593551 s；wall0.035278977 s从stdlib imports后的START计，不等同进程出生总时间。

输出460 B、115个F32词，SHA256 88102b197b1c66dcb20115e082d87700817f101eaa3978a1b7ef6ddee0d75990。W16=RNE32(R64-C64)，W17精确符号翻转，b=RNE32(C64)，其余权重正零。全部finite且box4内。原参数片与候选115词全不同；本程序只读原layout和460B片，没有读取或创建完整checkpoint。

真实Torch概率、fine64/Hamilton16质量和递归NDU仍等待后续前向，不由libm提案冒充成功。caller须先验证原677d完整checkpoint与72节点原p词/counts，再仅替换460B，并核827008个非policy词逐字保持。

## 完整事件菜单独立保存核验

assembler v3实际813aa4→62590→d39c44，正常exit0，13件5780435 B齐全。CPU13.965802157 s，wall14.536134901 s，进程RSS高水位91720 KiB；1824863项检查不是独立样本数量。

4catalogue、88replay列、11176事件在两个原科学作业的保存结果上完成统一核验。8gzip原压缩字节保留；CRC、展开身份、公开字段、物理质量和posterior条件tower、mean tower及四种回放物理序列全值对应通过。非线性R值未重算；完整raw frame alias检查继承原科学运行。此次不验证实际随机源、物理时钟、终端真值或在线控制。

v3只修改对象生命周期、完整canonical物理比较字节和有界阶段诊断；14块精确正反差分，原预算及科学算式不变。v1错误拒绝合法remaining=0的TERMINAL以及v2 exit137未知原因完整保留；未宣称v2因OOM，也未把原80秒作业exit2重写为成功。原作业实际66列加独立suffix22列形成此次88列。

## 可视化与接续

新增图只读取已核constant与two-stage CANDIDATES，原index均3；8个上下文的两阶段活跃质量裕量均正。保留源、精确有理数表、CSV、SVG、PNG。绘图session75232终态在重连中未被ROOT完整读到；后续核现存四文件并正常查看PNG，不复跑，也不算新增科学实验。

继续推进实际Torch 72+72节点比较、真实T的hidden-J/unknown-rate promise接入和受约束NDU Phase II。当前属于固定生成树的实现与验证；全模态基础模型联合训练、全仓功能验证及全部blocker闭合尚未完成。
