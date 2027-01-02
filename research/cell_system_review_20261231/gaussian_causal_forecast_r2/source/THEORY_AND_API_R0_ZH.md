# Gaussian 原状态上的因果只读 forecast：R0 源码与契约

## 1. 已读的真实入口与当前缺口

本次检查固定 `TrillionniumFoundation/hepta-private-ci` 的提交 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。完整读取 `hia/gaussian_pairwise_frame.hepta`（68,108 B，SHA256 `522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4`）、Neuron frame codec/native wrapper、底层 HIA native wrapper，并核对两个 crate 的注册和 toolchain 模块表。这条 Gaussian 路径实际只有 seed 与 step。Phase 的 forecast 类型属于另一种模型，不能用作 Gaussian 的入口证据。本结论只覆盖上述固定提交及读过的模块，不推断后来并发主线的状态。

原完整 frame 的 offset 136 是**消费该帧最近一个观测之前**的预测；offset 128 是该观测的 conditional normalizer，非累计证据。原 seed 在这两个位置分别写 1/2 和 1。原 step 拒绝输入 cursor=64。读取 cursor=t 的旧 offset 136 不能获得给定 x[1:t] 的下一观察预测；通过伪造 x[t+1] 调用 step 也不是因果只读接口。

本候选是新的独立 packed module，未改原 Gaussian 程序、Rust 活动注册、build allowlist、已有 owner、任何历史实验或二进制。当前只有源码物化和静态检查。官方解析、编译、VM、native、参考算术执行、新采样及 owner 采用均为 0。

## 2. 概率时标与计算

令 t 表示已消费的观察数。完整联合质量记为 m[-,i,j]、m[+,i,j]，i 和 j 分别是 p、h 的 33 个节点，顺序为 i*33+j。理想数学定义使用条件在 x[1:t] 上的联合后验；实际输入保留原 frame 中的全部 2,178 个 binary64 位模式。

当 t=0 时，预测潜符号质量保持两平面不变，**不施加 hazard**。当 t≥1 时：

    r[-,i,j] = (1-h[j])*m[-,i,j] + h[j]*m[+,i,j]
    r[+,i,j] = (1-h[j])*m[+,i,j] + h[j]*m[-,i,j]

下一观察为正的概率是

    q(t+1) = sum(i,j) [p[i]*r[+,i,j] + (1-p[i])*r[-,i,j]].

源码严格复用原 `gp_predict_minus`、`mul64`、`add64` 与 `gp_pairwise`。具体次序为先计算两个 predicted sign，再分别乘 p / stored complement，然后两项相加，最后对按 i*33+j 排列的 1,089 个项使用相邻二叉树、奇数末项原样携带的求和。未增加除法、重归一化、clip、Q24 投影或任何对参数/符号相关性的折叠。

原 step 的这一算式和整个 forecast 树与观察 x 无关。对于同一完整 model/state 且两者都正常成功，原 step(x=0) 与 step(x=1) 写入 offset136 的位模式均应等于此新入口的结果。这是源级等价命题；本轮预定资格不通过伪造未来观察运行旧 step。只利用已保存的 native_t1.offset136 检查原 seed 对应的一个历史输出，其余使用独立 Fraction 逐运算 RNE。

在 cursor=64 时，此入口允许只读预测第65个观察。它不创建第65个 frame，也不延长原 transition 的64步容量。原合法 u64 history 的最高位此时可以为1；代码使用独立 branch 跳过小 cursor 的 `1<<t` 检查，绝不执行移位64。sequence 为 u64::MAX 不妨碍一次只读查询；不能因此授予后续 transition 或 sequence rollover。

## 3. 新 ABI 与原字节边界

新 module 标识为 `gaussian_pairwise_forecast`，Core v9。唯一生产方向的入口意图仍是已有 `borrowed-buffers-u32-v1` 形状：f0(read source, mutable output, mutable workspace)。正式编译/链接接线尚未执行或安装。

| 区域 | 长度 | 内容 |
|---|---:|---|
| source[0:32] | 32 | `GPFCRV1\0`；u64 version=1；两个保留 u64=0 |
| source[32:1744] | 1,712 | 原 model 完整字节 |
| source[1744:19328] | 17,584 | 原 state 完整字节 |
| output | 8 | 正常成功时唯一 u64 LE 概率位模式 |
| caller workspace | 0 | 必须为空 |
| 内部 scratch | 17,424 | 先固定树核2,178质量和，再重用前1,089槽求forecast |

没有 observation 参数，也没有未来 observation 的 dummy/sentinel。model 与 state 各复制到独立内部 owned root，外部 source 只读。峰值显式内部 payload 是 1,712+17,584+17,424=36,720 B；这是 payload 界，不包括 allocator/header、编译器、解释器或进程内存。新输出为8 B，完整调用的外部 input/output 为19,336 B。

Core `gp_forecast` 返回0/10/11分别表示成功/输入拒绝/数值拒绝。f0 正常成功返回8；输入拒绝0xffffffff；数值拒绝0xfffffffd；其他内部状态0xfffffffc。所有输出写入发生在结构/数值检查完成之后。allocator trap 或异常终止即使留下某些字节，也不能作为成功。必须同时有正常原 native/child/outer 终态和验收输出。

