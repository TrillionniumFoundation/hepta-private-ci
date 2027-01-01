# 从固定 teacher 增量界到全词表 margin 与四条 EOS 链

版本 V1；仅数学与源码准备。没有新 dot、F32 decode、RNE、solver、forward、NPZ 或资格运行。本文只把已绑定的旧 KL 原生记录与新条件性点积界连接起来，不把条件结论写成新 native 实测。

## 1. 三个向量、一个共同父锚

固定某个已记录前缀及其完整状态，词表为V，编辑集合J=(0,2502,4797)。在同一原生分数坐标中，z⁰是旧记录所引用的父native logits，zᵒ是旧KL候选分数，zⁿ是当前joint76候选将产生的分数。

对j∈J，旧精确记录q_j=zᵒ_j−z⁰_j；冻结目标增量为D_j。基本点积界必须适用于同一个父锚：

    |zⁿ_j−z⁰_j−D_j|≤b_j，b_j≥0。

旧q来自cached parent native分数；要应用新界，该缓存分数必须是已绑定父行、相同captured F32 hidden上、基本FP32合同覆盖的合法输出。旧teacher/free hidden SHA相等只连接这两次旧KL调用，不能单独证明父锚满足该合同。parent/new可以使用合同允许的不同求和树；各自仍须满足全精度FP32、输入/underflow/overflow等前提。

逐坐标三角不等式给出

    |zⁿ_j−zᵒ_j|
    =|(zⁿ_j−z⁰_j−D_j)+(D_j−q_j)|
    ≤c_j:=b_j+|D_j−q_j|。

共同父锚不可省。例如旧z⁰=zᵒ=1、新z⁰=zⁿ=−1、D=q=b=0时，把两个不同父锚当同一个会误得c=0，实际新旧差为2。

## 2. 从编辑坐标界到全词表margin

另假设全部非编辑坐标j∉J满足zⁿ_j=zᵒ_j。这是同hidden、同未编辑行且同确定性计算图/状态下的条件；不是因“只改三行”便自动获得所有native分数逐位相同。若outside也变化，须另给其误差，本稿不默认为0。

目标y∈J。旧记录给完整词表的精确存储实数margin

    m=zᵒ_y−max_{j≠y}zᵒ_j>0。

置outside的c_j=0。对每个竞争者，

    zⁿ_y−zⁿ_j≥zᵒ_y−zᵒ_j−c_y−c_j≥m−c_y−c_j。

本例有两个编辑竞争者且outside非空，故

    m_new≥L:=m−c_y−max_{j∈J,j≠y}c_j。

c非负，所以此max也覆盖outside的0。粗界m−2max_J c亦成立，但检查器使用较紧式。

L>0充分保证唯一raw argmax是y，不依赖tie-breaking。只有L≥1才充分保证原unit-margin门。正但小于1不能宣称原门通过。L≤0或L<1只是相应充分条件未确立，不证明真实argmax错误或真实margin低于1。

outside条件缺失时可失败：旧target=1、outside=0，新target仍1而outside=2；编辑差0但argmax翻转。这里比较有限存储native分数的精确实数差；若实际先做FP32 subtraction再比较，要另加其误差。实际greedy须在这些raw logits上取argmax，或另证明processor后的margin；不默改温度、processor或采样规则。

## 3. 固定四链的前缀归纳

旧四个目标序列：

    target_01: 2502,4797,0
    target_02: 4797,2502,0
    target_03: 2502,2502,0
    target_04: 4797,4797,0

EOS=0，前两个token非EOS。每链cap3，无其他提前stop。记旧teacher输入p[g,t]，t=0,1,2。元数据须核p[g,t+1]=p[g,t]拼接目标token，以及旧free对应input_ids、hidden SHA、logits SHA与teacher相同。

条件量词为：每当新候选进入这些相同前缀和对应完整运行状态，它满足第1–2节的共同父锚、相同hidden、FP32合同、outside不变。使用cache时还需证明相同前缀对应所需状态；旧记录cache/past_key_values均为空，不能无说明更换语义。

若12个L均严格正，且新运行从相同prompt开始、每步正常完成、预算允许3步、EOS/stop规则相同、无额外processor，则t=0唯一argmax是目标第一token。假设前t步相同，实际前缀就是p[g,t]，下一步唯一argmax亦同。前两步非EOS，不提前停；第三步输出0并停止。因此四条完整序列含EOS相同。

这是沿实际生成前缀的归纳，未把teacher forcing直接当自由生成。资源失败、不同stop/prompt/cache/processor或未对齐hidden都不在保证内。没有执行新candidate，因此只能输出conditional sequence guarantee，不能写native generation completed。

