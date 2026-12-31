# 独立单位权124位三Gram桥与成本对照协议

状态：本协议与源码冻结不运行Gram或native。原full-Gram的48+4次已完成证据保持原样。新profile须根审后在正常HeptaRuntime ROG新私有scope执行一次，不重编原SO、不重跑旧资格，也不修改旧UNKNOWN请求。

## 固定数学与类型

令R=2^62。源严格为1≤m≤32、1≤k≤33的整数矩阵，|Z|<R²，权重隐式且严格全1。对z取有号abs-divmod：L=sign(z)(|z| mod R)，H=sign(z)floor(|z|/R)，D=L−H。同号L/H保证三者严格处于(−R,R)，且Z=L+RH。

旧核分别给出GL、GH、GD，用固定顺序计算
a=(1+R)GL，b=a+(R+R²)GH，G=b−R GD。
每个分量绝对值≤m(R−1)²且对角非负；每个有号组合中间量严格<2^254。最终逐项≤m(R²−1)²、对角非负。所有原cross项均包含，不能省GD。

每次解码精确旧33,680B workspace，只读取前3927words规范区，检查六limb、符号/零、unused槽、分量范围与对角。最后283words scratch不算Gram输出。最终类型是host宽整数，输出schema pft.host-wide-unit-Gram-den248.v1、分母指数248、幅度容量上界9个radix31 limbs；不是给旧六limb输出换标签。API不支持任意52bit N。数值必要条件不证明来源或PSD，不替代Typed/source/context验收。

## 原输入与新身份

只读使用两个原B first32×32记录：configured 40,145B/SHA6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8；latest40,151B/SHAacd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c。保留原float/as_integer_ratio精确lift来源、basis/NPZ/parent/domain/header全部身份，E124/N全1/den248，行列0..31，没有残差列、量化或重新SVD。

原SO9b8906fce55f665c3fe75abec05fab31ceaa03d25c838b1ec6785fd4af9aba61（38,376B）、原协议39dd7e2a…与已完成actual结果d4e2134c…作为只读依赖。新源码、两JSON、原SO/源前后hash；持有FD跨全部调用不换镜像。原55源和实际ROG Python/ld/libc也重新只读核对。新scope独立于原full-Gram及q224。

## 有限资格和48次上限

先做18项纯接口拒绝：空/过多行列/不矩形/非整数/±2^124边界、错误源宽、错误workspace长度、符号/零/limb/unused非法、分量幅值和负对角、最终负对角。它们不调用native或计算Gram。

再固定6个合成桥案例，每例3调用，共18：

1. 1×1最大|z|=R²−1。
2. 正负混合与cross完全抵消。
3. R−1、R、R+1及负向62位边界。
4. 多项低位全0、高位和零行。
5. 非对称有号L/H，D可正可负。
6. 全32×33域与大幅值、交错符号。

每例用Python原生大整数rowwise和column-sum两个直接算法互核，再与三Gram宽输出全项比对。没有Python六limb慢解释器baseline。

合成全过后，两个真实父本各1组warmup和4组测量；每组只调用native桥一次（3个子调用），同时测两个直接bigint算法。真实阶段每父15个native子调用，两父30；总18+30=48，warmup明确计数。整个profile有16次桥调用和32次直接bigint Gram求值。不得因失败重新取样、增加循环或改数据。

## 顺序和测量窗口

warmup顺序固定native、rowwise、columnsum，保留成本但不算4个测量样本。四轮固定：

- native → rowwise → columnsum
- columnsum → rowwise → native
- native → columnsum → rowwise
- rowwise → columnsum → native

每个baseline都两次先于、两次后于native。发布两个baseline的全部样本、CPU/wall与中位数；最佳baseline按预先规定取更快中位数。ratio=native/best Python，>1表示本native桥更慢，不反转措辞。

native path包括输入检查/复制、有号拆分、三次编码与guarded allocation/FFI、三次规范解码、宽组合与边界检查。ctypes返回u64，高ABI/低Core分别为0；整个input以及output声明范围外的所有字节必须不变。纯native调用ns另记。

三个算法都额外计相同host宽整数decimal JSON编码，并同时报告path、serialization与相加总窗口。原始输入I/O和hash、ELF装载、journal/fsync与最终工件保存不混入每path计时，但计入完整worker/observer成本并分项说明。不是训练、网络、Typed全链路或冷启动端到端测量。

不重新编译。原compile递归CPU0.642603秒/observer wall0.695933810秒单列，缓存调用不假装获得免费冷启动。4个样本只给描述性比较，不宣称统计显著或普遍硬件加速。

## 进程、保存与失败

单次新run：CPU soft10/hard12秒，AS512MiB，wall30秒，1CPU affinity，nice15，FSIZE4MiB，NOFILE128，CORE0。外层正常H准入回执与内部同身份WNOWAIT/唯一reap分别保留；原11个已审生命周期函数逐文本不变。此处不是Colab/Kaggle准入。

保留每个native输入和完整workspace、两真实宽输出、六合成宽输出、各样本timing、normal-H/内部终态和全部source bookend。每个artifact≤4MiB；整体固定有限输出在16MiB内；worker成功前对已写文件逐个检查4MiB上限并累计字节，加上结果JSON精确尺寸，另保留1MiB供末尾回执。此为写后前缀预算门，不是内核全目录实时quota；最终归档再次核实实际总量。原始工件与JSON为私有，公开只发源码、证明与去数据化聚合。

journal在每个三调用逻辑组前后flush+fsync，位于性能窗口外。若native进程异常退出，只能从已确认组给出调用下界及下一组最多3的上界，不能把BEFORE当完成或伪造0调用。失败保留原目录/前缀/成本，停止该链；无自动覆盖、换key或预算放宽。

0新模型加载/forward/训练。两条已暴露B局部记录不是独立评价数据，不构成全部2520个物理prior块，也不自动证明全局求解或物理去中心化速度。
