# 端点控制、共享矩与 Charpoly 验收的独立审阅

## 结论与阻断范围

解析控制公式、PMP 符号、共享流的数学推导，以及可信行统计量的有理数合并判定均通过源级审阅。文档明确区分了指定模型下的最优参数场与历史 checkpoint 恢复，也正确限定了 binary64、单进程参考分片和未测量 LLM 质量/物理去中心化的范围。

**新发现是数值实现缺陷。** 当前 AffineSharedPath 在 M=10^-8 或 10^-10 的纯缩放上会返回错误终态，甚至错误控制方向。因此不能把“任意正尺度的数值接口已经闭合”作为结论。这不否定解析定理，不否定已冻结的受限测试结果，也不影响已独立验证的 native Charpoly 算术。可以持久化已有研究证据，但应同时保留这些失败案例，或者先修稳定评价式。

Charpoly builder/runner 没有目标或候选 oracle 退化。两项禁止 witness 的负控建议加强为指定拒绝阶段；已提供独立 runner 提案。

## 审阅与执行证据

- 端点控制源：Git blob 4190cd952b43ef20fd1cf0bbfbb5f75ee1b8a070；SHA-256 afd77d245ff2bce72afc1059dfa381de3640fd53da27ed9bba92020d641c5374。
- 父任务冻结 17 tests / 4 个独立 RK4 场景回执：dcc909bbbbea98bac67becc1809bbb9a5313924d。源执行前后摘要一致；本文没有重跑这 17 项。
- 主文档：2368d500602b23c142c28cea528a4a4015486ab2。
- 共享矩源、6 tests 回执、文档：9465b421533286a9525fcaedab579e2b590cd913、e483abcd92c26eea1cf124001c4c431570974cdf、d5379660bca22569806bc29971e2345cfdff4d00。只做静态审阅，没有重跑这 6 项。
- 在 executor 离线前，实际执行了 11 个新增数值边界调用，结果保存在审阅 artifact 91c376126a93f1cb31fba61fd792050e9e3a2d37。该 artifact 明确是根据成功工具输出转录的观察值，不伪装为恢复了离线文件的原始字节。
- Charpoly fixture 独立重新生成检查：88fda04717975e608021dd7610bd118be43337cd；这不是 native 执行回执。

## 1. 控制模型的数学内容正确

齐次单端点模型逐时消去满足 Kh=0 的冗余控制后，最小范数矩阵为 A=hdot h^T/||h||²。写 h=exp(z)u，能量成为 1/2∫(zdot²+||udot||²)，因此径向对数与球面最短弧分别恒速，给出 [log²(r1/r0)+angle²]/(2T)。代码的 rank-one A、costate 的负号和完整 F(t)=R(bt) exp(t[[a,b],[0,0]]) 一致；不是把另一输入也独立映射到其自己的目标。零端点、标量符号和反向平行多解的处理正确。64eps 的近共线近似阈值已明确披露。

标量 affine 单端点模型消元后的度量是 dh²/(1+h²)，z=asinh(h) 把它化为欧氏能量。代码的 a=v tanh(z)、b=v sech(z)、p=-v sech(z)，以及完整共享流 M=cosh(z)/cosh(z0)、c=sinh(vt)/cosh(z0)，符号和时间尺度正确。

指定整个共享 affine 映射时，r=1/M、q=c/M 给出上半平面双曲度量。D²/(2T) 的全局最小能量及文档的 hyperboloid 路径正确。单端点优化终态 M 后恢复 asinh 解也正确。这些是对明确动力学和能量准则的构造，不建立一般 Transformer 的参数唯一可辨识性。

## 2. F1：共享纯缩放的消去误差会产生错误正负号

实际调用 from_flow(M,0,T=1) 后：

| M | flow(T) 返回的 scale | control(T) 返回的 a |
|---|---:|---:|
| 10^-4 | 0.00010000000474974513 | -9.210339411765048 |
| 10^-6 | 9.997165761888027e-7 | -13.823813682678312 |
| 10^-8 | -7.450580596923828e-8 | 抛出 positive scale lost 错误 |
| 10^-10 | 1.9073486328125e-6 | +24.0 |

纯缩放的精确答案应为 M(t)=exp(t log M)，a=log M，b=0。例如最后一行应有 a≈-23.025850929940457。该行既没有拒绝，也没有满足所请求的终态。

原因是 M(t)=cosh(sD)-gamma*sinh(sD)/sinh(D) 在收缩终态减去两个大而近等的数。文档虽已披露消去限制，仍需把这一具体失败保留，不能以已过的 moderate-range 测试覆盖它。

**等价稳定式：** 令 u=t/T、D>0，

    M(t) = sinh((1-u)D)/sinh(D) + M_final*sinh(uD)/sinh(D)
    c(t) = c_final*sinh(uD)/sinh(D).

两个 M 项均非负，消除了上述灾难性相消；端点也直接恢复 M_final。对 0≤a≤D，可用

    sinh(a)/sinh(D)
      = exp(a-D) * [-expm1(-2a)] / [-expm1(-2D)]

