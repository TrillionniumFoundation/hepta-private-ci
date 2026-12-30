# 动态份额真实 forward：核心源码独立审阅

## 1. 精确范围与结论

作者为 root，核心审阅者为 ndu_theory_resume。本轮全文读了初始11个 source 模块、独立 `saved/dsr_words.py`，并接续全文读 `ds_experiment.py`；另读3份草稿说明和相关原始依赖。读前原字在 `readset_v1/`，后继文件在 `readset_v2/`；逐件身份由两个 READSET 文件给出。它们是草稿的固定阅读快照，不是未来完整 source manifest。

**发现两个确定运行阻断，均已按窄接口修正：旧Recorder构造器4096上限；新read_prefix名称中的大写W违反原phase正则。** 另root发现并修正失败ledger需保全cap+1条已观察请求。除此之外，已读数值核心、逐词舍入、own-child递推、九个同预算静态对照和fixed-W主入口未发现确定必须修改项。

结论为 `CONDITIONAL_CORE_SOURCE_REVIEW`，不是整体执行准入。新 `ds_recording.py` 由本审阅者受root授权编写，root随后全文独立审阅接受；本报告不把作者自查冒称其独立peer。主入口依赖的完整新源闭包、资源/worker外层、独立全saved reader及actual不在本次准入范围。没有执行任何候选、构造器、项目函数、模型、reader、H或云任务。

## 2. 三个控制边界

### 2.1 旧构造器硬上限

58b6 `modal_recording.py` 为6755字节/SHA256 `df6a1168034caa92f344be2316dc3d3545eb3cee86f815cb14cd572310bc495f`，与父3e1b完整锁同字。原 `Recorder.__init__` 要求1≤max_calls≤4096，新生成传5376、新codec传12288，会在数学调用前拒绝。仅扩大 `ds_ledger.MAX_ROWS` 无效。

root授权的修复为新 `ds_recording.Recorder` 子类，只接受5376、12288两个确切整数；先用原合法4096构造原字段，再只调整新实例max_calls。原call/snapshot/record不覆盖，原类、原505文件和其他实例不变。cost、codec_hooks直接引用原函数对象，故与ordinary codec共享同一个原全局互斥门。

新模块1581字节/SHA256 `14eee68091179e35b0714fdeec01de65a41c7459c67da4bee11b5cdabbc1b6d8`。两个授权调用者只改import：ds_generate为10223/`4964e2df22d384a1d7fe1acadf40e72060808c9e0904181dab967ed3437cb781`，ds_codec为12166/`2a79314f895fbfa8fea5d51e69082a0bccb27404447d81b8ec9d6d8097bf1b02`。逐字差分和旧完整原文另存。251份固定原Python正文经hash核同后作类型约束搜索，无排除Recorder子类的硬条件；实际modal_execution/codec_hooks调用者也全文核读。没有实例化子类。

### 2.2 cap+1失败行

原call先append row，再检查id>max_calls。因此最后一次被拒绝的请求也必须保存。root将 `ds_ledger.MAX_ROWS` 改为12289；该文件1400字节/SHA256 `874e80bacf9a9166393ed4714d937f0e8730bd1ebde20f74ad0c1ef410c15f7c`。成功调用上限仍是12288，额外一行不是额外科学权限。5376-row录制器的失败5377行也在此保存门以内。完整sidecar和64行page均保留这个后缀。

### 2.3 phase名称

初稿将 `fixed_W_dynamic` 传给原 `ow_experiment.read_prefix`，后者第一句会形成含大写W的phase。原gh_retention只接受 `[a-z0-9_]{1,64}`，所以会在全部计算后失败。本peer立即报告，root已改为 `fixed_w_dynamic`，没有放宽原门。

修后完整主入口已再读并保存：11683字节/SHA256 `5e59d92ac728a4681428828486fbc417c0e72d6d03ff6c7cc8ec10ebc06e0c14`。原先大写问题的工具读取记录和报告历史保留；本地readset_v2为实际修后原字，不虚构旧文件的整件pin。

## 3. 份额进入真实物理图

law/sign/drive列按T,A,I,V，对应原模式(0,2,1,3)；ActiveStep mask/gains/raw/output仍按原T,I,A,V。U为四等份，TA为(1/2,1/2,0,0)，IV为(0,0,1/2,1/2)。

`ds_mix.physics` 从当前完整physical state出发，对同一原子的四个原signed drive按份额混合，执行原q.step恰好16次，并保存全steps/rollout/终态/cache。初态、参数、held和readout state均有原字join；不是沿用root-only transition或只更改标签。

