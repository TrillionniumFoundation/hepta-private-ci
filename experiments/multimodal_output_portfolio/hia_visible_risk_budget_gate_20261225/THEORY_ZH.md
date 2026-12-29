# 可见二分支风险预算：精确整数门与当前 HIA 边界

状态：新的源码与固定资格候选；0 Python 导入、0参考计算、0 HIA import/build/verify/evaluate、0 ROG 调用。一般门尚不能通过当前独立机器证明 profile。窄集合门是另一个独立候选，不能把它的可能成功记作一般门已经闭合。

## 1. 输入先有语义，再有打包

固定η>0。当前可见信息记为 I。下一次**可见**事件 E 属于 {0,1}，真实条件概率为
p=P(E=1|I)=n/d，0≤n≤d≤256，d>0。当前费用 c 在分支发生前确定；也可以由同一个几乎处处费用上界替代。子分支的非负未来指数矩 r0、r1 必须对应同一可见策略及同一状态/历史，已包含其未来费用，不能随意拼接不相容政策。

本门只检查这些已经声明的数。它不观察目标、不构造事件、不估计概率、不证明校准，也不证明 q_i 真是子策略矩的上界。

复用 posterior16 的 n+512d **只是格式复用**。原 posterior16 的 n/d 是 P(Y=1|+)，而观测 + 的概率是 d/256。隐藏目标 Y 的后验不能被当成已经观测到的两条后继历史：

- 本 profile 的部署语义要求 n/d 是实际可见后继 E 的概率。
- 若研究固定隐藏 law 的向量混合，后验可以作混合权重，但两分量必须属于同一共用可见政策；那是另一个语义合同，不赋予 policy 读取 Y 的权限。
- 若未来 E 的概率由旧后验与通道 K 得到，须先在明确的 host 接线中计算并保留 P(E=1|I)，不能直接转交旧 posterior 字并改标签。
- 尚未实现 state/owner/history 的能力绑定。纯标量返回不证明其输入来自当前 owner，也不能作为生产写权限。

原 posterior16 的格式与含义见固定53ff686b的 posterior_contract.py。其原正常 MCP 首次结果只有这个特定二元对称通道的资格，不是本新风险门的执行证据。

## 2. 精确五字 ABI

函数参数顺序固定为：

| 序号 | HIA类型 | 意义 |
|---|---|---|
| 0 | u32 | P=n+512d |
| 1 | u32 | F=Fnum+65536 Fden |
| 2 | u32 | q0 |
| 3 | u32 | q1 |
| 4 | u32 | qp |

返回一个 u32：1=满足预算；0=合法输入但预算不满足；2=域错误。不能把2当作false之后又执行另一条未收费路径。host 先对原 JSON 做 exactly-int、0…2^32−1、list长度5检查，bool/float/字符串/越界拒绝；不得预先取模、截断、掩码或四舍五入。

一般门完整域：

1. P 的第18位及以上必须全零。n=P mod512，d=floor(P/512)。
2. 1≤d≤256，0≤n≤d。d=0，包括旧 impossible-evidence 字0，返回2；不填epsilon或任意后验。
3. Fnum=F mod65536，Fden=floor(F/65536)，两者均在1…65535。F所有32位都有含义，没有额外保留位。
4. q0、q1、qp在0…2^32−1，允许0和端点。其可用作真实指数矩上界仍由调用者证明。
5. 旧 posterior rejection 2^31 作为P输入会因高位非零返回2。

一般代码不使用 u16 ABI，费用分量只是 u32 位字中的16位数学量；这避免把未列入 safe-core scalar 集合的 u16 类型偷偷引入证明。

## 3. 无除法的等价判定

定义
L=Fnum[n q1+(d−n)q0]，
R=Fden d qp。

由于d、Fden严格正，
L≤R 等价于
(Fnum/Fden)[(1−n/d)q0+(n/d)q1]≤qp。

本门对等号采用≤。结果是一个可行性谓词，不做最大化，不计算 NDU 的隐式解，也不给安全性、采用或执行授权。

所有乘法均在输入完整域准入之后，先把操作数扩成u64。令Q=2^32−1，则
0≤n q1+(d−n)q0≤dQ≤256Q<2^40，
因而
0≤L≤65535·256Q<2^56，
0≤R≤65535·256Q<2^56。

每个中间积也满足同样或更小界；d−n非负且≤256。故代码中的 u64 wrapping multiplication/addition 在准入路径上等于数学整数运算，不发生模回绕。这里不能用“两个项各≤2^40，所以和≤2^40”的错误推理；正确依据是权重和正好为d。

固定右移9和16小于u32宽32，因此所有ABI输入在解包阶段也不会触发shift-count trap。代码仍声明 effects(trap)，遵守 Core checked shift 的显式效果合同，而不省略其语法要求。

这个界与任何给定样本无关。若修改n/d、预算位宽或费用位宽，必须重做界，不得继续引用2^56。

## 4. 保守舍入与真实条件矩

设公共量化尺度S为正整数，且有经过独立依据支持的
r_i≤u_i≤q_i/S，
qp/S≤m_p，
exp(ηc)≤Fnum/Fden。

u_i可以是真实条件矩的严格上界。编码可选
q_i=ceil(S u_i)，qp=floor(S m_p)。
费用先有正有理上界B≥exp(ηc)，再固定一个合法Fden并取Fnum=ceil(B Fden)。任何分量超出固定位宽均拒绝，不能饱和到最大字或改变比例。

