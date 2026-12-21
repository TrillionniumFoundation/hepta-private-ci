# 当前 NDU 参数的 HIA Q16 原生接线：源算术证明及实际值对照边界

本包作者只做源代码、不可变 JSON 和纸面推导。没有执行 HIA verifier、解释器、编译器、GNU ld、native 函数、模型、codec 或新的有理参考搜索。下述 Core 与 runner 是待 ROOT 审查并独占执行的新任务；原失败和 UNKNOWN 均保留。

## 1. 实际接线对象

当前研究的隐式配置是
\[
 F(u)=\frac98u+\frac1{64}u^3,\qquad
 C(X)=\mathbb E X-\frac14\operatorname {Var}(X),\qquad R(X)=F^{-1}(C(X)).
\]
旧 Q16 原型的三次系数为 \(1/32\)。本包不使用旧期望结果为新核作验收。新 Core b30078348c9d168a693dba1440457c2f2a08f727 仅换当前三次项所需三个整数常数及模块、导出名称；完整反向 JSON 关系保存在 CORE_RELATION.json。十五个固定输入包括旧十四个原输入和当前解析半值 \(F(1/2)=289/512\)，新实际输出仍为空。

真实 codec 的联合质量是 \(\sum_mq_m/8+\min_mq_m/2\)。深度 \(d=0,1,2\) 的原费用是 \((8+5d+1+1_{d<2})/64\)，即 \(10,15,19\) 除以 64；实际树先产生四个输出，再允许至多两次 refine。该质量、费用及原终端 Q32 ties-to-even 都没有搬进 Q16 Core。真实值对照读取的是已经扣费且已 Q32 量化的原局部叶值，不能再次扣费。

本核只接受 \(p,a,b\in\{0,\ldots,Q\}\)，\(Q=2^{16}\)，对应两点分布
\[
 \Pr[X=a/Q]=p/Q,\qquad \Pr[X=b/Q]=1-p/Q.
\]
输出是无符号整数 \(\lfloor Q R(X)\rfloor\)。这是 floor 输出，不是 Q32 RNE，不是原 Q80 区间结果，也不接受负净收益。先前有符号合法域的数学扩展不自动扩展本 unsigned ABI。

## 2. CE 商余数的精确恒等式

定义
\[
 S=pa+(Q-p)b,\qquad N=p(Q-p)(a-b)^2,\qquad D=4Q^3.
\]
直接由两点方差，
\[
 C=\frac{S}{Q^2}-\frac{N}{4Q^4},\qquad QC=\frac SQ-\frac ND.
\]
写 \(S=Qs+s_r\)、\(N=Dn+n_r\)，\(0\le s_r<Q,\ 0\le n_r<D\)。将第一余数乘以 \(4Q^2\) 后，两项共享分母 \(D\)。若 \(4Q^2s_r<n_r\)，整数部分借一；否则不借。Core 的 ce_floor / ce_remainder 恰好满足
\[
 QC=c+\frac rD,\quad c=\lfloor QC\rfloor,\quad0\le r<D.
\]
这里没有把 \(QC\) 向下近似后再求根；根比较同时使用商和余数。

所有中间无符号算术均在 u64 内：

- \(S\le Q^2=2^{32}\)；两个乘积分别非负且不超过该上界。
- \(p(Q-p)\le Q^2/4\)，\((a-b)^2\le Q^2\)，故 \(N\le Q^4/4=2^{62}<2^{64}\)。
- \(4Q^2s_r<D=2^{50}\)，两个余数的绝对差小于 \(D\)，即使未被 select 选中的 \(D-\lvert4Q^2s_r-n_r\rvert\) 也在 \([1,D]\) 内。
- \(X\in[0,1]\) 给 \(\operatorname {Var}X\le\mu(1-\mu)\)，因而 \(0\le C\le\mu\le1\)。于是整数部分减法和必要的借一不会下溢：若借一但 \(s=n\)，则 \(QC<0\)，与前述非负性矛盾。
- 对参数作有界检查后才进入 body；不合法 u32 参数走原 bounds trap。trap 是终止进程的原 native 合同，不是可恢复异常或 cleanup 保证。本次固定 native 菜单不调用非法输入，不能把纸面 guard 证明写成已观察的 trap 测试。

