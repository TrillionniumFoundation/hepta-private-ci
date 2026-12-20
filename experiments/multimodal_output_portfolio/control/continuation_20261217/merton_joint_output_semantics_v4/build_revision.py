import json,hashlib,difflib
from pathlib import Path
base=Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
oldpath=base/"merton_joint_output_semantics_v3/THEORY_ZH.md"
oldraw=oldpath.read_bytes()
assert hashlib.sha256(oldraw).hexdigest()=="a846252149be15451c5d3518d4a54a8f891852d19116d4ed98e552c55c71e022"
text=oldraw.decode()
before=r"""对于正概率的下一分支，令
\[
\mathcal A_h(k)=\{(a,(k_j)_j):\ k_j\in\mathcal K_{hj},\
\sum_jp_j^ak_j\ge k,\quad a\text{ 满足原资源、信息和控制约束}\}.
\]
在本节非负有界质量前提下，也可使用等式 \(\sum_jp_j^ak_j=k\)。定义"""
after=r"""记 \(J_+(a)=\{j:p_j^a>0\}\)，仅给实际正概率分支配置承诺：
\[
\mathcal A_h(k)=\{(a,(k_j)_{j\in J_+(a)}):\
k_j\in\mathcal K_{hj}\ (j\in J_+(a)),\
\sum_{j\in J_+(a)}p_j^ak_j\ge k,\quad
a\text{ 满足原资源、信息和控制约束}\}.
\]
零概率分支即使没有合法 continuation，也不因无法分配 \(k_j\) 而排除根动作。以下均值、方差与递推中的 j 均只遍历 \(J_+(a)\)。

在本节非负有界质量前提下，也可使用等式 \(\sum_{j\in J_+(a)}p_j^ak_j=k\)。局部证明如下：若 \(m=\sum_jp_j^ak_j\ge k\)，逐分量取 \(d_l=k_l/m_l\)（\(m_l=0\) 时取0），并令 \(k'_j=d\odot k_j\)。\(\mathcal K_{hj}\) 向下封闭，故新承诺仍可行且其期望恰为 k；V 对承诺非增，因此降低子承诺不会降低子值。在下一段的局部单调性条件下，父值也不降低。这证明“≥”与“=”两种承诺递推的 sup 相同，不要求质量可行集凸。定义"""
assert text.count(before)==1
text=text.replace(before,after)
before2="在完整有限树上，若节点动作有限且原类允许其概率单纯形上的随机化，整套条件策略属于有限个紧单纯形的乘积。固定真实转移核、有限 payoff、连续递归聚合下，质量向量和 NDU 值连续。于是 \\(\\mathcal K_h\\) 是紧的下闭集合，非空可行策略集上最优值取到；V 随 k 分量增大而非增，并对 k 上半连续。有限策略在质量阈值处切换可以造成跳变，不能据此直接声称连续。连续动作模型还需相应紧性、转移连续性和可测选择条件。零概率分支不进入均值、方差或承诺和；处理概率趋零边界时可回到完整条件策略空间，避免 \\(0\\times\\infty\\) 或未定义的条件化。"
after2=r"""**取到性与上半连续性。** 在完整有限树、有限节点动作下，令原 admissible 条件策略集合 \(\Pi_h\) 为有限条件概率单纯形的完整乘积，或该乘积的非空闭子集；因此 \(\Pi_h\) 本身紧。不能只要求它“属于”紧空间。固定真实转移核、有限 payoff 与上述有界连续递归聚合时，\(\pi\mapsto(\mathbb E_h^\pi Q,J_h(\pi))\) 连续。条件概率趋零处，统一有界的 continuation 使 \(p_j u_j\)、\(p_j u_j^2\) 趋零；完整条件策略空间提供同一连续延拓，不对零质量组做未定义的除法。

集合
\[
\{(\pi,k):\pi\in\Pi_h,\ 0\le k\le\mathbb E_h^\pi Q\}
\]
紧，故它在 k 上的投影 \(\mathcal K_h\) 是紧的下闭集合。每个可行 k 对应非空闭紧策略集，连续 J 取到最大值。若 \(k_n\to k\)，沿实现 \(\limsup V_h(k_n)\) 的子列选择最优 \(\pi_n\)，再由紧性取收敛子列 \(\pi_n\to\pi\)。连续性给 \(\mathbb E_h^\pi Q\ge k\) 及
\[
\limsup_n V_h(k_n)=J_h(\pi)\le V_h(k),
\]
所以 V 对 k 上半连续；可行集的包含关系给逐分量非增。一般闭策略类在质量阈值处切换仍可能造成跳变，此处不要求 V 连续。连续动作模型另需相应紧性、转移连续性和可测选择条件。

紧策略集合本身并不推出前面的 Bellman 拼接条件：该等式还要求原类对合法观察分支拼接封闭。零概率历史必要时可作有界形式补全，但不得扩张任何真实可达历史上的合法动作集。一个说明闭性必要性的有限例子是两动作收益0/1、质量恒0、原类只允许 \(p\in[0,1)\) 选择收益1；其 sup 为1但不取到。该例不满足上面明确的闭集合前提。"""
assert text.count(before2)==1
text=text.replace(before2,after2)
anchor="固定共享 θ 的不同子状态最优策略也未必可以拼接，θ仍应保留为常量状态或外层参数决策。"
addition=r"""

一个直接例子是等概率观察 L/R 后选择动作，收益为动作与观察匹配的0/1值；原共享类只允许在两个分支使用同一概率 θ 选择 L，质量恒1，偏好参数取 \(\alpha=\delta=\eta=0\)。任一 θ 的全局值均为1/2，而各子分支分别最大化再拼接会错误给1。承诺记账或把 θ 作为常量状态不能授权分支改变 θ。训练共享网络时应直接优化同一全局 θ，或在保留参数一致性的策略集合上构造有效上界。"""
assert text.count(anchor)==1
text=text.replace(anchor,anchor+addition)
out=base/"merton_joint_output_semantics_v4"
out.mkdir()
raw=text.encode()
files={"THEORY_ZH.md":raw,"REVISION.diff":"".join(difflib.unified_diff(oldraw.decode().splitlines(True),text.splitlines(True),fromfile="v3/THEORY_ZH.md",tofile="v4/THEORY_ZH.md")).encode()}
notes="""# v4 数学澄清
在完整保留 v3 的质量承诺等价、Merton 系数与共享网络范围后，吸收独立 peer v3 的三点：
1. 正概率分支明确索引 J_+(a)，避免零概率但无合法 continuation 的历史误拒绝根动作。
2. admissible 条件策略集合明确为完整有限单纯形乘积或其非空闭子集；补取到性/上半连续证明和不闭类反例。
3. 补局部承诺不等式到等式的缩放证明，以及固定共享参数不能拼接的两分支反例。
这次编辑不执行实验，不更改任何已固定物理策略、质量阈值或已接受数值上下界。Bellman 拼接与紧性分别声明。
原 v3 及 peer 报告保持完整。peer 完整阅读 ROOT chunk80cdc9；v3 相关原段 ROOT chunk2b2414。
"""
files["REVISION_NOTES_ZH.md"]=notes.encode()
for name,b in files.items():
 with (out/name).open("xb") as f:f.write(b)
 assert (out/name).read_bytes()==b
assert oldpath.read_bytes()==oldraw
meta={"schema":"hepta.root.merton-v4.text-revision","original_v3_sha256":hashlib.sha256(oldraw).hexdigest(),"source_peer_git_blob":"cf5f282c5d684dd87bc427e0c767d52a355286a7","original_unchanged":True,"science_executed":False,"files":[{"name":n,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()} for n,b in files.items()]}
body=(json.dumps(meta,ensure_ascii=False,indent=2)+"\n").encode()
with (out/"BUILD_METADATA.json").open("xb") as f:f.write(body)
print(json.dumps(meta,ensure_ascii=False))

