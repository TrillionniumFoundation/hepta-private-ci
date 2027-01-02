# 原 FIELD 到普通紧凑表的等价转换规格

状态：设计稿；尚无提取运行、紧凑表字节、R14 ODE 或目标资格。根节点已允许设计独立预处理，不授权在未冻结源码前执行。

## 1. 输入身份与适用前提

只接受原 FIELD SHA256 46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6 的完整字节。其完整 Git 原件保持不动。固定来源包括原全域资格与 0228cd6c93ed20e04e308b8fbbef1cf8eaf877e2 的独立保存算术审阅；后者确认157叶连续覆盖、原313尝试及156失败均保留、原最大误差小于2e-13。这些是继承的先验来源，不是提取程序的新数学发现。

预处理先核完整字节数与SHA，再作严格JSON解析（拒绝重复键和非有限常量）。原生数值语义与 e3dbd647 的 variance_core.financial_field 相同：原 float 通过 Fraction.from_float 保持其实际 binary64 值，int 保持精确值，已有合法有理字符串按Fraction解释，拒绝bool/复数/自定义Real对象。紧凑表使用精确有理字符串，不把原十进制文本另解释为不同实数。

## 2. 数据结构

schema建议 hepta.hcsn.fixed-hx-compact-pieces.v1。根对象包含：

- 原件完整SHA/字节数、来源固定commit与path、提取源码SHA。
- degree=20、domain=[0,16]、patch_count=157、status=accepted。
- delta_g 为原 maximum_error 的同一精确值；不替换成未绑定的新界。
- 每叶原顺序 index、left/right 精确值、accepted状态。
- 左右节点的实际value精确值；若原数值为float，另保存little-endian binary64十六进制。
- 原19个q_coefficients的精确值及其原float字节（若适用）。
- 下面确定性提升得到的21个coefficients。
- 完整原error_terms对象的数值精确提升，保留所有项名和total；节点value误差来源若不在error_terms内，也按原结构保留必要标量，不能自行删减原总误差的构成。
- 资格来源的身份、只读保存算术结果SHA、提取前后原输入与输出回读身份。

冻结前须从原件列出实际所需键，而不是实现时假定不存在额外资格条件。紧凑表只含普通JSON数字/字符串/数组/对象，没有代码、压缩容器或对象反序列化。

## 3. 点对点等价

对叶[l,r]，t=(x-l)/(r-l)，原连续端点形式为
P(x)=L0+(R0-L0)t+t(1-t) sum(j=0..18) q_j t^j。

初始化a0=L0，a1=R0-L0，其余a_j=0；每个q_j加入a_(j+1)、减去a_(j+2)。所有操作用精确Fraction。于是对全部实数t，sum(k=0..20)a_k t^k 与原表达式代数完全相等；不是只在节点相同。特别 sum a_k=R0，a0=L0。相邻叶共享的精确端点值必须相等，完整覆盖必须首端0、末端16、无缺口/重叠、正宽度，仍遵守原dyadic几何。

预处理将紧凑输出写入、fsync并读回，独立从原endpoint+q再次提升，逐叶逐项核对：边界、两节点、19q、21a、完整误差项、delta_g和157叶身份。总最大total必须等于delta_g且delta_g≤1e-12。表内coefficients是冗余核对字段；消费端重新作上式精确提升并要求相等后，才建立不可变tuple的运行表示。不得依赖外部dict别名。

沿用原 FIELD 总误差可得 |P-g|≤delta_g；包括原数值求值项在内的总和只会更保守，不因此改变理想g。预处理不宣称给出了更小误差。对同一L终值做饱和，得到相同 b_{P,c}=c+epsilon(P-P(L))，所以既有金融ODE接口所接收的实函数完全不变。原g的单调性是独立已证结构性质；P仍不必单调，安全界保留2epsilon delta_g余量。

## 4. 费用与失败

一次原件完整读取、一次严格解析、157叶提取、157次提升、一次写入和一次输出回读、一次原件后验SHA；独立回读核对的第二轮提升单列。所有attempt/completed和字节量分别记录。0金融oracle、0新FIELD建场、0ODE、0目标求根、0参数写入。

输出上限512KiB、单进程CPU/内存/墙钟上限与正式转换脚本一同冻结。若证据、结构、精度或大小门失败，保存已完成前缀并拒绝；不压缩数据进source，不拆原件为若干块在Colab解回大文件，不提高正式总包或单文件限制。预处理原件与审阅文件需持久保存后，才可构建正式输入manifest。

## 5. 云端身份链

Colab输入manifest声明的对象是该普通紧凑表、它的预处理回执和必要公开证明/观察原件，而非完整6.8MB FIELD。每个实际文件必须独立满足4MiB、总和8MiB、manifest128KiB、ZIP_STORED包9MiB的正式CPU600约束。应保留外层认证Contents传输的原始manifest、archive、before/after attestation与账户/请求绑定，不输出凭据。

科学进程核对compact实际SHA、原FIELD SHA与转换源/回执身份；同时重新核对全部代数提升、连续性及误差前提。它并不伪称再次读取了原FIELD。原件全量处理发生在已归档的独立离线预处理，费用也在该阶段。运行产生的任何工作文件与单个归档仍遵守4MiB限制，不以该转换规避总存储/总包限制。