四次乘法和三次左结合加法包含零项，随后mask15执行全部四actuator。因此这是物理曝光份额，不是计算份额；零权重不能被报告为跳过模态工作或节省其费用。两个旧kernel模板由四次调用明确复用，不是四个独立新模型。当前父状态的law对其三个候选share共用，share改变后继状态映射；代码没有声称share即时改变同父law概率。

## 4. 稀疏历史、费用与可见信息

根只有Stop/U warmup，无root reset。第一层16原子完整保留，仅0、15可进一步选择三share或reset，reset后保持depth/entry/history、降低fuel；其他分支Stop。这是固定有限子图，不是完整两flow一reset全动作类，也不是continuous-simplex最优。

现金扣当前controller、flow/refine/四actuator、首次entry，reset只扣一次P；预算是可行性状态，不作为第二份效用罚。`active_remaining_cash`先扣refine，ActiveStep再扣原4P，与budget.successor精确一致。所有类共享W/head、输入、hard表、费用、可行现金和root/common前缀；离线全枚举成本与所选路径规范收费明确不同。

reset恢复同W原root物理状态并重新compose，保留reset前raw/output，不重prepare/common、不清空历史和entry。节点身份包含完整物理、raw/output、路径、现金和资源字段，不合并不同历史。

当前策略为target评分后的离线oracle。概率差diagnostic share不直接读target，但其Stop/reset仍由hard表选择，不能把整个diagnostic称作target-free部署。share选择在当前状态完成后再枚举未来原子，不使用实际未来事件来决定当前share。

## 5. 最优包络与自身策略是两条递推

生成按父先子后插入且不合并，反向遍历时所有child已完成。`optimal`用同类child最优包络构造所有Q，再分别取lo最大、hi最大。随后以Q下端点和固定tie选动作；`own`重新用**同一已选策略的own child**评价该动作。没有把optimal child冒充own lower，也没有把own upper冒充最优upper。区间重叠时不声称选中了真实argmax。

在K=[−1/16,1]，flow h=1/4、β=1/2的导数/p比例在[15/32,49/32]；initial h=1/2、β=1/4在[47/64,81/64]。全正law下K内risk保序，因此分别代入child下/上端点形成正确包络。没有将一般盒外G0宣称全域保序。

K交集依据既有现金/质量归纳，不能依靠clip本身证明合法。空交集拒绝。个别flow/reset Q可低于K；源码只对最后合法选择/最优max及root付费后的值作交集，不要求每个未选Q都在K。

## 6. 九个同预算静态对照

每个请求三个static类在全部允许的warmup后状态使用固定share，仍可选择Stop/reset。两请求共九对，强于只比U_U或三种全局同share。dynamic类逐状态可选三个share，比较使用同一个固定μ=(1/2,1/2)初始风险目标；旧parent ν仅作冻结诊断。该初始G是明确的外部静态任务风险，不是context稿式(7)的期望聚合。

dynamic own lower严格大于九个static optimal upper之最大值，才证明对这九个受限静态类的同目标严格优势。同时保留static own lower高于dynamic own upper的反向结果；不分离记录UNKNOWN/HOLD。逐请求最优包络属于矩形offline类，不证明受限shared actor能实现全部逐状态拼接。W训练、完整hard-codec梯度和连续份额控制均未完成。

## 7. 同预算正概率witness

`ds_witness` 从root按chosen policy访问实际可达子树：flow乘原16原子概率，reset保持reach，Stop结束。这里用物理law p，不把风险q当成物理概率。每个history唯一，严格正reach，不合并节点。

只有剩一个flow且实际选flow的状态可进入witness；成对状态要求同row、同physical depth/现金/剩余flow/fuel/entry但share不同。每个状态保存完整16个successor的held词、child身份和physics回执。仅在不同行或不同预算下选不同share不能通过。最终严格动态增益需要值分离和该witness同时成立；root先Stop或仅不可达状态存在动作差异都不足。

这证明固定图内的状态依赖份额选择，不是actor部署泛化。选择历史来自目标oracle的完整值表，源码已明确其信息范围。要证明份额有物理作用，完整reader还须核每个held的原四路输入和所有真实状态连接，不能仅检查share字符串不同。

## 8. 独立手推有限数量

每row最多13个flow动作：根1，两个可继续第一层状态各3，两个reset后状态各3。故208个真实原子分支，1+208+2=211节点，5个signal父，3328次q.step，832次actuator候选，2次reset。两row上界422node/416branch/6656steps/1664candidate。原ordinary另18node/256steps/16candidate/72payload，合计440node/6912steps/1680candidate/1760payload，和新主入口一致。

