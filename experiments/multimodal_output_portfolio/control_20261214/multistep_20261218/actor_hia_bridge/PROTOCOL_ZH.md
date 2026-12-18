# 已发布 actor → Python 精确序秩 → 实际 HIA 原生门

本实验只验证有限接口的动作保持性，不重新训练、求DP或评估新的NDU/生成质量。
先发布本协议、运行器、输入身份及FREEZE，再取回源提交逐字节核验后执行。
依赖的actor源码/六组权重和HIA原生ELF必须也已各自发布，运行前核对精确提交与全部字节。

## 数学与边界

Actor.infer产生五个有限浮点概率，顺序为emit、refine_text、refine_audio、refine_image、refine_video。
Python计算 r_i = #{j : p_j < p_i}，所以r_i是0..4的整数。对于表示出的有限浮点值，
若p_i<p_k，则严格小于p_i的集合包含于严格小于p_k的集合，后者还包含i，因此r_i<r_k；
若p_i=p_k，则两者集合相同。因此序秩完整保留这些浮点值的大小次序和平局。
严格最早argmax保持不变。这没有使用数值近似量化，也不保留概率距离或概率分布。

浮点MLP、tanh/softmax和排序都在Python/NumPy执行。HIA只接收budget、steps和五个整数序秩，
执行已经通过v3验证的25操作整数资源/动作门。此声明不是完整MLP或CE/NDU solver已原生化。
没有对解析实数logit作精度保证，只保持Actor当前浮点输出的顺序。

## 固定输入

全部六个已训练固定末迭代模型，不选择其中表现较好的模型。
原learned_control.environment以context_count=128、seed=202612182生成12维context，
数据哈希为1f35bddd6627bfd45e2c3abb9244c6a1c1c3d13b8650e39e628e91364f6da053。
遍历6模型×128context×h∈{0,1,2,3,4}×quality_bits∈{0..15}，budget=h+1，共61440例。
其中12288例h=0必须emit，49152例h>0使用五动作排序。任意负预算等域外情况由独立v3门实验覆盖，
此接口实验不把它们送入严格限定域的Actor。

每例调用Actor.infer一次，以其greedy_action_index为对照；Python计算序秩后实际调用
从已发布hex恢复、核对SHA256并加载的ELF。接受标准为61440次原生返回全部相同。
不调用VM重复已经完成的独立门验证，也不调用训练/优化或Bellman evaluator。

## 保留证据

冻结输入文件记录actor发布提交、九个actor文件、两个环境源文件和三个原生证据文件的身份。
原生共享ELF SHA256固定为f1ca847df38ff0ee546bd45dcdf5ee800758348e64f938fa317acba2f0860039。
输出保存每例的模型/context/h/state索引、五个序秩、actor动作和native动作，共11列。
所有概率按执行顺序以五个小端float64编码，保存整个流的SHA256；不声称逐例JSONL存有概率原值。
概率可由固定源、权重与context重算。统计给出每模型动作次数、平局向量数和差异。
新结果目录禁止覆盖；源或协议若需修改，必须重新冻结并发布后才能执行。

这是一项确定的管线接口一致性测试。没有真实模态输出，没有新的策略质量、训练收益、
量化收益、速度提升或全模态大模型可部署性的结论。计时仅供复现估算。
