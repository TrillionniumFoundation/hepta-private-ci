# LP 系数三端点独立数据接收器：静态同行审阅

## 结论与执行边界

在本次完整阅读及独立文本、身份、合同绑定核对范围内，未发现阻止 ROOT 按冻结合同开展一次受限数据接收的源码问题。这个结论是静态审阅结论；本审阅者没有执行接收器、LP、模型、VJP、范数核、Gram 收缩、codec、科学程序、项目测试或 H，也没有移动 Git ref。不能把它写成接收器通过、原科学门通过或已经得到 θF。

主源码为 receive_lp_endpoints.py，Git ae6e0d0bd263db04d7d4e247ad46b49ee7fe2026，84,964 B，完整 1,295 行；两件新增模块 lp_model_data.py / lp_phase_data.py 分别为 512cf3b97f01a5d4bc225c9e30672b4d08213083（12,655 B，222 行）和 61fca12f3f59fb02ff85e59017156665f03ff4ed（11,638 B，231 行）。三件均全文静态读完。旧四件数据核以本次完整正常 Git fetch 和逐字节身份核对继承既有审阅；本报告不把它们记为本轮重新全文阅读。

作者具体交付为 7ed23142f29f78ac1a70ee4e547978b1f0611871，18 件正文 254,377 B。具体 INPUT 为 490db86fc235ba5a87660b2b478513919f81f757，20,352 B，SHA256 813e225b146bd3770d16863cafbbd21c3e6a4d23a43523edc7db218be6633f06；PROCESS 为 c774cf87df37100fbd41d857f46ef8cc4cfc16d4，10,675 B，SHA256 d6163b7289cd92439613c5a238aacfaa2866ba941686b3f4a891e6edb3765ba1。ROOT 审核、独占 staging 和唯一 dispatch 仍是后续实际动作。

## 一、来源与动态绑定

完整阅读了 wrapper 的 606 行差分、phase 的完整差分、源码关系说明、数学说明、菜单、工作预算、模板、接收计划和绑定说明，并追加完整阅读具体 PROCESS、绑定回执和具体 DELIVERY。独立纯文本应用两个差分，正向得到新全文、反向得到旧全文；另核 13 个明确列出的 wrapper 函数正文完全不变。该关系核验共 17 项，不是运行这些函数。

具体 INPUT 反清空声明的 manifest、完整字节数、job、原终态及其明确 representation、normal_observation_pins、binding_state 后，和原 INPUT_TEMPLATE 的整个 JSON 及原文本完全相等。具体 PROCESS 同样能够按实际填针字段反还原完整旧模板；request 与原 request_template 的唯一替换是具体 INPUT SHA。没有修改数值、菜单、门槛、排序或资源预算。具体 PROCESS 留存的模板说明只是编制时历史，新增 concrete_dispatch_instruction 清楚要求 ROOT 完整审阅、独占 staging 后才实际调用；不能 dispatch request_template。

原生成 INPUT ae6d2c1c77216b1b3a06e1b3183e61fb684bb69d 的 SHA 为 5855dccde0fc18d7fb66f23e74eebba1523edbcacd481792bd8a01b23afe9de3，与 wrapper 固定常量一致。其 8 个 LP 产物和完整原终态的绑定反清空后也逐文本等于既有生成模板；旧 binder 没有被运行或改写以伪造终态 wrapper。

本轮完整读取两份不同的原生直接终态：原 LP 为 Git 6153fab2d77fc0191aeee17329e3f99a24343833，原端点生成作业为 Git 79d992a6a5f6581eb928dda372312637930f66f5。后者明确 job 1a296caa0c5-d253-2328、exit_code 0、succeeded、durable/complete/terminal_publication_confirmed，且没有取消、超时、自动重试和截断。源代码只接受明确声明的 direct_native_status 或完整原 MCP 文本封装，两者不互相伪装，也不查询或重放作业。

原 manifest a3b1419afd3f43efaceb22b4f91a39a9fc493bbe 有 58 个唯一 payload 名称，声明 48,113,916 B，加 manifest 7,759 B 恰为 59 件 48,121,675 B。此处只核完整已保存 manifest 与终态，不冒称审阅者已经读取并接收全部 48 MB 的原数据。真正全部原件和后像字节核验由未来接收器完成。

## 二、代理模型的数据证据

lp_model_data.py 从完整绑定的 LP 8 件、384 B 系数字节和原保存 proposal 建立联系；48 个 binary64 系数作为精确有理数读取，检查 represented L1 不超过 1。原单位的 96 行保留全部文本等号与三种分配律；连续与 fine64 共享同一非文本梯度行，legacy 使用另一行。全部 2,304 个保存 A 字纳入 4,608 个精确乘积，分别重建 signed d 和向上 binary64 dbar 的 t_req，并分别比较原 t0 与 tbar0。

这两项检查认证的是保存 A 所定义的 represented model。t 大于零只是弹性量，不能称为原质量可行；solver 的 numerical optimal 也没有被转换成实际科学通过。此接收器不重新计算 weak dual、不重新证明 HiGHS 的求解过程，也不从 proxy flag 推断神经端点合格。

48 个保存缩放、native 身份和 composition trace 的形状、位置、原件关系保留；trace 最大值仅作结构与一致性核对。该程序不从原生 VJP 字重新构造方向，不重算神经 VJP、精确 native norm、Gram、2304 次新收缩或 direction 的来源。这些边界在 INPUT、RESULT scope 和接收文档均显式保留。不能用最终 D 的字节身份冒充 D 来源的独立数学证明。

## 三、实际参数、媒体、分配律与质量

