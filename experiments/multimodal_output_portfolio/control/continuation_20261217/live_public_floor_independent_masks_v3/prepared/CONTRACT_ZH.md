# Live-tree → public-history floor：独立双掩码小域 V3：绑定字典修复

## 固定范围
本包是新单树验证，不改旧四臂/B/三根训练与 coupled-mask exporter V1。exporter269、runner348、结构fixtures123，共740行；双掩码tree388和独立真实mask回归125行由先行包 e93c168f4557ec01f1fc0f6058ac2282da5150fe 单独审阅，两包应分开为≤800行非机械提交。
唯一事前query为 train P06_02，available严格等于实际bank [1,1,1,1]，requested=[1,0,0,0]，H=2、eta=1、text floor=1/4、其他floor=0。未按eval或新结果选样本/阈值。
冻结initial3308492B/SHA d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348及原layout，从manifest f26844绑定，完整恢复并原字回核；无initializer或训练。
c6eb worker只供来源/输入定义；51e8 model、1e6 codec、e51 interval、旧a7a tree和manifest原字保持。新构树仅用cd472双掩码入口；旧a7a仍被loader读取定义但不调用构树。floor35475不改；10源170247B见闭包。

## 信息与无损映射
initial仅消费bank真实available；policy/advance/menu/completion消费requested。原NN只用h/remaining/request与15均值+validity反馈；±innovation仅进head私有变换，再经bytes影响反馈。
公共root是完整h0/available/requested三段F32原字，长度framing149B；history随后只加所选action与完整输出，不含innovation/context ID/target。不得以SHA替代原字。
full-byte oracle比NN压缩反馈更强，其最优值/策略不可直接套到NN。输入mask来源仍是外部事实，不制造producer认证、权限或全局充分状态。
先target-free构完整tree，再给evaluate_tree真实targets。76head/byte decode、9policy、73canonical路径；bank准入另128decode。原sum(q)/8+min(q)/2、10/64/15/64/19/64费用、未完成R=-1、Q32均不改。
exporter拒hash-only旧record与两段旧root；核76/9/73/8对象、raw SHA、两mask、actor state/policy/count、canonical索引、Q/fee/R/Q32。同全history须同actor/menu/completion/request。
严格forest沿原schema：合法refine两个1/2 outcome，STOP一个1；全部合法动作/STOP/failure保留。合法terminal原actor概率逐项=count/1024，总和1；未入forest的canonical叶须count=0且仍在witness。
witness含76 raw_hex、三root全字、9actor数值、73路径和可逆payload引用。隐藏路径标签仅审计，floor不读它们作policy信息；没有从缺失旧payload的hash倒造原字。
旧initial与三个gated final的8×73 text均值0只约束原冻结generator/单mask/同support。新available/requested改变初值或轨迹，必须重新测量，不继承旧零质量结论。

## 首验边界
实际图须N≤10、chance E≤9、actions A≤6、roots1、groups≤3；最多3375正count策略，每策略evaluate≤234，枚举部分≤789750，编译/fixture/exp/log另计共享2M。
floor4MiB input、1024nodes、128groups、4096rational bits、4096policies、2M work、≤45s、1MiB output不变；本实例forest保存门另收窄64KiB。
10个结构fixture核同/异全观察、同history计数、双chance、失败/STOP、缺原字、漏叶、Q32与两mask缺失/不一致；不是自然质量证据。先行7个真实mask回归不在本process运行。
PROCESS提案60s/1GiB/CPU100/nice15；child cooperative50s、SIGALRM55、CPU≤50/51、FSIZE≤4MiB，只收紧继承limits，不提高AS。core deadline截到同一child终点；RSS/时限可行性null。
应用readset含10源/旧manifest、Python、runtime lock、checkpoint+layout、原manifest、bank145件和plan，共13364831B<16MiB。OS/第三方加载不在此口径，不等于RSS或安装完整性。
canonical/NOFOLLOW/regular/nlink1、全长SHA和7stat前后核，成功前逐文件再次完整读；这是逐件观察，不是原子快照或未来lease。
新独占task/run_01，正常7件cap合3489792B<4MiB，最多8件；witness2MiB、floor result1MiB、final192KiB预留。76raw≤910005B，witness按原ASCII状态界≤2053631B<2MiB，超限拒绝不截字。
O_EXCL/fsync/完整SHA/stat回读，末尾再读刚写的manifest。失败保留已写prefix，primary/pub error分开；硬杀可能无final，不自动重派。
仅枚举complete/infeasible_exact、inputs/source后核及出版全成功exit0。ordinary floor_result仍受50s clock门，core在deadline才返回unknown时完整report可能来不及落盘；仅保证已写prefix及可写final，不虚称所有unknown都有原report。
成本是SELF rusage/墙时在final出版前采样，不补以后费用或未知为零。

## 发布及缺口
PROCESS/PLAN具固定SHA，H写/执行/收件及Git发布由ROOT决定。本包没有AST/import/Torch/模型/solver/新H执行。
四模态8context的全原字forest和策略积仍超当前门；未来须独立lossless字典/流式history版本，保持全字等价并重审预算，不删合法分支/失败。
soft训练仍历史单mask；生产decoder/owner/Group、共同profile、自然质量、训练部署law和完整成本仍未由本单根首验解决。旧V1/草稿/失败保留，不宣称全仓逐行或端到端完成。

## V2 实际失败与本轮唯一逻辑修复
ROOT 正常收件报告：V2 job `1a28e26f7f0-774e-87b9` exit2、无 timeout；10/10 structural fixtures 已通过，pipeline_completed=false。失败在 checkpoint/bank 加载后、provenance 和 live-tree 调用前；预定 76 head 不是该次实测。
旧 runner `e2d61bf994ad3bc1c7f8fe76e1c35b3d3335d675` 第264行字典后多余逗号形成单元素 tuple，268 行按字符串键读取触发 TypeError。该根因来自实际失败与源全文；不是 exporter 返回类型错误。V1 同源文字也有此缺口，但没有把未执行 V1 记作实际失败。
新 runner 只删除该逗号，并在读取前核 exact dict、三个键 generator/objective/history 与三个 dict 值；另外仅 result/PLAN/manifest 的执行版本名改变。guard 不调用模型、评分、目标或求解器。旧96项数据/身份检查未证明该处 Python 语义或运行通过，原记录保留。
完整 exporter `export_live` 返回 (raw, witness)；生产 runner 与 accepted fixture 均二项解包，rejected fixture 只核抛错。core、fixtures、mask tree、floor、模型/codec/worker/interval 均逐字不变；8份相关源的41处字典文本开头及结束符逐项检查，保留 result.update 中合法 keyword-argument 逗号。
新 task 独占 `ndu-live-public-floor-independent-masks-20261218-v3/run_01`，不重用 V2 输出。6 stage 仅新 runner/PLAN 字节变化，其余4件原字复制；科学/query/权重/输入/动作/chance/STOP/failure/费用/所有 limits 不变。
本补包未运行；ROOT 继续收存原 V2 全原件，新成功必须由 V3 自己的正常终态、完整结果与原件确认。V2 的失败/成本不能并入或抹成 V3 的成功。