基本192保护门与此目标链逻辑分开。基本结果即使仅因保护充分门未过而为not_established，teacher仍可检查自身72个parent/candidate防overflow门；另需基本运算完整及原输入DAZ门。本次已保存基本界确实是这种状态。不能要求192保护已通过，也不能宣称teacher推论修复了保护门。

## 4. 精确整数接线

共同单位s=2^-298，基本误差分母G=131071·2^298。旧D为固定F64 hex精确值；旧q和m是由F32分数实数差形成的规范dyadic。检查器逐项核这些数可整除到s网格，不能把任意F64都当作已在该网格上。

写D=D_U s、q=q_U s、m=m_U s、b=N/G，则

    C=N+131071|D_U−q_U|， c=C/G，
    L_U=131071m_U−C_y−max_{j≠y}C_j， L=L_U/G。

全部用BigInt，无浮点点估计。L_U>0是严格argmax充分门；L_U≥G是原unit-margin充分门。最多解析36个D、36个q、12个m、36个N；其他相关内容仅作schema、身份、顺序和prefix元数据核对。不解析旧F32字、没有新dot，亦不重新计算旧margin或delta。

输入身份固定旧RESULTS509760B/SHA6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e；AFFINE86463B/SHA1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316；基本界RESULTS62901B/SHA0396517802b6366f467c01267745cde6ace7e22a6ad8268b6a3f8011dd9e27ad，另绑定其invocation receipt和源SHA。源来源及全部blob在manifest列出。

## 5. 来源语义与有限工作

旧RESULTS来自原科学产物，本文不重读其NPZ。其生产源已固定并静态读到：

- kl_metrics.py（blob3b8544b6cc8614960a7fb613164dd4629f6ef46a）：logits_metrics检查完整50304有限F32分数，以全词表竞争者计算Fraction精确margin并与压缩形式核对；scalar_retention按ROWS顺序计算after−before的Fraction差。
- kl_io.py：ROWS=(0,2502,4797)，无歧义地确定q的三个坐标。
- run_kl_comparison.py（blob4c52e686101f4893bd581a0590c36cbe33337292）：旧teacher调用cached_retention连接原parent分数摘要，free调用原greedy_decode。
- kl_native.py（blob0b1ac3cb49b1fa106e254b599c0d38b514e63e97）：greedy_decode最多3步，EOS=0，使用输出记录的raw argmax，无额外stop。旧free每步真正生成后更新prefix。

本文核对的是这些固定生产合同及存档字段；没有重新运行全词表margin、旧parent或旧KL模型。源码把旧source_before/after及上述四模块完整身份再绑定。旧teacher/free12对input/hidden/logits hash匹配仅证明相应旧记录一致，未来新candidate的hidden/outside/原生路径条件仍未获执行证明。

新V8模块固定4份原JSON，SHA逻辑输入660371B，JSON解析4次。只做36个D的精确F64-hex转换、48个旧dyadic标量转换（36q+12m）、36个bound分子解析。主算术146个动作：常量2、D−q36、绝对差乘131071共36、c加法36、margin乘12、margin减24。另记24个竞争max比较、三类各12个margin比较、72个继承overflow bool及152条catalog/24条所选forward元数据核验。它们不是新的forward或position执行。

canonical数值结果位数上限1024、common-unit输入563、b分子581；两个同cap操作数相乘一般临时≤2048bits，但本固定公式的主要结果≤584bits。转换前先检查shift/输入位宽，避免无界临时构造。主算术cap512，完整输出cap65536B。源码对每类attempted/returned/validated留账；此账本不包括BigInt内部、hash、字符串和JSON等全部机器工作。

普通错误保留trace后抛出，不重试；正常不足返回not_established。V8 CPU/RSS为null，Date.now至多是外层观察wall，不是完整进程成本。当前新迁移器未编译、未调用、未做数值实例；以上次数是固定设计账本，不是预写实际通过。

## 6. 不能自动闭合的条件

本文保留以下未由此次只读计算验证的条件：共同父native锚与captured hidden兼容；未来新body/cache产生同一hidden；实际parent/new head遵守已声明FP32合同；outside native分数相同；raw greedy和stop语义相同；三步均正常完成。

因此即使严格positive门全过，也只能作四条固定链的条件推论，不是新native运行，不是对未见前缀或总体分布的保证。即使原unit门的充分界未过，不能把strict positive换称unit≥1。保护192项的已有充分门失败记录原样保留，teacher推论不为它背书。与实际原生验收仍是两个证据层。
