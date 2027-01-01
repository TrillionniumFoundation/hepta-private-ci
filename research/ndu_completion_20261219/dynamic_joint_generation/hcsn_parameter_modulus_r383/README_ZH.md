# HCSN raw32 参数盒：来源绑定的可计算误差形式

本包为 SOURCE_ONLY，尚无候选/范数/模型/H 实际执行。Root 的 Q2 原始正常任务与收集另有身份；本包不重派、不更改它。

主要交付：

- HCSN_RAW32_PARAMETER_MODULUS_ZH.md：有限tick参数范数递推、decoder/MSE界、原三次近零分支桥、原F/H误差接合及真实策略滤过条件。
- hcsn_parameter_modulus.py：仅消费调用者已有的48份binary64原字和全部明确有理半径；逐字SHA/shape/finite验证后给精确行范数与界。没有PT反序列化、Torch、target、模型、exp/sqrt/risk/H、owner或请求。
- INPUT_CONTRACT.json / NORM_FIELDS_TO_FILL.json：Root取得完整原件后须填的字段；当前实际范数、半径和数据位置均未伪填。
- originals：Q2九源和原公开binding，全部全文原字及pins。
- references：已发布的clock正文与共享checkpoint修订稿，作为条件来源，不重报为本轮新定理。

本次确切进展是把之前抽象的g/ε前件落实到原32宽、两层HCSN源码：
1. 源系数对应的理想精确流有uniform有限tick范数递推；全48checkpoint的32个终值影响张量分别入界。
2. 原近零分支必须加显式Taylor余项，不能把注释中的exact flow当作字面实现无误差。
3. 同一固定输入/动作消费历史可以用共同事件耦合避开移动输出原子TV恒为1的粗化；任意bounded W(hidden)仍不能由state距离推出小差。
4. canonical历史桥必须保持实际controller信息/可行策略，不把隐藏ω交给actor；输出回灌环境、动作/STOP或费用时不再仅影响terminal。

仍未闭合的具体输入包括：实际私有48原字衍生范数与选定参数盒半径、完整机器FP/reduction桥、所有参数点的新合法identity、原净payoff/clock/H域、actor和真实joint-law。未知FP时保留decoder范围粗界，不冒称缩盒即可得到实际任意精度。

初版主稿414e666e…与接口90eb871…原字保留。最终正文仅追加Root要求的信息滤过/decoder反馈条件；最终接口仅增加已完成norm在caller-owned journal中的保留，数学公式未改。changes/保存确切delta。

所有保存算术都是未来接口，不计入Q2原158次recurrent上界或原科学工作。本轮只有文本/来源封存。无需新owner、资源调查或provider请求。

保守全域RMS常数可能令实际误差界较松甚至只剩范围界；没有承诺本参数盒大小足以产生实用严格提升。缩紧需完整域证明，不能换成采样最大差。
