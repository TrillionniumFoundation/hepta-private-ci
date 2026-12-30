# 语音双留出复验与真实 HIA 读出

[预先定义](PHONE_PLAN_ZH.md)及 [B 前冻结](PHONE_A_ZH.md)的双分区收益条件通过，逐例无损不通过。训练标签和测试标签都没有用于求权重。分类先验是人工设定的，开发过程已见原子集结果，评价只针对固定语料中余下的文件。这次没有按分数部署自我编辑。

|读出|A 正确 /1321|B 正确 /1295|合计 /2616|
|---|---:|---:|---:|
|旧稀疏单模板|308|301|609|
|新声学前缀|751|765|1516|
|新声学全长|758|776|1534|
|旧重建再提新特征|581|577|1158|
|仅频谱|782|793|1575|
|仅辅项|334|341|675|
|颠倒全长|312|301|613|

两批旧读出的宏召回约 23.4%，新前缀约 56.8% 和 59.0%，全长约 57.3% 和 59.9%。B 组全长相对旧方案新增 587、改错 112。合计新增 1,166、改错 241。两组每位说话人的全长结果都提高，数字 2 仍只有 63/261。相对于同一前缀，恢复尾音的总变化是 26 胜、8 负。更多进步来自频带与轨迹读出，8 个辅助项在两组都使结果低于仅频谱。这是保留仅频谱分支的依据。两批总共只有六位说话人，样本级符号检验不作跨人群推断。

[A 评分](results/phone_a_score.json)、[B 的预测封存](results/phone_b_capture.json)和[B 评分](results/phone_b_score.json)均保存。旧、A、B 三批共用同一个参数文件摘要。公开[手写程序](phone_manual.py)和 [1,210 个 Q24 参数](weights/phone_q24.json)包括 12 个预留坐标的零权。语料采用[来源归档](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，详见[分区及许可](PHONE_PLAN_ZH.md)。

## 原生读出和实物主干

令 X=(x/4,1)，W=(4w,b)/32，故恢复分数为 32WX。绝对值在 1 内的两个输入都用最近偶数变为带符号 Q24。按 121 项点积，最坏绝对整数部分和不超过 121·2⁴⁸，比 2⁵⁵ 小。原生 [HIA](acoustic.hepta)直接检查三个缓冲区长度、逐项求和并对十类取首个最大，返回 10 个整数分子和类别。范围和非有限性在[宿主](phone_fixed.py)检查。设 Q=2²⁴，对一行的未恢复分数误差不大于

$$
(\|X\|_1+\|W\|_1)/(2Q)+121/(4Q^2).
$$

这由分别展开两个舍入误差及交叉项得到。程序比较 FP64 时额外放宽 10⁻¹¹。胜者的下界严格大于所有竞争者上界才发出逐行的定点判决保证。定点数正确不提供类别真实性保证。

在 [Hepta 632c7a9](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675) 的构建工具上[两次链接逐字节相同](results/phone_native.json)，[合成边界](results/phone_fixed_synthetic.json)与实际波形分开。另把前 120 个坐标写入 [0.1B 六拍主干](phone_body.py)，全零末拍用实际 PERC 读三页。输入平方范数上界 28.4561，先除 4 再乘时序通路内的 1/2，故每拍加三次补偿前的范数至多 0.667，仍有补偿空间。三批父载荷逐张量恢复，未调用 GPU。

[旧集](results/phone_body_dev.json)、[A](results/phone_body_a.json)、[B](results/phone_body_b.json)共 3,000 条录音，各跑前缀与完整两路。在 6,000 次上，PERC、直接 HIA、从主干恢复后再走 HIA，以及中断恢复后的 PERC 均无判决偏移。两种 HIA 输入的整数读出均与独立 int64 计算逐项一致，且定点判决界逐项通过。PERC 实测分数偏差与第一第二名差距的保守比较在 B 两路各有 2 行无法判定，实测没有翻转。所有分组至少有一项非受保护隐藏值在切分后变化，未宣称全状态逐位复原。HIA 只承担读出，频谱在 NumPy 计算，时序整网使用 PyTorch CPU，直接 HIA 也能实现相同类别，仍缺整网的独立净效用。

## 复算

将原归档命名为 fsdd_public_pinned.zip，与原 fsdd_subset.zip 一起放在 DATA。WIRE 指向已有 192 字节包。模型目录为含 tools 和 0.1B 载荷的版本目录。每个输出目录取新的私有路径。B 的复核顺序如下，另两组可替换为 A 和 development。PIN 取当前重算封存第一层的 pin。HIA_SHARED_SHA 取本次构建的 shared。整网实物复核锁定了已验证的共享文件哈希，其他工具链需先独立核验差异。

~~~sh
python3 -I -B phone_data.py DATA WIRE
python3 -I -B phone_evaluate.py capture DATA CAPTURE B
python3 -I -B phone_evaluate.py grade DATA CAPTURE PIN
python3 -I -B phone_build.py HEPTA HIA_OUT
python3 -I -B phone_fixed.py HIA_OUT/acoustic.so HIA_SHARED_SHA
python3 -I -B phone_body.py DATA VERSION_V2 HIA_OUT/acoustic.so CAPTURE PIN NEW
~~~