避免大的 sinh 中间值。导数和控制必须同步改为该等价路径的稳定表达，不能只修末端返回值。D=0 保留恒等分支。以上是代数等价修复方向，本文尚未执行修复后的完整实现。

## 3. F2：能量与时间的运算次序存在可避免溢出/下溢

实际使用 x=1,y=2 的齐次模型：

- T=10^-308 时，正确能量约 2.4022650695910073e307，现代码对 rate**2 先平方，抛出 OverflowError。
- T=10^308 时，正确能量约 2.402265069591006e-309，现代码返回 0。

标量 affine 的 0→1 也出现同样问题，正确数值分别约 3.8840969994784804e307 和 3.88409699947848e-309。Shared affine 的 scale=2、T=10^308 由于先计算 2*T 而返回 0，正确能量仍约 2.402265069591006e-309。

可避免先平方 rate 或先形成 2*T；例如在相应 rate 可表示的范围内，用 0.5*rate*(rate*T)，或者以端点位移与除以 T 后的量相乘，并对最终可表示性明确报错。多个非负能量项应先各自乘 0.5 再相加。

另有静态确认的时间次序问题：Shared.flow 使用 distance*time/horizon，会在正确的归一化时间 t/T 有限时先溢出 distance*time。应先计算 u=t/T，再求 s=D*u。该额外例的工具调用因 executor offline 没有执行，本文不把它列入 11 个实测案例。

## 4. F3：单端点 affine 完整流有可避免的中间溢出

实际 from_endpoints(1e200,-1e200,T=1).flow(1) 抛出 math range error；真实终态完整流为 M=1、c=-2e200，两者都可用 binary64 表示。问题来自先计算 sinh(vt)，再除以巨大的 cosh(z0)。

可对 cosh 比值和 sinh/cosh 比值做带符号的对数尺度评价。例如对 w≠0：

    log|sinh(w)/cosh(z0)|
      = |w|-|z0| + log(-expm1(-2|w|)) - log1p(exp(-2|z0|)).

最后恢复 sign(w)，并把真实的最终范围溢出与中间表达式溢出区分开。此处也不把等价式当作已执行修复。

## 5. 共享端点矩的精确部分通过，但 float 接口要区分不可达与不可表示

可信原始行形成的 Vx、Vy、C 检查、M=C/Vx、c=(Sy-M*Sx)/n 和完整残差平方和均正确。Vx=0 的单一输入退化分支正确；同输入不同目标被拒绝；Vx>0 时 E=0 且 M>0 才属于可达共享 scalar flow。合并保留完整 ID 并拒交集，契约摘要只绑定声明。文档明确不声称多个物理节点、隐私或常数通信字节；这与代码一致。

但存在一个静态的错误分类边界：精确正比例 M=1/10^400 转为 float 会得到 0，随后 from_flow(0,...) 抛 UnreachableEndpoints。这不是数学上的不可达。两行 (0,0)、(1,1/10^400) 已给出精确可达构造，失败只是 binary64 的系数表示范围。应在有理→float 边界保留 exact M>0 的判定，把下溢/上溢归类为 numerical range unresolved，避免把“参考算不出来”说成“端点不可达”。此条没有追加运行测试，来自冻结源码的直接追踪。

## 6. Charpoly builder/runner：原目标与 oracle 保持完整

审核 pins：builder b60350655eb7cdf014bf7b7911427138fc5f4407，runner be894e479da5817f299e5fcb59e7f6ea82327c84，manifest 618e0831dfbea1914038ca63cd6234d92f88be4b，旧 checker df20240e3319de4e388280f6cb5013b056258ecd。

在独立目录实际重新执行 builder，产物 manifest 与父任务版本逐字节相同，SHA-256 为 3219153d3d943cf874c36109950007470c72bd3c59cc6f1abfc119d608e51bf9。五组正输入只改变 profile、移除 exact_psd、重绑 packet SHA。原 contract/prior/config/central_rows/sample IDs/G/RHS 和 candidate 文件全部保持不变。重新生成 bundle 的 SHA-256 为 223a56dcd72d2411fa19b1b2daf9844e303801f5c4d95a8b634963c7c685dae5。

Runner 只替换旧 profile 检查，其余 17 项公共 checks 保持，包括完整 candidate、原矩、绑定、精确残差/误差/变化平方及两个预算；新 admission/rank/prime-count/witness-presence checks 正确。binary SHA-256 在运行前后核对；source_commit_claim 明确仍需独立构建回执来关联源码与二进制。这次审阅没有运行 native binary。

六项负控已约束 stderr 阶段。forbidden_exact_witness 和 forbidden_null_transform 目前只要求 exit 1 和空 stdout。建议采用提案 runner 396c9d968a5a4dc4bf7a6c43e0eab1a1991de270，为这两项增加“charpoly profile does not accept PSD witness fields”阶段检查；原输入和 manifest pin 不变。该提案已持久化并重新读取确认存在，但尚未由本审阅执行，未修改任何 branch ref。
