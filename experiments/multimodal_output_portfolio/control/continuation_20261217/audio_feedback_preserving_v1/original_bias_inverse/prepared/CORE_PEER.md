# 原 head2_b 有界逆量化查询器独立静态审阅

对象：88841fdc44faf88454eceadd61cc8fe455728187，220行/10440B/SHA256 a3f82bcc1a54949f61cd7e04344521b89e6e04c7978a11df4f8d94c4e55b7414。全文已读；接受 M281650 的 head/linear 与 T ae8ae 的真实调用、codec 1e6ede 的 Python round 路径已复核。本审阅未执行 Python/模型/AST/H/CI，不改源码/资源/ref；selector已实际运行是另一次 ROOT 事件，不能代替本查询器执行。

结论：在绑定实际模型与输入、且最后完整验收成功的范围内，未发现需修改此冻结 core 的静态阻断。函数只产生有证据的候选；不证明存在候选、单调性、全域无解、CE改善或提交。

1. F32 key[-4,4]=[0x3f7fffff,0xc0800000]，含2164260866词。负key取补/正key异或的逆变换正确；−0/+0相邻，未执行虚拟low−1。使用Python整数中点，区间宽经至多32次减半变1。上端probe先真实建立右候选，不把P(+4)失败解释为不可行。
2. 谓词逐坐标对全部152个实际原head返回PCM要求>=目标。每probe均调用model.head(h,2,sigma)的完整16000维结果；只对选择坐标做量化/finite检查以减少保存。最后baseline与final两批则量化全部坐标。不能误称每次中间probe保存或验证了全部16000个输出词。
3. baseline原PCM与152完整head结果先精确全等；所有pair必须同bin/坐标互异/sign±1/d1..1024。max(1,d>>level)共11层且重复幅度跳过，未找到pair可尝试更小幅度；当前幅度超出PCM窄域直接拒绝而非clip。
4. 每层最多1上端+32中点+1成对终核=34批，每批152head，额外baseline/final各1批，总57152。末调用进入前head_calls=cap−1仍合法，正常返回后可等于cap；没有末位多要求一调用的off-by-one。head_calls在调用正常返回后加1，异常前缀不是进入次数。
5. 两坐标全部152精确命中才记录整个pair，单边不保留。搜索中各probe reset其它bias；这不靠形式化的backend独立性取得接受，最终组合再次运行全部152×16000，并逐整数要求old+共享z，包括全部未选坐标。最终失败时不尝试未预算的新子集。
6. 最终15区间z和为0，未选head2_b的实际int32视图逐词同，最终bias finite且盒内。正常异常展开会finally恢复原bias；SIGKILL/进程丢失不能声称finally已执行。输入验证阶段在任何bias写之前，故早拒也无候选修改。
7. 与已读codec一致：F32 head .tolist()进入Pythonbinary64，乘32767/round；F32有限数乘此15位整数至多39有效位，可精确表示于F64。代码没有拿Torch round的未证等价性代替此量化。
8. success可能found_pairs为空，仅表示原baseline重现/最终原样核通过；W必须另判非空、真实改善和接受条件，不能由succeeded布尔宣告科学成功。记录的pair/幅度需重算收益证书，不能保留selector原较大d的分数。
9. 此core只改head2_b；绑定实际M时head是纯读取其余权重。完整checkpoint非head2_b部分原词、原model/route、实际h/innovation映射与保存目标等来源义务仍由W/P独立核。same-bin PCM保持反馈的定理及raw-history路径同构见正文22b640ea271654689eff02129b1089678bc1ed28；不能声称audio历史SHA不变。
10. deadline在每head前合作检查；native调用与最后全PCM/输出整合可能跨deadline，函数末没有硬实时完成证明。absolute_deadline必须来自实际外层剩余预算，normal process限额和失败前缀独立保留。没有R8门；最多128词盒编辑只给距离平方≤8192，PCM范数不等于参数范数。
11. 最终W/P仍必须从接受95899/6d982 fresh baseline与candidate训练树，核相应状态/counts/non-audio与完整性，并按candidate own law过原严格CE∧32floor，判后保留模型dev只观察。旧strict-all-B不因非音频相等而通过；输出控制结构方案不是本原bias候选，不能静默替代。
