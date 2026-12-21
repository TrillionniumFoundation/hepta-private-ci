# 固定媒体的64个STOP比较与64个概率floor上界

## 1. 固定对象

本包仅消费正常独立接收的保存数据。两点为原θ₀（677ddee8…）与已验收半步（d0827d71…，原endpoints[1]）。半步仍是partial，θF=null。各取8个训练context、4个模态，共64个STOP比较与64个外松弛上界。λ只取四个坐标向量e_m。

κ取完整ORIGINAL_FLOORS.json内的原历史Hamilton条件期望；不换成max(κ,Q₀)，不改原阈值。它们在两点原报告三law共192行逐项重新链接。输入叶质量来自原独立接收器的实际媒体重解码。本包不再解码，也不重证神经前向、VJP或参数可实现性。

## 2. 原物理索引及概率必要条件

动作0..3为文字/图像/音频/视频，4为STOP。根STOP叶0；第一动作a及机会j对应分支b=2a+j；分支STOP叶1+9b；第二动作a′与机会j′对应叶2+9b+2a′+j′。b∈0..7、a,a′∈0..3、j,j′∈0..1。两层机会均为1/2，共73叶。

五个动作都合法时，三law均有q_i≥1/16、Σq_i=1。continuous为1/16+(11/16)p；fine64分子为2^60+11n、分母2^64；legacy为每动作先给1单位，再分配剩余11单位。名义16不是可自由分配的剩余配额。

已审rational_data.py Git 6f019091f3d165d553e78aeb0a97bd4f17f0f60d（48,958B）的151–202行给出上述law与物理概率；287–300核原叶索引和公共键。该源码是静态证明来源，不是本包import依赖。当前正常报告的all-laws-available、all-actions-supported与canonical leaf identity是准入的一部分。

## 3. 一个节点的精确界

令P={q:q_i≥1/16,Σq_i=1}。写q_i=1/16+r_i，则r_i≥0、Σr_i=11/16。对于五个动作价值x，
\[
q\cdot x\le B(x):={\sum_i x_i\over16}+{11\over16}\max_i x_i.
\]
取最大项i*，令q_i*=12/16、其余1/16，等号成立。因此B是该局部simplex的精确最优值。

输出保存全部最大项ties，witness选其中最小索引。此选择只确定证书，不替换任何原Hamilton tie规则，也不声称该witness由共享神经参数实现。独立checker不调用B生成函数；它核五个x_i≤y、16B=Σx_i+11y、q的floor/归一和q·x=B。

## 4. 两层递推与全树证书

对固定的73个模态质量z，
\[
x_{b,a}=(z_{2+9b+2a}+z_{3+9b+2a})/2\ (a<4),\quad
x_{b,4}=z_{1+9b},\quad U_b=B(x_b).
\]
根价值为x_root,a=(U_2a+U_(2a+1))/2、x_root,4=z₀，最终U=B(x_root)。

这里允许每个物理历史独立选择q。原共享θ、公共alias、跨context同参数、softmax范围、Hamilton/fine离散映射等约束被明确放宽，原策略可行集被包含。故同一组固定媒体下，原三law的模态期望均≤U。不同节点的自由witness不能被当作可实现共享策略。

checker另外按每个leaf的divmod索引重建73个概率质量：根STOP质量q_root,4；第一分支reach=q_root,a/2；子STOP质量reach·q_child,4；二次refine质量reach·q_child,a′/2。核全叶质量正且和为1，再核Σmass·z=U。这个平铺检查与生成器的两层B递推不同，验证局部证书、机会平均、全部叶覆盖和最终目标一致性。

## 5. 允许与不允许的结论

STOP比较只回答z₀≥κ。纯STOP令其它动作概率0，违反floor，所以STOP过门不提供合法策略。

若U<κ，任何保持这组媒体不变并满足每节点floor的策略都无法满足该标量门；这包含原三law。它不排除改变generator/transition/head后产生的新媒体。

若U≥κ，输出NOT_EXCLUDED_ONLY，不能推导共享115策略、827123参数、四模态共用策略或三law共同可行，更不能推导原θ₀球内存在θF。等号不作排除。不同模态的witness一般不同，不得拼接为一个策略。

存在被排除坐标时，可以说仅改policy而完全保持该点媒体不变不足以恢复。未发现排除时，只说明本次较宽外松弛不能定位瓶颈；不得自动扩张搜索或称policy端已经可行。局部或固定媒体不可行不等于原非线性模型不可行。

## 6. 质量、费用与NDU分离

96个原κ门是逐模态叶质量的期望。本包只计算其线性期望上界，不代入joint_quality=sum/8+min/2，不重复扣fee，不计算Q32净收益、方差或cubic逆根。本包U不是原recursive NDU上界。原非线性公共分组一般不可平铺；这里只平铺线性质量期望。

## 7. 固定工作与失败

每case32个子机会平均、4个根机会平均、9次B；总2304平均与576次B。checker核2304个2·mean=left+right恒等式，不再调用average。它计算576×5=2880个局部点积项、64×72=4608个路径概率乘积、64×73=4672个平铺叶点积，总12160个变量有理乘积。整数倍/固定整数除法、加法、比较、解析另计；不能把该乘积数说成全部CPU操作数。

所有64case按point/context/modality固定顺序完整输出。各case保留9节点的五动作价值、全部ties、witness、73叶概率及三law已验收实际分数。科学负结果仍是normal。输入/资源/完整性失败保留已完成case前缀且exit1，不将前缀冒充完整诊断。

4096位输入整数、16384位中间整数、200000检查上限；只用stdlib Fraction。8CPU/12wall为工作限额，10CPU/18wall为发布总限额，CPU硬限12秒、AS512MiB。预算为明确有限合同，尚未实测性能保证。

## 8. 原件与执行边界

5个数据文件共1,256,496B；source和INPUT另列。所有新input平面文件、源码和INPUT全字节核SHA256/Git，并原字复读。保存报告中的旧desktop路径只作身份元数据，程序不打开它们。正确旧receiver文件名是MANIFEST.json；复制后可叫RECEIVER_MANIFEST.json而内容不变。

作者仅构造文本并normal Git create/fullfetch，未运行源码、数学程序、import、AST或compile。ROOT独占唯一执行与Git ref。结果未预填排除数、候选、分数或可行性。本包不改变旧partial/θF=null、旧UNKNOWN、任何旧阈值及原joint功能失败。
