# 旧 ACT 几何研究去重审查：原预算决策已经闭合

## 1. 审查结论与范围

**不应为了原 0.5% 末层预算，再启动完整 256 维共同分类 QP 或 BP。** 后续 `act_full256_price_bound` 与 `act_full256_unprotected_bound` 已给出逐行必要预算，连撤去 PRICE 保持等式后的更大集合也排除了全部原错误的修复。分类严格边界的下确界和预算等号拒绝也已经处理，不是本轮待补的新方法。

较早 `act_full256_anchor/RESULTS.zh.md` 中“下一步求分类不等式最小预算”的描述，必须与这些后续结果一起阅读。完整256维共同分类的精确最小预算在本次限定检索中仍未见求出，但它不会改变原 0.5% 不可行这一资源决策。指定等式 anchor 的巨大范数始终不是分类任务的必要下界。

本次只读五个指定目录，另因明确的后继关系窄读 `act64_unbounded_response`。没有运行原科学源、LP/QP、模型、head、decoder、训练或新候选，没有搬取旧私有大工件。工作树审查时 HEAD 为 `6aa45003766d2182f56d292b290d78ebdb339acc`；下面保留逐文件身份。现有公开结果与先前独立审计是本审查的证据，不把它们写成本次重新运行的实验。

## 2. 研究链中哪些问题已经解决

| 原研究 | 已建立的结果 | 不能扩大的范围 |
| --- | --- | --- |
| [act_head_real_noop](../wsp_continuation_20261225_3b67/act_head_real_noop/RESULTS.zh.md) | 同一 child 的72行末层缓存，72次原 `MaskedActionLinear` 重放逐行8字节一致；40个已曝光ACT标签另行汇总 | 不是新的完整encoder实验、holdout或编辑收益 |
| [act64_geometry](../wsp_continuation_20261225_3b67/act64_geometry/RESULTS.zh.md) | PRICE32精确秩32、ACT40秩35、合并秩36；PRICE理想保持后ACT响应维数4；原预算逐行排除原raw错误 | 秩4本身不证明共同不可分；理想PRICE保持不等于机器字节保持 |
| [act64_unbounded_response](../wsp_continuation_20261225_3b67/act64_unbounded_response/RESULTS.zh.md) | 取消半径后，原前64列、固定B、PRICE理想保持的共享4响应类，raw与v2外放松已有精确有理Farkas反证 | 不是任意部分改善均不可能，也不覆盖无限幅度机器舍入族 |
| [act_full256_anchor](../wsp_continuation_20261225_3b67/act_full256_anchor/RESULTS.zh.md) | 原72×256缓存精确满行秩72；保持PRICE后40维ACT响应自由；三个指定等式anchor精确成立 | 这是各等式anchor的最小增量；不是分类最小预算、F32可部署模型或泛化提升 |
| [act_full256_price_bound](../wsp_continuation_20261225_3b67/act_full256_price_bound/RESULTS.zh.md) | 完整256维且PRICE理想保持时，对父/child两个中心与三类任务完成240个逐行必要界，原预算全部排除 | 最大单行界是共同问题必要下界，不是共同最优值 |
| [act_full256_unprotected_bound](../wsp_continuation_20261225_3b67/act_full256_unprotected_bound/RESULTS.zh.md) | 从原256坐标独立复核240个旧界，再撤去PRICE等式计算240个新界；原预算仍逐行排除全部错误 | 仍是理想实数仿射头；没有授权撤去部署保持门或放宽预算 |

原64维无限半径反证的 raw 支持仅含5个既有 ESCALATE 目标，v2支持仅含5个ACT目标。其弱松弛已不可行，所以原计划的严格margin第二阶段未执行。这一后继结果已解决较早 ACT64 文稿留下的共同可行性问题，不应重做。

完整256维后来使用另一条证据链：满秩说明有限缓存上的实数表达能力，逐行下界说明原预算不足。两者不矛盾，也不能互相替代。

## 3. 权重、源、数值环境和当前六状态的关系

以下身份已从旧 NOOP 协议/结果与本轮 `act_price_box_bound/EXPORT.public.json` 对照：