输入 model/state 检查复用原 model guard、opaque tag 一致性、frame header/commit/reserved、cursor/history、全部2178质量的随t下界、原scalar字段范围和固定树归一化门。最终新读出要求正常正数且≤1；不使用旧 step 的 `1+16384 ulps` 上界给新概率接口放宽定义，也不裁剪。下面证明该较严输出门在既定源层 RNE 条件下不会排除通过前置门的正常计算。

## 4. 正常性与单位区间

记 u=2^-53。t≤64 时每个质量至少2^-960。原 model 的 h、1-p 都至少2^-11，p、1-h 至少1/2，且 p≤1-2^-11。最小串联乘积涉及质量乘hazard再乘emission，两次RNE后仍大于2^-983；远高于最小normal 2^-1022。相加无相消。model complement 检查中的相减结果也至少2^-11。因此本路径在这些域条件下不依赖 subnormal 处理。

设 S 是输入2178个浮点值的精确正和，T 是原固定树的RNE和。树最多12层，前置门等价于 T∈[1-2^-40,1+2^-40]，所以

    S ≤ (1+2^-40)/(1-u)^12.

p≥1/2 保证原 `RNE(1-p)` 的 Sterbenz 精确相减；h 的 complement 虽可能舍入，其 `h+hn ≤ 1+2^-54`。t>0 的每项经过最多四个局部乘加舍入，forecast树最多11层。因此

    q_hat ≤ (1-2^-11) (1+2^-54) (1+u)^15 (1+2^-40)/(1-u)^12 < 1.

最后严格不等式可用 `(1+u)^15/(1-u)^12 ≤ (1-u)^-27 ≤ 1/(1-27u)`，再保守控制其余乘子小于 `1+2^-38`。于是 `(1-2^-11)(1+2^-38)<1`。t=0 少了hazard运算，使用同一保守上界仍成立。这是以正确RNE和已列输入范围为前提的数学证明，不是对任意软件浮点代码/后端的全域证明。

## 5. 与连续law、D5和Q16的关系

本 API 首先计算有限节点 model 与保存 state 的数值函数。未因新增入口而改变 continuous-to-grid 的次数条件或输入资格。对既定 D5 hazard mixture、固定规则与单次权重RNE recipe，已保存映射的源层条件界在 t=0..4 的下一观察概率上给出统一绝对界：

    53176125677117479943179517 / 170141183460469231731687303715884105728
    ≈ 3.125411766603379e-13.

要将该界用于本 API，必须先确认输入是同一 recipe/full-model 与真实因果 state，且新源码调用的运算和树等价并经实际native资格；本源码包没有完成后两层的执行。旧 mapping 仅实际构造7个fixture，不等于54个选择参数的全部新native模型；新机械面板也只用既有uniform model的3个真实状态。

连续law与有限节点law不在任意参数事件上等价。允许的相对比较对象限于已列的终态符号、未来观察词、p/h/ph或具有明确非负 Bernstein 分解且逐项受控的函数；不能把任意节点子集或含相消的非负多项式纳入同一相对界。有符号函数需独立绝对界。

T64之后一步forecast的似然次数是 p≤65、h≤64；hazard-only线性tilt再使h≤65，理想33点一维degree65条件足够。这个理想实数说明不自动提供新T64执行精度或原生资格，也不承诺p²等额外功能。

Q16转换是另一独立接口。原1705动作的半格余量与上述条件界之间的严格桥接已由根节点另行只读验证；此新入口不输出Q16、不继承该转换器的native成绩、也未在实际行动路径中装配。

## 6. 数值校验不能授予当前owner身份

`model[32:64]` 在原格式中是opaque tag，不能认证完整model。frame解析和质量和门也不证明可达历史。面板特意包含“修改一个合法weight位但保留同tag”的数值案例：已有state上的forecast不读取weights，因此它仍可得到原数值；完整model SHA和请求SHA必须变化。这是内容绑定必要性的反例，不是受支持的模型编辑/采用。

新只读操作不改输入历史、generation、sequence、前帧digest、normalizer、旧forecast或2178质量；不为已有state重置计时、不重新计一次外部观察。每次调用和确定性重放均消耗新的本地计算成本；旧执行成绩或旧cost receipt不能替代本次调用。

## 7. 固定最小数值面板与执行前状态

四个输入从固定提交完整base64读回，与本地原件逐字节相等。三个状态是原uniform/all-minus native history的t=0、1、64捕获，不是新采样。加3个明确标为非历史证明的表示用例：t1 sequence=max、t64 history高位、合法weight改一bit但tag不变。共6正例，各重复2次，预定12正native调用；34个明确拒绝各1次，共46次。独立参考用Fraction直接RNE和同一固定树拓扑，未复用Core significand算术。

完整列名与位改动在 `materialize_panel.py`。拒绝后output/workspace必须保持原sentinel，全部source输入前后字节必须不变，正例重复输出精确相同。无unsafe alias调用：当前Rust底层以合法不重叠借用为前提；其注释不是原生raw-pointer alias检测器。本轮不向未证明支持的原入口注入重叠指针。

目前面板构造器、参考和新HIA均未数值执行。正式官方toolchain、完整环境/外层、精确新native artifact与原终态保管应在启动前再冻结审阅。固定输入与候选先通过源层审查，不因旧原件正常、SOURCE manifest或本文件中的计划计数而提前记录PASS。
