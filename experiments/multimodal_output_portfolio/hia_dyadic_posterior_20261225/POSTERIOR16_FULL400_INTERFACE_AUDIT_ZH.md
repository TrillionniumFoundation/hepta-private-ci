# posterior16 接入真实 Hepta full400 与 RN32/ACT2 的只读接口审计

## 结论

正常 MCP 已实际完成的 posterior16 是二元对称似然下的精确整数有理 Bayes 原语。RN32/ACT2 的已发表原件则证明了另一个保留的本地 HIAAgentService 中的有限 binary32 运算及缓存头接线。这些都是真实算术执行；它们的服务身份、输入 ABI、机器证明范围和科学对象不同，不能互相替代，更不能据此称完整 Rust 400 维 F64 物理/训练已由 HIA 实现。

下一项最小可实现连接是：给明确声明的二元观测通道增加与 Rust owner 绑定的可见 belief 辅助状态，让 posterior16 更新它。它必须采用新的接口、费用和资格。把 packed posterior 字塞入旧 floor actor 的动作/费用回复，既不满足语义也不满足所有权合同。另一路可先在当前正常 MCP 标量 ABI 下准入保留的 RN add/mul，再研究 buffer 头入口；本轮未执行这些建议。

本轮仅源码/合同/已存结果只读审计，0 prepare、oracle、编译、证明、VM/native/model、训练或评价。v4 的 1380 个原返回已由前阶段冻结 reader 实际核验，本报告不重跑。RN29 使用此前完整静态审计；ACT2 的 888 返回计数来自已发表的只读 reader，本轮没有再取私有大包重比。

## 一、固定身份

| 证据 | 不可变身份 | 有效范围 |
|---|---|---|
| posterior16 v4 | science 53ff686b7077bcffc27117cebc9b6c1ba5902630，manifest 4deb41e9de606383216cbf1cb4747663b16d2986e11df728529dd14828af77d3 | 345 固定 cases，690 native+690 VM；unchanged/adopted=false |
| 当前正常 MCP | catalog 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；backend 929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe | integer/bool 标量入口，当前 workload 只接受整数、布尔、null |
| RN32 | main 0ba77fe1205dcee1074c200341fbf7996fa9bb68，rn_f32_primitives；service package b704385a7c3808646848a6006db5e82633e319ff12dba7618204a0e1eb236d54 | finite binary32 RN-even add/mul、严格64项左折叠 dot |
| ACT2 | main e0631b0eb29d2a8204b97813246a7e563b748226，act2_b_cache；同 b704… service package | 真实保留72行缓存，两个输出，四个顺序RN操作 |
| Rust full400 | 受测 floor400 source ff2a3a1c5882a8f931863ec4c6b67c8b066b6f0b | affine owner 保持400个F64；HIA仅返回整数floor quote，物理/head在Rust |

backend 虽有整数、位运算、call、buffer/borrow/owner/chain，却没有浮点 opcode。使用整数实现真正 F32 算术仍然可行，RN32 正是此例。但当前正常 workload 的 arguments 只有 integer/boolean/null，不能直接容纳 ACT2 readbuf/mutbuf 对象。这是实际保留合同的静态不匹配推论，不是本轮提交得到的新拒绝；没有为验证它额外发请求。

独立 supplied-ELF refinement 限一个 unsigned acyclic 函数、六ABI字、16blocks、64operations、无 borrowed/foreign entry。posterior16 两u8→一u32、3blocks、56ops 已落入实际证明范围。RN 多函数/循环/buffer 程序和网络不在此范围。Core admission、encoding重新派生和独立lowering不能混报。

## 二、posterior16 的精确含义

p,l 为0…16整数，P(Y=1)=p/16，K(+|Y=1)=l/16，K(+|Y=0)=1−l/16。内核计算 n=p·l，d=p·l+(16−p)(16−l)，返回 n+512d。事件质量 d/256，d>0 时后验 n/d。

(0,16)、(16,0) 是两个零事件；不能让host随意赋予后验。合法0/1后验保留，56域外样本拒绝而不取模。该两输入profile不表示一般二元K，更不自动表示learned logits。host Fraction解释不等于HIA浮点除法。若先把实际F64 prior/likelihood量化到p,l，量化、误差和通道校准必须另立合同，不能藏在transport里。

实际 ELF a10834dea5fee7ebc34e2fa7ef99e2e9939c6a18fe1969a948cc8ca57676a117 为13720B。core admission、encoding、独立lowering均完成。same-artifact baseline/candidate相等，无adoption、无质量或速度收益结论。

## 三、RN32与ACT2已经缩短的距离

RN32不只是修改F32存储字。它实现finite binary32最近偶数舍入add/mul，保留signed zero、gradual underflow和明确nonfinite/overflow状态；dot固定从+0开始64个RN product和RN add，禁止FMA与重排。标量ABI为两个raw u32→一个status/word u64；dot依赖512B输入/4B输出buffer。

RN q1在context/native之前因71662B inline workload超过65536B失败；此前481 oracle工作保留。q2使用正常允许的path artifact，481cases得到962VM和962native。资格为Core admission+encoding，没有独立机器lowering；本轮未重新读其私有1.4MB包。

ACT2真正计算：
- product0=RN_mul(B0,t)，output0=RN_add(base0,product0)；
- product1=RN_mul(B1,t)，output1=RN_add(base1,product1)。

