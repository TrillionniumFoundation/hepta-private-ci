# 独立真实训练后继：context_ndu × 1 update — V1 baseline

状态 SOURCE_ONLY，尚未执行。两个文件的34行差分（21增/13删）实现一轮真实短程；父37源包4ce2f1fd0f5f3d2c5869f220bd7497bc6570d93d和原33源/4×6 actual原样保留。没有recentered successor：gate149和training_updates104的同一旧aux_eta/aux_lambda比较逐字不变。

## 真实调用与完成范围

隔离science_repo仍用原canonical qualify_training.py和原8个必需CLI参数。SOURCE_FREEZE.json完整37条：仅experiment/runner两项相对父37变化，其余35全同。原ENTRY/environment/14输入loader、pair、Meter、Fence、forward_dataset、replay_gradient、update、restore和retain_current完整接通。

experiment仅遍历context_ndu；runner拒绝其他arm并仅range(1)。update原range(6)和步长2^(-6-j)、原observed-U/Armijo条件、dyadic条件合取不变。完成要求唯一context_ndu、恰有1个update记录、候选≤6、源/输入/RNG不变及实际初/终validation/test。只有实际接受1步且完整保留才PASSED_SINGLE_CONTEXT_UPDATE；完整但未更新为COMPLETED_WITHOUT_ACCEPTED_CONTEXT_UPDATE，原CLI exit1。失败/未更新/留出下降不重试。paired_objective_comparison_executed=False，不把单arm称mean/NDU配对实验。

## 14输入与heldout的准确已有保留范围

INPUT14_CONTRACT.json固定原manifest SHA c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b。完整旧loader逐字锁13个non-manifest文件和总14项，原I/S step100权重、context heads、源行、标准化、mask/length和labels不入模型均保留；没有声明新live输入位置已验证。

原evaluate两次初态和两次最终heldout都实际forward并记录128终值、逐例MSE、generation与指标。重要限制：原evaluate仅phase=final时retain_predictions并写4个FINAL.*.pt，初态没有保存完整reconstruction。FINAL已有reconstruction/per_example_mse/continuation/lengths/rows/generation，尚未单独保存target/mask。这一V1 baseline如实保留该现状；Root最新要求的完整before/after输出素材将另封仅retention的窄增量，不增加forward、不扩原I/O帽。

训练首遍128与同Fence16块真实replay梯度后，最多6个真实candidate law；每次见证在接受前保存。最终train摘要只复用已实际生成且content/参数匹配的law，明确无另一次forward。原梯度点/梯度、CURRENT、逐候选证据、actual_work和时间完整保留。

## 资源与解释

静态至多12次full128预测（初/终heldout4+训练首遍1+replay1+候选6）=192个B8、16次真实model backward；context dense-forward MAC≤1023541248、block events≤141312、output Tensor bytes≤29982720。保留原4scalar preflight roots/4backward和7baseline roots后，scalar forward≤22/backward≤5；附加integer root≤6，成功Fraction ops≤5022，6witness保守393216B。原Budget/Trace硬上限不改，静态短程界不冒实际结果。

原450/540/600秒、单CPU/Torch1/interop1、AS16GiB、source2MiB、公开32MiB/单件4MiB、private64MiB及32文件原门不变。下一物理owner必须绑定本短程schema/status和完整内部文件，不能套原4组或full133完成条件。当前仍需真实normal资源/环境/14输入/独占root/完整source准入；本包不派H。

Y仍重建代理而非真实净终值。MAC/输出/backward/墙钟/证据I/O只是旁账，单arm不能证明优于mean或自然同语义跨模态。原document仅file fsync、CURRENT postreplace失败界保留；任何磁盘文件存在不独证成功或生产激活。

先独立27资格实际通过并完整回收，再由Root冻结唯一真实短程normal请求；之后应真实测量权重与heldout，而不是以源码资格替代训练。
