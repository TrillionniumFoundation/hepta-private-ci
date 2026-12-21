# 实际 joint NDU 参数链：完整菜单与已定位的数值失败

## 当前结论

本轮真正运行了共享 827123 参数的四输出联合计算链。8 个训练 context 的全部菜单完成，原作业正常报告 exit 1 / COMPLETE_MENU_FUNCTIONAL_MISMATCH。216 项方向比较中 203 项通过、13 项未过；960 项原 actor 坐标比较和 24 项旧值比较全部通过。未通过的 13 项全部集中在 policy_b 的 e0−e1 方向：resource 的全部8个context，NDU的context1、3、5、6、7。

这是完整实际结果，不能写成“只有计划”，也不能写成“功能全部通过”。当前固定数值门未改变。只读独立接收正常 exit0 的含义是完整接收并确认上述失败；它不改变原功能失败判定。

## 实际执行身份与资源

唯一科学作业为 1a297eca272-d253-307b，request digest 15a5b1ccd1219abe69304cfffa795fcc7d826617efb97aeeaeedcb122fa7caf0。SOURCE DEL为5eb8340da17d591e1d8a331851134e96e76a0c9d；具体INPUT为492618bc1c321c6f6c84e6d089da79410daf3e2c。四份新源码1574行经作者以外的完整静态审阅；原17份payload全部正常逐字接收。

原模板的旧receiver manifest路径仅作定位修正，完整内容身份保持不变。ROOT正常create-only staging核102件既有输入/源码，共19450928 B。科学运行自身观察单CPU affinity0、CPU100%、memory1GiB、swap0、nice15；44.065852 CPU秒、56.145938625 wall秒、峰值RSS409071616 B。新task自身正常systemctl元数据准备只收紧其swap，不触及旧作业。

Colab原任务仍保留原UNKNOWN。该joint包仅8个ZIP已8829309 B，超过既有私有云profile的8MiB总输入，因此本次在HeptaRuntime原生desktop上执行。它是不同的固定功能工作，不重放原云DAG或第二轮UNKNOWN。

## 本次真正计算了什么

模型先保留全部文字、图像、音频、视频，再按原两次修订物理历史展开；每context73个完整输出叶、7个公共child group和root，共80个raw edge。质量图捕获一次固定参考，目标图使用相同参考和同一checkpoint。完整保存两图的前向数据，逐一比对原head/state/policy身份。

| 实际工作 | 完成数 |
| --- | ---: |
| context / quality图 / objective图 | 8 / 8 / 8 |
| 初值adapter线性 / head / policy / advance | 64 / 1216 / 144 / 128 |
| 完整参数quality / objective / channel / alias VJP | 48 / 24 / 16 / 8 |
| 另列actor VJP | 24 |
| 独立JVP / matvec | 48 / 3792 |
| 方向 / actor坐标 / 原值比较 | 216 / 960 / 24 |
| 图点值比较 | 5056 |
| producer全参数channel / alias词比较 | 各6616984 |
| 保存的完整前向容器 | 16件，58365696 B |

原来仅为设计的共同终值与概率双通道已经实际接线：
\[
\nabla_\theta J=J_\phi^\top c_\phi+J_w^\top c_w.
\]
所有物理使用先归并同一个公共actor，context根未提前除以8，原终端费用只扣一次。这关闭了“根本没有共享联合计算图”的实现空缺；其全部数值正确性仍须解决13项失败。

## 失败定位

context0的resource方向原native值为−0x1.4000000000000p−27，独立保存值切向量结果为−0x1.6db7ebc8061e8p−27，绝对误差约1.33e−9，超过预定2^−32+2^−10相对门。完整失败表见ROOT_MISMATCH_DIAGNOSTIC.json，不能只挑一个正结果或将原门放宽后覆盖失败。

目前的证据把问题定位到共同策略偏置方向，符合F32导数相消的排查方向；这仍是待验证的原因解释。接续改进应保持原forward词、原目标和原比较门，对概率到偏置的中心化与梯度累加实现进行审查，或给出可独立检验的误差推导。不能据这些误差直接宣称原13项是无害，也不能以更宽容差代替修复。

## 独立接收

ROOT另写标准库只读接收器，源码09c14c6b0f19c9d30f2b1308a623eb8649ff98be，绑定INPUT9cfe86bf9e1f1cc676e97fa0923e109f35fe5a61。唯一接收job1a297f8e8f0-d253-30d4正常exit0，用3.274159 CPU秒、4.136714049 wall秒完成241次完整文件读取，共99348385 B。

全部37件原产物完整；16个容器3392个连续段、14580704个F32/F64有限词、1216个原head绑定和288个原state/policy绑定均核对。102个输入在末尾再次完整核身份。216与960项原误差/原容差/判定逐项重算，24项旧有理值关系逐项核验，原13失败逐字段完整保留。接收器独立静态附审为80da3133a2c253aeb634a20e5bee358eb5050006。

96个VJP保存的是16块原生梯度的hash、shape和固定方向投影，完整梯度数组没有保存。接收器没有重新做VJP，channel/alias全词通过记录仍由producer生成；不能把这些元数据扩大为另一个系统独立重算全部梯度。

本目录发布完整JSON、源码、输入合同和原H回执。16个原始FORWARD.bin在上述task原目录保留，已经通过独立完整读取；本次Git文本提交没有假称将58MB二进制也作为Git文件上传。

## 与原目标的距离

原半步d082仍是79/96，θF=null；本次没有优化器、参数编辑或三臂训练。原96个κ、θ0半径1/8和四个保护块均保留。端到端encoder、真实语义质量和跨模态一致性、共同可行点、同预算强mean基线、HIA原生一致实现及全仓剩余审计仍是实质开放项。

已另完成原κ/θ0结构梳理：原阈值来自历史95899的Hamilton期望，θ0本身不是三law共同可行点；历史权重回退仍保留若干continuous/fine失败。仅改策略能否过门，将由64个固定媒体floor外界实际检查决定。这类固定媒体排除不能证明整个共享参数球无解。