参数链覆盖全部 3 × 827,123 个 F32 字。每端点四个保护块的 291,920 字直接按原始字节复制，包括负零；其余 535,203 自由字按冻结 F64 乘法、加法、box 投影和 F32 RNE 关系核对。三端点分别共核 875,760 个保护字和 1,605,609 个自由字。实际编辑平方范数与 1/64 比较是独立科学门；端点范数不合格应留下 norm_pass=false，不把合法的科学负结果改成接收程序崩溃或自动通过。

8 个旧 baseline 档案和 24 个新端点档案全部进入独立解码，合计 32 ZIP / 2,432 个实际媒体载荷，另有 32 个训练 target 的独立解码和评分；不因某字节相等就继承旧媒体质量。每个 θ 使用新的 shared_actor 集合覆盖其 8 contexts，不在不同 θ 之间错误共享状态。仅使用已保存媒体、policy F32、目标与规则，未调用原模型、encoder、VJP 或生成过程。

root 与跨 context child 都使用完整 literal public keys 和 canonical 物理成员。若 child alias 跨越不同 root classes，原全局诊断必须保存；不能按 root 拆开 child 后声称得到合法 filtration。本轮 source/delta 保留这一行为。分区变化或 Hamilton cell 退出作为实际观察独立报告，不能用固定 cell 的局部导数结论替代实际端点验算。

三种分配律、73 叶概率/计数、Q32/payoff、原 domain 和全部 96 个质量坐标分别核对。三个端点均完整处理，未从 proxy、某个 profile 或某个 λ 的结果提前停止剩余菜单。递归部分使用原 rational 数据核检验保存的 Q80 包围证据，没有重新求根；legacy entropic 部分仍明确依赖既有 exp/log 证据，未扩大成新的独立超越函数证书。

checkpoint 到原始神经 actor/媒体输出的全前向关系、每 context 的 VJP 图以及旧 native 梯度的真实计算来源不在本次独立接收范围。已保存输出的身份、它们到分配律/质量的关系和最终 F32 更新关系可以独立核对，不能因此反推整条训练程序已经被独立重演。

## 四、实际 filter、θF 与历史参照

原 96 κ 是真正科学质量约束。Q≥Q0 仅作为 nonregression 诊断保留；本轮 prospective finite filter 为 H≤H0 且（H≤15H0/16 或 S≤S0−H0/16）。所有必要端点门、该 filter 和排序 (H,S,实际编辑平方范数,固定 index) 的关系在源码中明确，两个 proxy certificate 不能短路或否决实际端点验算。CELL_EXIT/PARTITION_CHANGED 也不自动替代原实际门。

实际 θF 只能在被选择端点同时通过完整 domain、text、actions、保护字节、实际范数和全部原 96 κ 时出现。数据接收器 normal exit0 与科学候选可行是两件独立事实；完整原科学负结果仍可正常接收。原失败前缀则不能冒充本包要求的 59 件完整正常生成。

旧 λ=1、79/96 的参照绑定的是既有正常接收原件。新程序按该保存记录重建全部 96 个正残差及 H、S，再和本轮选择作严格分层比较；历史相等时保留旧记录。这不是重新解码历史 λ=1 的 ZIP，也不移动 θ0、半径原点、κ 或训练/评估划分。新轮内部选择先完成，历史保留只作后续明确比较；没有用全局 NDU 分数替代恢复判据，也没有启动目标训练臂或 heldout 选择。

## 五、观察日志与资源合同

新 lp_phase_data.py 针对原生成的 60 个 scope、120 个 event、122 个 raw snapshot 核对完整固定日程。检查不只看 recording_failed=false，还包括 ID、顺序、父子关系、LIFO、entered/closed/normal、无未关闭 scope、无记录错误以及完整 runtime 副本。11 个字段对应 1,342 次字段检查、1,331 次相邻比较；120 个时钟差与 420 个计数差分别保持原含义。

嵌套耗时是 inclusive 区间；峰值 RSS 是进程累计峰值。不能将它们相加称为独占时间、分阶段内存消耗或优化速度证明。新生成没有范数重算，因此此日程的 0 个新 norm bins 不表示丢失旧范数证据或重新证实旧 norm。日志完整与数值正确也各自独立。

每源上限 131,072 B、输入 65,536 B、7 源 275,989 B、11 件 staging 303,860 B 已逐针核对。工作限额 90 CPU / 140 wall；publication 99/100 CPU、150 wall；service 155 wall；外层 H 170 wall；1 GiB、swap 0、CPU 0、nice 15。没有 HOME、home 或 CODEX_HOME 覆盖。读上限 768 MiB、检查上限 48 M、9 个正常输出及独立 bounded failure publication 按原合同保留。本静态审阅不声称实际耗时或峰值已测得。

## 六、接收范围与保存方式

本轮有 145 项实际纯元数据/文本绑定检查和 17 项实际纯文本关系检查，合计 162 项；它们只处理已保存文本、JSON 结构和内容身份，不执行候选源码。完整检查列表、差分关系、阅读范围和原件身份随本 peer 包交付。静态报告没有填入将来的 receiver RESULT 或 checkcount。

当前产物以正常不可变 Git create 后完整 fetch 等字保存。预定目录为 /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_lp_endpoint_receiver_peer_v1；本地 executor 不可用，未声称该路径已落盘。ROOT 可按具体 11 件 stage map 检查目标环境，沿具体 PROCESS.request 唯一执行接收器，再独立验收实际输出、完整终态与全部原件后像。此前所有失败与 UNKNOWN 历史不因此改变。