若整数门接受，则由非负性、塔式条件期望和正因子：
exp(ηc)[(1−p)r0+p r1]
≤(Fnum/Fden)[(1−p)q0/S+p q1/S]
≤qp/S≤m_p。

不需要子分支独立。需要的是同一条件信息I、实际可见E及正确条件矩。若当前费用依分支或随机，不能把E[exp(ηc)]当作几乎处处共同上界；可用共同上界，或将各分支当期费用并入各自q_i再设共同F=1，且不得重复收费。

尺度S不占ABI参数，因为不等式两边同尺度时约去；因此S必须留在host的同一调用合同和原件中。混用两个scale会破坏证明。

代码 encode_upper_cost_ratio 只将“已经获得的有理上界”向上编码，不计算exp，也不把输入标签或调用者声明变成证明。若真实c≥0，正确上界自然≥1；一般数值域允许正比值小于1，但这样的数不能冒充非负成本的有效上界。

向错误方向舍入不安全：若真实child=1/3、parent=3/10、S=10，child向下变3且parent=3，会错误接受；正确child向上变4会拒绝。概率近似也不同于矩近似：真实p=1/2、r0=0、r1=2、parent=1/2时，将p改成0会错误接受。概率有区间不确定性时，应在完整合法区间上最大化该仿射矩或分别核两端；当前单概率门没有自动做此事。

## 5. 实际 HIA 能力判断

本轮从Git读取冻结发现原文和已发表原始结果，不访问HIA服务：

- catalog 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；
- direct backend 929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe；
- SysV AMD64 scalar ABI，独立profile最多6个ABI字，所以五个u32及一个u32返回在参数规模内；
- 当前 direct backend有 int.mul.wrap、int.shr.checked，但独立safe-core允许列表没有乘法或移位；
- 独立profile保持1函数、16blocks、64operations、unsigned acyclic及全部原caller/loader假设。

risk_budget_general.hia 的纯文本清单为1函数、3blocks、42ops，包含5个int.mul.wrap和2个int.shr.checked。它的**问题不是ABI字数或64ops数量，而是证明模型不支持这两类指令**。本轮没有提交它，因此这是一项由已保存合同得出的阻断，不是假造新服务拒绝。不能以Core admission、encoding或有限native样本替代独立lowering。

原实际posterior16 Core SHA为94538f8f884fbeb075c14bedfacc64027f97d81bc2f239be5014e785c3b26cbe，ELF为a10834dea5fee7ebc34e2fa7ef99e2e9939c6a18fe1969a948cc8ca57676a117。原v4读回1380返回通过且unchanged/adopted=false。这里没有新读取私有完整ELF/SMT字节，也没有把旧证明移植到新源。

## 6. 独立的窄集合候选

risk_budget_half.hia 只接受：

P∈{512,513,1024,1025,1026}，即(n,d)=(0,1),(1,1),(0,2),(1,2),(2,2)；
F∈{65537,65538}，即Fnum/Fden=1/1或2/1。

其他本来对一般门合法的字也返回2。例如2/2虽然数值等于1，仍不属于这个明确的窄profile。不隐式改变分母、近似概率或选择更宽松费用。

取T=2q0、q0+q1、2q1，分别对应p=0、1/2、1。检查F·T≤2qp，代码只通过加法、选择和比较完成。T≤2Q<2^33；F≤2，故最大左侧<2^34，右侧<2^33。所有u64加法也无回绕。

纯文本清单为1函数、5个u32参数、3blocks、36ops。所有opcode及类型都落在已保存safe-core清单内。这仅是静态“属于已声明子集”的判断；仍须新source freeze、新canonical Core、新object/ELF、新独立义务及新完整504输入资格。不能声称此时已经可执行、已经证明或已经部署。

F=2可作为某些正费用的粗上界，但可能非常保守。这个子集不取代一般门、不关闭一般概率/费用乘法缺口，也不证明模型可行性或性能。完整source/协议中两个profile分开，未来minimum_workload只生成窄profile，不偷偷将一般门放入旧证明路线。

## 7. 来源与边界

完整逐字来源见CAPABILITY_AUDIT.json及SOURCE_PROVENANCE.json。主要固定路径位于：
53ff686b7077bcffc27117cebc9b6c1ba5902630 /
experiments/multimodal_output_portfolio/hia_dyadic_posterior_20261225/qualification_v4/
{posterior16.hia,posterior_contract.py,discovery_exact/backend.txt,
discovery_exact/core_language.txt,discovery_exact/machine_validation.txt,
discovery_exact/assembly_grammar.txt,discovery_exact/validation.txt}。

实际结果使用本次固定读取snapshot
1cb218e38134c3e32728a027b29847b91acc117c 下results/qualification_v4的
RESULT.original.json、EXECUTION_PUBLIC_RECEIPT.json、ARTIFACT_MANIFEST.json和ROOT_REVIEW.json。
前次lowering公开投影单独标为v1；其Core/ELF/object主体与v4一致，仍不是本新核的证明。

当前Git未提供整个已部署checker实现闭包或私有全部ELF/SMT原字。SAFE_CORE_EXTENSION_ZH.md只按已保存规范定位模块职责，待实际源码身份恢复后才能形成准确补丁。没有修改全局服务、allowlist、旧catalog、旧费用或旧结果。