## 3. 当前三次项的精确比较与十六位构造

对试探整数 \(k<Q\)，
\[
 QF(k/Q)=\frac{72Q^2k+k^3}{64Q^2}.
\]
令 \(A=72Q^2k+k^3\)、\(D_U=64Q^2=2^{38}\)。其商为 \(\lfloor A/D_U\rfloor\)，余数乘
\[
 D/D_U=Q/16=4096
\]
后与 CE 余数共用分母 \(D\)。因此 Core 的商优先、等商再比余数的 lexicographic 比较，精确等价于 \(F(k/Q)\le C\)。

\(k<Q\) 保证 \(A<73Q^3<2^{55}\)；\(k^2<Q^2\)、\(k^3<Q^3\)、线性项 \(<72Q^3\)，余数乘 4096 后小于 \(D\)。所有已生成 checked 运算均有上面的解析界，而不是依赖有限样本没有溢出。

\(F'(u)=9/8+3u^2/64>0\)，且 \(F(0)=0,\ F(1)=73/64>1\)。对合法 \(C\in[0,1]\)，唯一根 \(u\in[0,1)\)。从最高位到最低位的十六次单调试探，每次只有在 \(F(k/Q)\le C\) 时保留该位，最终给
\[
 F(k/Q)\le C<F((k+1)/Q),\qquad k=\lfloor Qu\rfloor.
\]
这是源算术层的证明；不等于整个 lowering、ELF 或机器码的独立 refinement 证明。实际固定菜单另用 Fraction 的区间二分而非 Core 商余数实现来构造参考值：18 个请求各 16 个比较，288 个搜索比较；不存在旧 \(1/32\) 结果的直接复用。

## 4. 三个真实局部记录的最小桥接

ACTUAL_LOCAL_MENU 固定 historical partial d082 checkpoint，同一 context 0 的第一个公开 child group、18 个成员，三种 law 各一个：continuous_q、fine64_q、legacy_hamilton16。证据链是 ROOT 正常接收 42e44bf0795ce7676421c8d5e733faa2bffb031a → 原 receiver INPUT d990dd7e294ff6f1254d36f19fc1417e7d0f3b10 → 原 producer manifest 2be88623376e58fc8d0260402ff728e26cc74b46 → assessment 597b3e1505a583a5c0638d0ac4e23f4a35e1c091。

这个 d082 点实际为 79/96，仍有 17 个原质量门未通过，thetaF=null。它是已正常接收、适合做原值对照的固定历史点；不是新 5f668 点，不是当前选择，不因接线成功改变资格。

对每个原局部记录，用全部 18 个保存的有理值及原始质量权重精确恢复 normalizer、均值、方差和 \(C\)，核其等于保存字段。核原 Q80 上下端的 \(F(L)\le C\le F(U)\)、原 polynomial 字段及宽度，不重跑原 80 步搜索。该组有真实 18 叶，不能为了适配三参数 ABI 而插入 binary 风险层；非线性递归不具有这种无条件结合律。

最小可执行桥接仅将已恢复的 CE 标量 RNE 到 \(m/Q\)，随后调用
\[
 \text{native}(0,m,m)=\left\lfloor QF^{-1}(m/Q)\right\rfloor.
\]
这次确定性 native 输入的方差为零。风险已在原 18 叶 CE 中计算一次；native 此处只验证当前 \(F^{-1}\) 组件。没有重新估计政策、payload、全局 NDU 或梯度。

## 5. RHS 量化误差是双侧误差

RNE 给 \(|m/Q-C|\le1/(2Q)\)。\(F'\ge9/8\) 给逆函数 \(8/9\)-Lipschitz，故
\[
 |F^{-1}(m/Q)-F^{-1}(C)|\le\frac4{9Q}.
\]
native floor 另有单侧 \(0\le F^{-1}(m/Q)-k/Q<1/Q\)。所以相对原根 \(u\)，
\[
 -\frac{13}{9Q}<k/Q-u\le\frac4{9Q},
 \qquad |k/Q-u|<\frac{13}{9Q}.
\]
**经 RHS RNE 后的结果未必仍是原根的下界。** 只有原二点输入不先改 RHS 的 native floor 保持该原输入根的下界。这是 N 的独立窄纸面意见补强的边界；N 没有审完整 Core，也没有运行任何核。

报告保存实际 \(k/Q-[L,U]\) 的有理区间；若用原 Q80 端点验证该误差包围，应显式带上其最多 \(2^{-80}\) 的区间宽度。解析误差界本身无需这个附加宽度；附加项只来自把未知原根换成已保存端点。

## 6. 真正的 API 与当前资产门

已读 Hepta a2bc7dd6d479ca667098b83bc4c9fcce87e92580：
hepta/hia_program.py fb3444ab00281af7770c5a101ee1091e2a44d983；
hepta/hia_program_native.py 21d8e71df98315ed5a9e33170db78ba23dbb6eed。

调用链固定为 verify_program → emit_program_machine → compile_program_machine(kind='shared') → ctypes 的三个 u32 参数/一个 u32 结果。精确 target 是 x86_64-unknown-linux-gnu。旧静态报告 3f16fd77550a7b14f5f09f677b7ea6cfc9ecc779 的 x86_64-linux 简写不满足 native.py 779 行的严格 target 检查；原报告保留，本包纠正。

compile 自身再次 re-emit 并比整个 image；所以外层一次 emit 加一次 compile 内部还有一次 emit，不能宣称内部只发射一次。固定 GNU ld 路径的 --version 与 link 是两个有界子进程，parent-death guard 使用同一已绑定 Python 的 hepta.hia_agent_exec。没有 LLVM、外部 assembler、模型依赖或解释器 fallback。原 API 返回 status=native_emitted_not_executed；只有后续实际 ctypes 调用及完整结果可增加本菜单的有限功能事实，不能改写原 build receipt。

安装中的完整 implementation hash 包含三十余个源文件、ABI 资源和实际选中的 native helper identities；两个 Python 源 pin 或 managed backend profile 文档 SHA 都不能替代它。ROOT 必须先给现有安装的 Python、package root、完整 runtime 文件清单、GNU ld 与实际 implementation 身份。此包不得寻找旧缺失路径后自行安装或换未经核版本。若安装不符上述 API 源，停止在准入，而不是改用别的入口。

## 7. Managed v8、直接 native 与独立证明子集

ROOT 正常读回的 managed manifest/backend/validation 分别为 066bd46ae5f32fb0cdca2e13d824b18d9f1a03f3、18a4af739b79f0b30cc0fb1a58bedcda7563df02、ae6feb715eee6bf8333a90a2f7dbbd5bd39e37c4。它们说明 v1..v8 Core、integer/bool scalar ABI、最多 128 导出、65536 stack frame、direct-linux-x86_64.v1 与 GNU ld。它们是 discovery 原件，不是本 Core 的 native 执行回执。本包选择已读直接 API，不能把其后运行冒称使用了 managed provider。

独立 supplied-ELF refinement profile 仅接受一个 unsigned acyclic 函数、最多 6 ABI words、64 operations、16 blocks。新核 284 operations、3 blocks；其 operations 超出该独立证明子集。64 不是整个语言或直接编译后端的全局 op 限额。managed 文档明确 canonical_core_to_machine_refinement=unsupported；本包不更改这点，不虚构独立证明通过。

## 8. 失败、历史与交付边界

- x230 job 1a1be0a1440-138b0-7f5 的 failed127 是旧 venv/bin/python 缺失；不能推断 HIA 语言不可用。
- x230 job 1a2948b4485-d253-393 仍按原记录 UNKNOWN；本包不重放，不宣称静默、回滚或没有副作用。
- 本新任务使用新 namespace、新不可变 Core 与菜单；模板缺 actual runtime 身份时不可启动。
- Python 捕获的普通失败保留已完成请求前缀、command logs、原异常和非零退出；native abort 或硬限额可能只留下已发布前缀，应以 ROOT 外部终态为准。
- 十八个有限对照通过也不证明全域机器 refinement、HIA 全语言正确性、研究全 DAG 已迁移、Q32/Q80 等价、模型训练改善、thetaF 或原 96 个质量门。

论文背景不承担实现证明。本文件的数值和域结论均由上述代数直接推导；源/API/实际数据事实使用 READSET 中的完整 Git 身份。