输入base0/base1/t/B0/B1共20B，输出8B；四步全成功才写输出，错误保持sentinel。这是程序拒绝原子性，不宣称CPU八字节原子存储。base/A/t来自真实Torch保留capture，但没有重新运行完整encoder/base256/A64，也没有证明一般Torch BLAS/FMA/reduction等价。

ACT2 q1已完成222cases/871RN scalar oracle，然后错误input kind触发schema拒绝；q2只移除444个wire kind字段，复用同oracle，444VM+444native。其执行是本地官方HIAAgentService+Session/ToolClient，package b704…，不等于catalog61325的正常远端MCP部署。程序20843B，ELF30496B SHA74bd29409ccce0127a121c7ec052cd3389b36447c19d2826dafccb5ef3034f1e。固定缓存的base/A顺序、source、numeric profile和B来源都绑定，条件复用v2还要求所有logits/source/profile/labels等一致。

准确剩余缺口是服务/权限接通、当前buffer workload ABI、广义机器证明、F64非线性与训练链。不能再说“没有任何真正F32算术”；同样不能把四操作缓存头称完整模型。ACT2无新holdout、softmax、temperature、backward、optimizer或质量提升。

## 四、full400真实接口需求

已全文读取floor400 owner、boundary_execution与hcsn_qvi.rs。state为8boundary+8×40active+8×8age+8escape=400个F64。encoder为64→5的F64累加+tanh。请求/model准入后唯一init；pending绑定完整state字、session/generation、observations、budget及ELF；accept消费owner，没有public可变state或Clone重放。

HIA仅给固定u8 floor quote；Rust执行15特征→两F64 sigmoid innovation、16ticks、最终一次head。物理/输出使用F64 sigmoid、softplus、exp、ln1p、sqrt、expm1、除法、B3 deposition、输运/reset、token softmax与image sigmoid/量化。能传3200B raw F64 state不代表HIA已有这些算术。换F32必须新科学profile及误差/稳定性协议。

floor400独立cap40的成功work为4/22/40；旧cap38、cap39、tree tariff不能改名复用。已经启动但unknown的调用必须保存prefix/费用不确定区间，不能写0或退款。已有Rust接线也没有证明HIA自动微分、optimizer或全tensor布局。

## 五、建议的最小新source切片

为已声明exact二元观测通道增加owner-bound posterior sidecar，而不改旧floor400：

1. 请求固定model/observation/channel/profile/ELF digest、owner session/generation以及p,l来源。
2. 完整准入后issue一次posterior调用；保存started/returned/unknown及费用，再验证原artifact、ABI、domain/status、unused bits。
3. d>0时保存n,d及事件质量分子d，让一个显式downstream决策消费；d=0、域外或unknown不提交新物理状态。未知不换key，已发生工作不退款。
4. host Fraction或F64 utility明确标成host；首次可用固定有界terminal utility表，不能称HIA浮点效用。
5. 新资格需覆盖同字跨session/generation、错误artifact、零事件、重复回复、unknown后缀、预算不足及唯一消费；具体counts在新的未执行协议中冻结，不能把设计项计作已跑。

接训练还缺encoder如何定义通道、label/observation泄露约束、离散化误差、p/l梯度处理、optimizer/checkpoint lineage、与强静态策略同实际成本比较及独立确认。

## 六、后续可执行路线及停止边界

A：当前正常MCP标量RN add/mul，只传raw F32 words；先绑定catalog/target/source/refusal，再资格。保留有限记录与独立proof差别，不借用posterior16的64op证明。

B：ACT2 buffer入口需要正常profile/workload、extent/ownership/输出不变式。不得修改allowlist或把私有缓存嵌入public code来取得准入。保持旧72行闭包和四操作顺序，另冻新资格。

C：full400须选择原F64语义或显式新F32近似模型；补nonlinear、tensor reduction/layout、完整owner、forward/backward/optimizer和失败费用。A/B通过不会自动关闭这些门。

## 七、来源与覆盖

固定Git：
- 53ff686b7077bcffc27117cebc9b6c1ba5902630 / experiments/multimodal_output_portfolio/hia_dyadic_posterior_20261225/qualification_v4/discovery_exact/{backend,validation,workload_schema}.txt：全文。
- 0ba77fe1205dcee1074c200341fbf7996fa9bb68 / research/wsp_continuation_20261225_3b67/rn_f32_primitives：此前29源203613B全文审计，本轮重读原收据。
- e0631b0eb29d2a8204b97813246a7e563b748226 / research/wsp_continuation_20261225_3b67/act2_b_cache：全文读README/RESULTS/PUBLIC_RESULT、q1 PROOF_AND_SCOPE/BUILD_B2、q2 COMMON/QUALIFY_B2、root_audit/RESULT。q2 protocol相关身份/环境/数值/预算/scope字段已读；外部203支持源未全部重读。
- ff2a3a1c5882a8f931863ec4c6b67c8b066b6f0b / floor400 DESIGN/WIRE/BASE_NATIVE_INTERFACES及三Rust核心全文。

这是接口范围审计，不是对当前main全部新增目录、外部依赖、私有大包或每条机器返回的重复总审。没有改原数据、profile、源码、费用或任何已完成评价。
