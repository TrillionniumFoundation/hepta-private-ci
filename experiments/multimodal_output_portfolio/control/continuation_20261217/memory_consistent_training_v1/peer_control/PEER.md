# Memory-consistent training V1：独立路由与梯度接口静态审阅

1. 结论：在本次限定的源码、固定 H2 展开和解析梯度范围内，没有发现静态阻断；不要求修改冻结 M 或验证源。实际标量/梯度逐字相等、Q3 头哈希相等、资源和正常终态均仍待 ROOT 运行验证，本文不是实际测试通过记录。
2. 主包 4b58ec75939d2df87821fece6f5b92214effabb5。模型 fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c（43,245 B，806 LF 行，SHA256 bfe3c22bc05fd252a95a35264067e5facf6c968cac2b0b98f80d278edea94779）；验证源 048c5453f8f38861e0f71a1274132dbf19b2ce61（32,288 B，591 LF 行，SHA256 341c7e0cf1ee05942f3314d7849a06c884e588b66e3a6792f33bac05bbc7117d）。
3. 正常 Git 全字取回上述两源、旧 M 281650ab9c84f747bf87d44b771c5837e12ae51b、delta 894e64b82e67f2f60da2c1ac4b358c82eeca9c98、合同 88beb9243e03105f2b5e3e19696688194fdfdfe1、梯度说明 e46b6738d609afe914abd2dd56b2a8698cf78cae、INPUT cf1ada8d82b82750059ee77ed4cd329b846c783a、预算 b65db38c74c51ad8160a75b6cd61dce433427ad6 与 closure 40c3fdd1d1e0ef467669569b7e8f45291b522de9。
4. 实际阅读范围：完整 591 行验证源、合同和梯度说明；M 两个改动函数以及 initial/head/policy/advance、载入/布局和参数冻结正文。8 个唯一替换逐步核 SHA/字节，并正反恢复全部 M。其余 11 个顶层文本块（含 NeuralMedia 类及旧 repair）逐字同旧已审 M；本轮不重复声称对未改 Hildreth 作新执行或新算法审阅。
5. 重读实际 Q3 T ae8ae423f7811f6b896e9da2039fe07a426b9b0f 的 tree_record 与新增 memory builder/record（163–190、362–474），核本轮 76 次 head 的顺序及字段；只读该源，没有执行它或重新接收八个实际树全部 payload。

## 真实调用和链式导数

6. soft_partition 的 text_route 为 keyword-only，默认 current-h-v1；只接受两种固定字符串。默认分支的所有浮点操作保持旧次序，新增 c 引用不执行数值复制。propose 的实际 loss 调用显式转发 text_route；原软步、Hildreth、R8 与权重裁剪正文没有变化。新增 proposal 元信息两字段意味着完整 proposal JSON 不再宣称原字相同。
7. 内存分支取 c=h0，而非 detach。递归向每一个子调用传同一 c；只有 action==0 的文本 head 使用 c。其他模态、policy 和 advance 仍消费当前 h。创新仅在原 head 内施加一次；没有目标、保存 payload 或 packet ID 被接到 head 输入。
8. 在可微点，一个文本发生的生成器导数包括 direct-head 导数和 head 对 c 的导数乘 initial 对 theta 的导数；所有发生对同一个 c 的贡献累加。当前 h 的状态、软反馈、非文本和 policy 路径也保留。115 个 policy 参数 requires_grad=False 并不切断 policy 对 h 的导数。
9. min/clamp 的边界和并列处只主张原计算图选定的导数，不能据此声称处处经典可微、离散 UTF-8/整数 counts 的梯度，或共享网络的全局最优。新增路由只闭合一处 training/inference 输入不一致。
10. 三次 forwarding sentry 进入实际 propose，依次检查默认/current/memory 的同一 model 与 packets 对象及 route；自有异常在 soft_partition 入口中止，finally 恢复原函数。它不计算该次 loss，不做 backprop、参数更新或 repair，合同对此没有扩大宣称。

## H2 参考和梯度范围

