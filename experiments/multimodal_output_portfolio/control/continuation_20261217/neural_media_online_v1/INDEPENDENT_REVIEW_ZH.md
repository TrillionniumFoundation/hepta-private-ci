# Typed V2 一次在线输出：独立静态审阅

结论：PASS_STATIC_WITH_REAL_INPUT_AND_PARENT_GATE_PENDING。本范围未见静态阻断；没有运行候选、AST/import、decoder、模型、随机采样、测试、H 或 ref 写入。
审阅不把源码准备当作自然训练完成、在线输出成功或部署批准。

## 1. 原件与阅读范围

| 对象 | Git blob | 范围 |
|---|---|---|
| online_interpreter.py | 6ad6f4d0e0fe1def00e0f3271e306dfc35501afe | 全文191行/9978 B |
| run_online.py | 1f30cfce4933cc45968495ecf20486f84f845654 | 全文266行/12958 B |
| PROTOCOL_ZH.md | 372d99816d9004875948f0f6fa74a0e3f3799771 | 全文107行/10603 B |
| SOURCE_MANIFEST.json | 18cc4c826810642737060165c232687565d1510c | 全字段30行/1088 B |

新 core SHA256=26bad40d4317a77fe6990c2444470d113d51289b531b31145a7fe55df6c822e7。
runner SHA256=167612609e9b3e06e8d61e0d112488da324841d59e1b031f4165f80a1ec31971。
三冻结依赖 codec7f2c83、typed model91620b、tree15d0c6 本轮均重新取全原字并独算 SHA/bytes；五源51927 B全部与manifest相同。
本轮重新逐行核 codec全文、model构造/initial/policy/head/advance/checkpoint及非调用的proposal尾段，tree1–115的真实build_tree/量化/键/叶顺序。
其余tree评价/oracle为此前已审原件，本轮没有调用，也没有把模块导入等同完整树重评。

## 2. 实际输入和源码路径

runner先验精确五源manifest的外部SHA，再逐文件核Git/SHA/bytes；按codec→model→tree→core加载同一份核验bytes。
tree仅被调用integer_policy/public_digest/pair；不调用build_tree、evaluate_tree、oracle或strict_batch。
checkpoint固定827123个F32、3308492 B，所有参数有限且绝对值≤4；完整layout要求static flag、FUSION、形状/偏移与SHA。
NeuralMedia构造是零张量，restore只复制这些原words；没有initialized/propose/soft_partition或参数重抽样。
恢复后重新checkpoint必须与raw/layout逐字相同，成功出口再核参数、三输入、五源与manifest原字未变。
embedding3072个F32、mask四个真实0/1；present行范数与有限边界先验检查，不认证encoder来源或信息充分性。
ROOT实际训练checkpoint/自然bank与父监督尚未绑定，不能用来源未知的合法形状文件替代该准入。

## 3. 单路径与冻结73叶的条件等价

core的Tape只收两字节；runner在所有输入检查后显式调用一次os.urandom(2)，取低10位并保存原两字节。
“均匀随机带”是给定固定输入后的外部概率假设，单份回执不能证明；显式调用次数不覆盖库/OS内部行为。
四位动作槽按原Fraction整数化后的正整数k_i、总16选择；refine才消费一位创新，STOP不再消费。
首次refine之后仍用原真实emit→decode→feedback→advance；第二行再读四位，第二次refine才读最后一位。
未用后缀数分别为6、1、0位，故各标签叶原像数精确为64k_STOP、2k_a*l_STOP、k_a*l_b。
逐分支求和：64k_STOP+Σ_a Σ_sigma 2k_a*16=64Σ_i k_i=1024；没有删除STOP尾位造成重新加权。
原build_tree循环顺序是a、sigma、b、tau；在线索引0、1+9j、2+9j+2b+1[tau=+1]与该顺序一致。
叶标签可能产生相同媒体bytes，概率应累加，不能声称73种不同最终媒体。

四初始head、h0、当前buffer、第一次反馈、h1与整数policy都调用相同函数和参数；在同实际机器语义下逐节点相等。
模型方法不接target、packet ID或未来entropy；private创新仅进入head，advance接实际解码反馈而不直接接创新位。
公共key为h0/mask原words和动作/实际bytes；同bytes必有同反馈和后续actor，未引入隐藏标签条件。
全过程保留4+d个实际payload及buffer_history；最终四项引用已保存文件，不再生成、覆盖旧原件或另抽样。
text无EOS/非法UTF8保留为实际bytes并标invalid；非text解析错误等属于失败，不伪作STOP或合法输出。
同版本字符串不是跨host位等价证明；本peer未验证任意checkpoint实跑或任何真实输出。

## 4. 费用、工作和失败范围

声明费用按8+policy_calls+4*depth+1计算，三种终止分别10/64、15/64、19/64，与原codec.fee精确相等。
completion只是声明终态结算，末端不额外emit/decode；这不是把实测CPU/内存换成同一经济费用。
完整路径调用数为4/5/6次head与decode、1/2/2次policy、0/1/1次advance；在线不算quality/reward/Q32/CE。
因此仅能继承同一固定tree的条件生成law；未证明一般NDU、自然收益、全神经最优或physical portfolio组合。

6*32768+16384+32768+8192=253952 B小于独立256KiB产物cap；输入及源另计3390179 B上界。
这两数是文件字节口径，不是RSS；父若与96MiB训练合并必须先预留，不能事后加总声称原预算已通过。
同START+remaining<=576是合作检查；CPU<=480/481和Linux单affinity是实际入门检查，600秒/1GiB/组清理硬父仍须另建。
head返回、payload实际写完、decode返回分别记事件；正常异常保已登记前缀，写盘失败或硬杀仍可能留未登记partial。
最终publication前CPU/RSS观测不代表整生命周期资源；exit0、manifest、verification.completed与postcheck必须共同回收。
当前P0–P6未运行；所有deployment/population/provenance authority保持false，旧训练/失败原件不被本候选改写。
