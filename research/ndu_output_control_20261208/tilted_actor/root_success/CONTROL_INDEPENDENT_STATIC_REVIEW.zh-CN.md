# Root-success D4 native 接口的独立静态审查

最终审查对象 `root_success_paired_gradient_v1.py`：
`f1734a9aaae0de65b175a6b786e9f28f76a97ed607cc18a40655af9f432087d6`。
本审查全文阅读初稿 `aa4fa84f70332fbd0e842bc256f327ee1138ff620c3febc6d18943df1b4de0ee`，
核对其调用的固定 q/multiplier 源码，并回读两处窄修后的完整接口。
只进行文件阅读、哈希与 AST 检查；没有 import Torch、随机采样、native
generation、optimizer 或 provider 调用，没有修改任何 candidate 源码。

## 1. D4 root 与数学目标一致

固定 q 模块 SHA 为
`4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9`，
固定 admission/multiplier 模块 SHA 为
`e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700`。
q 的 D 角色每次抽四个完整 iid 数据案例，每个案例两条 active 完整路径；
`sample_q=fsum(X_1,...,X_4)/4`，RAW_D 是四个正确 q surrogates 的平均梯度。
因此将这一整包声明为一个 batch-root 后，`E Xbar=q`、`E Dbar=grad q`。
Xbar 与 Dbar 可以相关，接受 `Bernoulli(Xbar)` 后返回 `-Dbar/Xbar` 恰好是
root-success lemma 的接口；不需要旧 A12 normalizer。

当前源码只打开 QUALIFICATION 数据角色、固定 public content schedule，
并绑定实际 Kaggle 数值环境和不可变 base-source。它没有调用 actor、critic
或 STOP 策略，没有证明动态策略下的全 generator 梯度。
成功数值在 `torch.no_grad()` 中除以 Python canonical mean，分母没有被
再次求导。接受概率从 canonical X 得到，不能被 CV surrogate 或梯度替换。

N-cap 全失败返回整个零向量，对应 `grad Phi_N(q)`，其中
`Phi_N=sum(n=1..N)(1-q)^n/n`。未截断版本估计 `grad log H`；当前源码
没有实现独立几何 M，因此**不估计原 H 梯度**。完整 condition 和输出文字
对此已明确，不能把它加入旧三臂实验而继续沿用旧 objective 身份。

## 2. 两项已闭合的执行前修正

初稿依赖旧 `verify_packet` 后直接使用 `receipt.sample_q`；旧 verifier
会验证完整 X、D、文件树等，但没有独立重算 sample_q。固定 producer 确实
生成正确均值，因此这不是已发生的数值错误。最终稿在接受前新增 D 角色、
完整 condition、X 长度 4、receipt X 一致及 `value==fsum(X)/4` 的独立门。
这关闭了新接受函数对一个未单独重核 receipt 字段的依赖。

初稿 counter 为 `estimate_index*max_roots+attempt`。跨估计改变 cap 会
发生计数器重叠，例如 `(index=1,N=2,attempt=0)` 与
`(index=0,N=3,attempt=2)` 都得到 counter 2。最终稿改为固定 stride 12，
并检查最高 slot `<2^63`，不改变 frozen q 的 seed 函数。不同 estimate
index 现在具有不重叠的 counter 区间；同一 index 的不同 cap 保留同一
prefix，不能作为两份独立重复实验。正式协议仍须给本 study 分配独立的
study_seed/逻辑 index，不能把旧实验相同 seed/index 的路径重新叫 fresh。

原稿、diff 和修正说明保存在
`preexecution_review/issue-001-mean-and-counter/`。最终修正没有改变 q、
multiplier 或原 qualification 的字节与历史证据。

## 3. 随机流、停止与全部成本

每个预注册 root 预先列出一个 data stream、八条路径各自的 core/emission
streams，以及独立角色的 acceptance seed。接受 seed 不包含 model、
target 或 X；实际返回的 frozen D plan 与预注册列表逐项比较。
`exact_float_coin` 将保留的 binary64 值转换为 `numerator/2^bits`，以新
local Random 实例的整数 bits 作阈值比较。它消除了额外 uniform-float
阈值量化；有限 PRNG 的独立性与 native 理想实数无偏性没有被证明或冒称。
`X=1` 时 bits=0、draw=0，仍必然接受，符合边界律。

第一份接受 root 后不调用未来 D；未尝试 suffix 是预先声明的 stopping
law，不是删除失败样本。之前每份 rejected D 的完整模型快照、数据、
媒体、RAW_D、随机流和 acceptance coin 都保留。最终 actual_counts 对
**全部已完成 root**求和。任何 q、文件、验证或数值异常都进入失败路径
并重新抛出，不会转换成 Bernoulli 0 或 N-cap zero。

必须区分 batch-root 与单 pair-root：长度 h 的 schedule 下每次 D4 root
是 4 个数据抽样、8 条带图轨迹、8h 个 core transitions、32 个媒体文件。
理想 `q>=2/3` 时 expected root 数至多 3/2，因此 expected transitions
至多 **12h**；N-cap 的 transition 硬界为 `8hN`。不能把单 pair 的 3h 界
直接写到本 D4 接口。wall time、峰值内存、存储和 export gate 仍须独立
的正式 envelope；max_roots<=12 本身不提供 600 秒或字节数保证。

## 4. None、完整状态与结论边界

成功时完整保留 frozen D 的 None 分量；在数学向量解释中它们是未连接
参数的零导数。全失败 cap 则对所有 requires_grad 参数显式构造零张量。
这两种结构对 Adam 的 state 更新行为不等价，源码已明确新 cap 约定，
且没有 optimizer 调用。以后接训练时必须预登记如何处理 None/zero，
不能声称继承旧 optimizer 语义。

成功路径最终再验证 model/source/data/runtime condition、全局 Torch RNG
和 `.grad is None`。梯度成员、CPU FP64、无图及有限值也有门。异常时保存
失败 prefix，不能把没有完整 RESULT 的 root 计入成功估计或恢复后重抽。

未发现最终静态接口中的数学或计数阻断。这个结论不等于 new native
qualification 已执行：真实随机流与 codec law、整个 D 的理想一阶条件、
二阶矩、实际 resource envelope、完整原任务留存仍需相应独立证据。
本源码是 fixed-schedule log-H batch-root 后端；general beta、正流递归、
原 H 的独立 M 后端、dynamic actor/full-generator 接入均不在本次通过范围。
