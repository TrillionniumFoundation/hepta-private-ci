# 直接在 HIA 执行二阶表示训练与递推解码

[先行方案](CONTEXT_PLAN.md) · [全参数入口](context_train.hepta) · [只更新输出的构建](context_head.py) · [宿主参考](context_reference.py) · [原生检查](context_checks.py) · [逐位结果](context_checks_result.json)

## 运算

使用 $A,C,B$ 三张 $V\times D$ 的 binary64 表。给定前两个符号 $(p,q)$，取 $h_j=A_{pj}B_{qj}$，分数 $s_k=\sum_j h_j C_{kj}$。生成时取最高分，平局取最小符号。将新符号追加给 $q$，形成下一对。没有教师调用和宿主侧的逐步控制。原生入口从输入状态读权重，训练完才开始生成。

每个样本使用平方误差的一半。令 $r_k=s_k-1[k=y]$。原生程序计算每一个输出行的 $r_k$ 后，用旧行累加 $z_j=\sum_k r_k C_{kj}$，再用 $r_k h_j$ 更新这一行。两组位置向量的梯度依次为 $z_j B_{qj}$ 和 $z_j A_{pj}$，两者都用更新前的值。学习率 1/32。仅更新输出的对照编译时去掉两组位置更新和相应梯度积累。宿主参考先将梯度写入另一组数组后统一更新，三个矩阵各 591 个坐标的差分最大绝对误差均不超过 $2.41\times10^{-12}$。

## 消息格式

前五个小端 u64 字为 V、D、样本数、生成长度和 $256p+q$，接着依次是 A、C、B，最后是每条示范的 $256p+q$ 和目标符号。0≤p,q<V，V 取 2 至 64，D 取 1 至 16。训练帧不超过 65,536 行，生成不超过 1,024 步，$VD$ 乘二者之和至多 2,097,152。所有输入权重和更新后的参数均须有限且绝对值至多 4。输入、输出和临时区互不重叠。

输出为三张新表加 G 个符号，共 $24VD+8G$ 字节。临时区再多 $8D$ 字节。两个位置表的行偏移分别打包在低、高十六位，因为一行最末坐标的偏移最多是 $24VD-8\le24568$。程序不把不合法的高位截掉。返回 0 表示成功，1 表示尺寸、容量或工作量超限，2 表示输入域错误，3 表示更新超界。失败保留输出原值，临时区不作此承诺。逐项检查时以最先发现的错误为准。入口采用[已核对的有符号算术](SIGNED_MATH.md)，没有宣称原生硬件向量浮点指令。

## 复验

两个镜像均由同一自举编译器各自编译两遍，[全参数](context_build.json)和[固定表示](context_head_build.json)均无降级。每个版本有效帧 154 个，含 144 个随机帧、次正规数、最大记号和最大行数。另测 45 个输入与更新拒绝用例，107 个截断和容量拒绝。有效帧同时复验训练中断重启和丢弃训练对后独立生成。两台机器上宿主计算的输入输出摘要一致，ROG 上原生返回与参考逐位相同。这些是实现正确性检查，不判断模型是否学到了未见组合。

~~~sh
python3 -B signed_build.py "$HEPTA" "$work/hia/native-compiler" "$PROBE/hia_residual_probe.py" "$BIN64" "$work/cp" context_train.hepta
python3 -B context_head.py "$HEPTA" "$work/hia/native-compiler" "$PROBE/hia_residual_probe.py" "$BIN64" "$work/readout"
python3 -B context_checks.py "$work/cp/kernel.so" "$work/readout/kernel.so"
~~~