每分支4drive+1mix+16step+1rollout+2compose=24逻辑调用。新增128分支为3072，加父2304保守额度为5376。每分支40multiply/55add/20tanh，208分支即8320/11440/4160；readout/head为208+2=210，actor5、kernel20，预算维度逐项一致。

value enclosure上界恰好160：每row dynamic13个envelope flow加5个own flow=18；三个static各10；diagnostic10，合计58。两row116。九static pair加dynamic/diagnostic共11个双row聚合，每个2measure×2kind共4，增加44。每enclosure两个point平方根，最多320次，没有减少独立own重评价。

codec target前422×13=5486行，完整score后422×22=9284行；1688serialize、3376decode、3376visible、422compose。12288是成功调用上限，12289只为失败最后一行完整保全，均不能冒认实际完成次数。

这些是逻辑预算。所有typed/CAS、值表、ordinary native回执与完整raw的RAM/磁盘/CPU/期限仍需新外层证明，不能沿用166节点预算。

## 9. 固定head、双seal与ordinary J

每个node的完整当前outputs经同一个固定94head和原codec发出；只在input声明缺失位置加固定词，其他三模态别名保持，不改变后续生成的persistent raw。dynamic全部emit、前缀完整读回及seal先完成，随后普通endpoint封存原72payload。双seal门核相同run/source/packet/head、完整durable ACK和先后sequence后，只转发一次原target release。

dynamic/ordinary的root物理、encoded和common raw/output逐词对齐。普通路径保留五词原B回归、原目标law、完整原输出和费率门；新增dynamic评分来自原exact_reward，mean/min联合质量定义不变，无硬codec导数宣称。

新入口固定W原1572864字节，8Linear+8pool共16调用，参数grad仍None、完整参数raw不变后discard；没有共享W VJP或proposal。普通N2内部仍做8LINEARIZE+8VJP，加唯一HELLO/QUIT共18native命令/8context；不能将joint reverse0写成所有native反向0。ordinary capture按原counts(0,0)去掉仅两类不存在的shared projection VJP/proposal，其余所有原category继续严格核验，未扩展为接受任意额外类别。

target返回一次、原3body读取一次、当前环境与完整旧源前后同字、dynamic全部本地context关闭、完整prefix之后才完成结果。依赖 `ds_sources` 和最终store/archive/worker外层不在已读集，仍需完整来源/模块路径和实际原件准入。

## 10. 独立held词核

`dsr_words` 从u64解码精确dyadic，不导入producer、NumPy或模型。四乘法先各自RN-even，三次左结合加法各自RN-even，最后比较完整64bit。normal/subnormal、最小normal进位、溢出拒绝、负零乘法、−0+−0、精确相消正零和非零下溢符号分支纸面核对成立。

其机器前提是实际binary64 RN-even独立乘加、无FMA或其他舍入环境。本文未运行该reader或候选来资格化机器环境。该模块也不是完整422node消费者，必须由后继reader把每个word接回完整原typed数组/actual顺序。

## 11. 保存reader与封包剩余接口

真正独立reader需核：完整producer源/normal/生命周期；ordinary原5词/native/baseline；全部generation index/node/scalar/array；按share与16原子重建的拓扑/现金；实际signal到固定四路law；416个held和所有16tick原trace；ActiveStep全raw/output carry；422个head/emit/score；2110个class-node的optimal/own双表；11个聚合、9个静态对照和正reach同预算witness；全部close/source-after/失败前缀。

保存算术应独立重建风险端点平方、两个递推和witness，不能导入ds_value/jw_law_risk或重跑模型codec。负例合同至少含交换TA/IV列、optimal child冒充own、漏static pair、不可达witness、不同现金伪同预算、双target release、ledger拒绝行丢失。该接口当前只是计划，不能填reader PASS。

封包前应刷新DRAFT_STATUS中的旧pins/remaining；其中较早ds_generate/value/witness原身份已不代表最终源码。`ds_value`首句“deployable selections”建议改为“selected policies”，避免与正文offline oracle范围冲突。这是文稿清晰度建议，不是数值阻断。

## 12. 最终范围

两项确定构造/phase阻断均已有源级窄修正，root补充cap+1失败行完整性也已核。core数学和实际前向接口没有发现其他必须修改项。独立生成来源、主外层、完整消费者和新actual仍未闭合；本报告不批准尚未读到的代码，也不以作者自己的控制补丁审查代替root独立复核。