| 对象 | 相同身份 |
| --- | --- |
| child 适配器，9988字节 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| base，643835514字节 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| child ACT A，F32[1,64] | `cd44e16092a00abfefd88451f0ac33492eeb9b7135c6ffe549833c9726878999` |
| child ACT B，F32[2,1] | `21f3e60d588f19467fdade8d513fff9ceb9403d1837c3cf919c3d3959b0dbc4f` |
| base ACT末层W，F16[2,256] | `7cd93c8deb4e7344abb1f881433e97542468c1eda56ed373174470f0f49dc3ac` |
| base ACT末层b，F16[2] | `131154880f01f03755fd53095f2796dbfb701106a2ae68b5ef32c17498195e55` |
| 原 `resident_model.py` 完整源 | `5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb` |

旧协议还固定 candidate ID `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，其 candidate manifest SHA `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` 与本轮既有checkpoint绑定相符。

旧 `model_historical.py` 整体SHA为 `22b0dfbb7d776c61bea429d4a8f8cd37ba8d6f16ee7bbf2732f644f10c9220bd`，本轮固定 `model.py` 为 `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d`。二者不是相同整文件。本次静态提取 `norm_report` 和 `full_effective_weight`，去除共同缩进后方法原文相同、AST相同；原ACT `MaskedActionLinear` 则整文件相同。预算语义可以对应，但不能把完整训练源码身份混为一份。

数值环境也不同：旧 NOOP 为 Torch2.15.0+cpu、NumPy2.3.5、2/1线程；本轮完整CPU回放为 Torch2.13.0+cpu、NumPy2.4.1、1/1线程。旧72行缓存是已经经过ACT第一层与GELU的256维末层输入，SHA `abbc9b6c632747650ad5270de0edf40804cf53ad4d9088d73fea3fc012b80d43`。新检查使用已保存的六个772维 `act_input`，固定其中768维pooled与s4，并把前三统计量推广到整个盒。不能把旧72个post-GELU点直接替换成新六个pooled。

旧 full256 理想仿射模型以保存的、已舍入 base logits 差为截距，再加实数branch；新盒界从精确存储权重与保存pooled出发，分析完整两层实数GELU。二者连数学截距的定义也不同。本审查没有建立两个缓存跨环境的逐字一致，也没有仅凭同名PRICE32或行号就把旧缓存输入认作当前六状态的原字。参见本轮 [完整CPU结果](full_forward_cpu_v2/RESULT.public.json) 与 [ACT盒界数学说明](act_price_box_bound/MATHEMATICS_ZH.md)。

## 4. 标签与 raw / v2 语义不能混用

旧72行的前32行仅是PRICE输入上的ACT支路保持区，没有被当作ACT标签。后40行ACT标签来自原冻结 `parent_correct`：20个true对应ACT0，20个false对应ESCALATE1。原 NOOP 源明确检查原标签manifest/index摘要、0–71行轴和角色，且仅对索引32–71赋 `target=int(not parent_correct)`；不会按新的child或CPU PRICE表现重定义标签。

原标签文件SHA为 `ae55ea11f9ecd10e7def2a485a99958c89f11623bd69ae1bc7a11926ca02f8ec`；其capture manifest SHA为 `275be5f17c125871fbc7cc319722336d00d0a53db55f8f86a9a0f92796284180`，原index SHA为 `b54a802fc8c44cad345eeb3907e08eead4743fea39859292587422fcd105cee3`。本次重读的是已公开的绑定与结果，没有重新检验每条私有标签的外部真值。

旧40行 raw 动作全部为ACT0，故raw正确20/40；同一raw logits经冻结温度 `T=2688.9150390625` 与原v2规则后，ACT概率约0.718664–0.732800，40/40推荐 `ESCALATE_RESEARCH_ONLY`。正温度保持raw argmax，却改变概率与5/6推荐门槛，后者的理想margin门约为 `T ln5`。原wrong=3、escalate=0.5只是parent-correctness诊断成本，不能当交易或NDU收益。

本轮六pooled/36条ACT输出只执行原 `DecisionModel.forward` 或同源tail，未执行该v2推荐函数。因此“36条raw ACT均0且饱和”与“旧40条v2均推荐升级”并不矛盾，也不能据前者推断实际交易许可。当前三条PRICE样本的0/3结果不能直接变成新的ACT真值；旧40标签也不能搬到这三个样本上。

## 5. 必要预算和严格下确界早已计算

旧分析的末层预算为 \(F_r(v)=E_r+\|v-c_r\|^2/2\)，半径平方为 \(R_r^2=L^2N_r\)。旧文稿保留原binary64 `0.005` 的精确有理值 `5764607523034235/1152921504606846976`；本轮盒界声明的实数预算为精确 `1/200`。二者非常接近但不是相同数，不省略此边界。

PRICE保持下，投影中心成本为 \(C_r\)，投影行平方范数为 \(M_{ii}=\|\Pi h_i\|^2\)。到预声明闭外侧区间 \(I_i\) 的单行最小成本为

\[
B_i^{\mathrm{PRICE}}=C_r+\frac{\operatorname{dist}(\bar g_i,I_i)^2}{2M_{ii}}.
\]

撤去PRICE等式后为

\[
B_i^{\mathrm{free}}=E_r+\frac{\operatorname{dist}(b_i+h_i^\top c_r,I_i)^2}{2\|h_i\|^2}.
\]

这来自Cauchy–Schwarz，沿相应行方向可达闭问题最小值。raw ESC严格要求 \(g<0\)；若最近闭点落在禁止上端，原严格问题只有同值下确界，预算等号仍不能接受。源码明确判定 `B > R² or (B == R² and strict_endpoint)`，没有将严格条件改成弱条件。

| 无PRICE参考 | raw原错误20行的必要相对预算 | 理想v2原错误20行的必要相对预算 |
| --- | --- | --- |
| 历史父基座 | 约0.4590598180–0.4598071446 | 约0.2766024279–0.3285576970 |
| 当前child merged | 约0.4586283312–0.4593757188 | 约0.2771337714–0.3290958748 |

原限值仅0.005。全部原错误连单行必要条件都不满足，共同分类求解不可能在同一原预算内修复。PRICE保持下必要比值约2697–10265，亦不是等式anchor范数。旧 unprotected 结果保存240个新界与240个旧界独立复核，以及1024个Gram元素、1344个RHS残差、1280个正交等式、1600个Schur内积和64个中心PRICE等式核对。父/child两个中心 × raw/v2/联合三任务 × 40行得到240，不是240个独立样本；该阶段QP、LP和模型调用均为0。

## 6. 共同最优值仍未知，但原预算不需要它

若日后确有不同预算目标，PRICE投影后的联合闭放松可写为

\[
\min_{u\in\ker P}\ C+\tfrac12\|u\|^2,\qquad Au\ge b,
\]

其中A为按标签符号处理后的投影行，严格边界另存。任意 \(\lambda\ge0\) 给出弱对偶下界

\[
C+\lambda^\top b-\tfrac12\|A^\top\lambda\|^2.
\]

这是对拉格朗日函数中的u取下确界所得，不依赖求解器status。单约束支持的最优对偶权重恢复已有单行必要界；这样的界已经排除原预算。为同一“0.005是否可修复”决策，再求更强联合对偶或精确最优值没有必要。

若闭问题有最优点且原严格系统有可行点，二者的凸组合逼近闭最优点，说明严格问题下确界等于闭最优值；禁止边界上的闭最优点不能当作可行最小点。已有full256满秩与非空目标区间支持严格可行目标，但本审查没有求联合最优点或增加数值上下界。它仍是不同研究目标的未求量，却不再阻止停止原预算下的无效搜索。

## 7. 本轮新增范围与最小后续工作

本轮 [ACT盒界](act_price_box_bound/README_ZH.md) 不是首次发现末层预算不可达。它的新增范围是固定当前六pooled及s4，在完整两层实数GELU模型中让PRICE前三数学统计量遍历 `[0,1]^3`：12个固定权重界均正，12个parent预算first64/all256界均排除翻转。旧研究主要处理72个固定的256维末层输入与旧截距，没有给出这一新六状态全统计量盒命题。

对原预算，最小新增分类求解工作为零：不重算64维Farkas，不重做严格单行infimum，不重复full256原预算QP/BP。把已有不可达性、数据范围、预算中心、标签来源与成本接入编辑规划器，足以拒绝这类无效提案。

若要闭合数值实现边界，更有价值的是明确合同下的误差合成。若另行证明 native gate 的有效半径外包络 \(R+\delta R\)，并在同一允许参数化、全统计量盒上证明统一margin误差 \(\varepsilon_{\rm fp}\)，可得

\[
m_{\rm machine}\ge\underline m_{\rm parent}
-\sqrt2(R+\delta R)\|B_S\|_2-\varepsilon_{\rm fp}.
\]

这只是条件式，尚非机器结论。须先固定实际kernel/归约/FMA、因素范围、有限中间值及舍入，才能推导两项误差。有效权重范数不自动限制所有因素内部运算；旧64维条件末层界不能直接搬到新两层或all256实现。gate身份、NOOP位相同和很大实数余量也不替代这些前提。本次未计算或宣称新的 \(\delta R\)、\(\varepsilon_{\rm fp}\)。

质量问题还须区分原ACT标签/上下文与真正控制目标。旧ACT40提供固定开发范围内的标签证据，当前三PRICE样本没有同源ACT真值。不据0/3重新贴ACT标签，不把raw翻转、v2升级或父正确性成本当NDU收益。改变固定因素只是离开当前不可行族的必要途径，不保证其他层编辑有效，也不推荐放宽预算。

## 8. 本次审读原件的哈希

下列是实际读回的公开结果；部分为旧大结果的公开投影，原始大结果身份保留于文件内，不能混用两个哈希。

| 目录 / 文件 | SHA-256 |
| --- | --- |
| `act_head_real_noop/PUBLIC_RESULT.json` | `8b32bc6927c473c727618ba609548e096d54c6b8149d12c58f030c94793424dc` |
| `act_head_real_noop/NOOP_SOURCE.py` | `23344365ad72ae8cd8a74f35282069754200b9a87279e18c548b6d6881f945c3` |
| `act64_geometry/PUBLIC_RESULT.json` | `ea23c6c4d34fd374f9ba4855886d75b599f91138b2b2bb78f80b70ce946ec1c4` |
| `act64_geometry/SOURCE.py` | `682971a959bd96c14a83de73783ff447643bd64a0274d5aa6cab61145e985630` |
| `act64_unbounded_response/PUBLIC_RESULT.json` | `5ac5afb88f9b5353577175b3cf9708ac57aecdc40f57293c2d0fe5b46eba2f12` |
| `act64_unbounded_response/SOURCE.py` | `1218a080354a720eb54985fd7233cfe64f19e47856993a9a3f9878b9030ec745` |
| `act_full256_anchor/PUBLIC_RESULT.json` | `6c5144598e8eae5f3252e0b259575907d512510fa34c6b86d1f721ddfa2777d3` |
| `act_full256_anchor/SOURCE.py` | `7f8b0fa1af365a846ec7e7666d3abb6e4fd7a7c04b0eafa9d50bbfe568197934` |
| `act_full256_price_bound/PUBLIC_RESULT.json` | `84535593f53c68a8865391e7917325f85f5ce7c0555d750a151b727ced288f8f` |
| `act_full256_price_bound/SOURCE.py` | `b9c209e13bf41ac0079d7375fb333b6ea6abd5f7ae89c77c0e074da80872200c` |
| `act_full256_unprotected_bound/RESULT.json` | `16968f01d57c39c83a441aaeb4a51fea4a4354fd664a8502513794cdb5cc2956` |
| `act_full256_unprotected_bound/SOURCE.py` | `958d03207c833dec6475f9732f31f8e5b5c0962b3fd08cc90b4860918dbd1d3c` |

本轮ACT科学RESULT为 `b162653925a98c0391194b511eadd6cda8974abc63ef6afb3117d57228020d23`，18文件清单为 `93c2c987576f696a4e08770658303d13726d5b3468fae1bb2655cc8bdf9e5c28`。本审查只新增当前文档，没有修改冻结包、旧源码、旧结果、分支或部署状态。