11. reference_memory 不调用新 soft_partition。独立展开 root STOP、8 个首步 (a,s) 条件、每条件 STOP 与 8 个末步 (b,t)，终端费用和深度对应，两个条件创新权重各 1/2，八 context 最后平均。
12. 手工逐式对应可见：每次乘 p、加条件项、除 2 的操作顺序与递归版本相同；初态 c 在两层文本头保留，h1 的生成仍依赖当前状态和本次 soft feedback。共用旧 quality/feedback、fee 和 model 方法是已声明范围；这不是独立质量评分器。
13. 四次完整 autograd 请求均取全部 14 个 generator 参数块加八个 initial 张量。每份 827,008+128 个 F32 词共 3,308,544 B；记录逐块布局和完整原字。old/default 与 recursive/unrolled 分别比较标量、完整梯度、布局和完整记录调用，未用仅比较 loss 或梯度 SHA 代替原字比较。
14. explicit-current 和 factorized 两组只比较前向标量/调用，不能继承为 factorized 全梯度等价。三次 entry sentry 也不能替代真实 propose 更新后的行为验证。
15. T 的执行顺序是四个初始头，再 a=0..3、s=-1,+1 的首头，各接 b=0..3、t=-1,+1 的末头，恰 76/树、19 文本/树。两个 memory 实现各核 8×19=152 文本头，合 304 次对照；TracedModel 对文本检查 state is 原 initial tensor、完整 head F32 SHA 与实际保存的 pre-innovation 输入词。
16. 实际 inference T 在 no_grad 下 clone 初态保数值；训练必须保图，二者用途不同。上述文本对照不证明 soft feedback 后的 h、非文本头或连续 policy 与实际 byte-decoded/counts 路径相等；合同与结果字段明确保留此缺口。

## 24 个解析检查与有限资源

17. 固定四个 mask 全为 1，按 4×4 展开 c_j=tanh(u_j)。文本 logit [0,0] 对对应 adapter_b_j 的导数为 W_j(1-c_j²)；非零创新再乘 (1-private_j²)。源码以观察到的 F32 c/private/W 代入双精度公式，按预固定 64·2^-24·max(1,|W_j|) 比较 16 分量。
18. 每 context 按 sigma=0,-1,+1 作三次 autograd，前两 retain_graph，最后释放；八 context 共 24。还须至少一个预期分量大于四倍容差，避免全零链的空检查。没有有限差分选步、开发数据选容差或实际 backend 统一误差认证。
19. 七个八 context H2 运行是 4,256 头、504 policy、448 advance、56 initial；解析式另加 24 头、8 initial、24 autograd。因此冻结总数 4,280 头、64 initial、28 autograd、32 次训练 target decode、3 sentry，分别核 entered/returned。该计数不包含执行任何候选 proposal。
20. 结束前完整 checkpoint、layout、460 policy 字节、Torch RNG 和全部输入版本再核；model、实际 seed 与冻结 Q3 functional 角色分明。验证本身不更新已接受 Q3 模型身份，也不执行预训练 encoder；会实际执行已存 embedding 上的 initial adapter。
21. 本轮全文看过生命周期与失败出口，预算固定 120 s/1 GiB/CPU100/nice15、active 100 s/出版 112 s、CPU100/101、单件4 MiB及总16 MiB。18 文件 cap 合 14,548,992 B。实际完成/RSS未观测；资源、输入物化与正常请求的完整独立审阅由 repo_audit_v2 分工承担，本文没有重复冒领该范围。
22. RESULT 可能在最后读回失败时已部分落盘；正常退出码和完整原件接收仍是必需条件。不能把成功样式的文件或计数前缀视为完整验证。计时/调用进入与返回不混为一谈。

## 交付和保留边界

23. 独立静态记录 d305bca1774ecc3b2c47f91c8fc49cf2478a3279：85 条正核，另保留一条自有字符串 reader 漏写注释单词 the 的假阴性，已用实际全文修正；没有未解决失败，候选源未改。检查只做原字、JSON、hash、手工微积分与计数，没有 AST/import 或实际 autograd。
24. 实际本轮运行结论仍 null。即使验证成功，也不能称新生成器优化成功、CE∧B 通过、native 同值或泛化改进；软质量/软反馈/连续 policy 的其他差异保留。当前固定训练文本均值已为 1，历史 strict-all-B 饱和，任何未来准入规则需单独冻结，本文未改变门。
25. 无候选/模型/solver/H/CI/ref 执行或写入。本文和检查作为 Git blobs 保存并逐字回读；ROOT 保持唯一正常执行权。
