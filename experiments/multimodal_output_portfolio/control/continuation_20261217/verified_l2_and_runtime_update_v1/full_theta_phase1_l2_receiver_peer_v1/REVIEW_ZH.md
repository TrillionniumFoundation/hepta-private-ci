# L2 Phase I 三端点独立数据接收：源码与合同 peer

## 结论与边界

对最终接收器的静态审阅未发现会阻止 ROOT 按冻结合同启动一次独立接收的逻辑问题。这个结论只涉及已读源码与具体输入／启动合同，不能代替接收器的实际正常终态、完整文件验收或科学门的结论。作者与本 peer 均没有执行、import、AST、compile 这些候选，没有调用 H、模型、VJP、优化器、求根器或项目测试，也没有移动 Git ref。

原 L2 作业正常退出以及三个候选的概要结果，在本次 peer 前已经由 ROOT 通知。这一先前暴露已被原 FIXED_MENU 披露。审核仍完整覆盖三个 λ 和原来的所有门，不用保存分数选择验证菜单。本文不把已报告的 thetaF=null 预先写成接收器应输出的唯一答案。

## 已完整审阅的对象

完整读了 receive_l2.py 的 1,043 行基础版本（66,087 B，SHA256 e3c57c45b9cf9914edee4b220dafee4943d895125d79e9ede8e26354bf10a863，Git 5a35dd2a0b2c8e5feb8c265244d6e9d305f2f376）。五段本地完整读回与正常 immutable Git full-fetch 字符逐一相同。另核 endpoint_data_core.py 相对已审旧 core 的全部三个差异块；其余三个 data helper 的旧完整审阅继承，当前接口重新阅读和字节相等核对均单独记录，不能把继承阅读冒充本轮全文件新覆盖。

完整读 INPUT、PROCESS、FIXED_MENU、WORK_BUDGET、RECEPTION_PLAN、README 与原正常进程终态，另回读生产者 structural_report、quality_status、restoration_decision 的完整对应段。后加的源码大小准入增量及最终身份在末节单独记录。

原 e3c57 版本相对于此前 bbd63／Git 5288f5d99055b010ad6429243637b723eccfc696，只增加 10 行、778 B：将已重建叶质量／三条 law 概率写入观察，报告引用同一列表。完整旧正文加这两个插入点与新正文相等，没有新增评分、模型、求逆或选择调用。

## 参数验收与范数失败

每个候选使用同一固定 827,123 词 θ0 和完整保存的 F64 direction；λ 依次为 1、1/2、1/4。CORE.verify_endpoint 保留原来分离的 F64 乘法、F64 加法、box4 投影、独立整数 F32 RNE 顺序；不能替换为 FMA。完整候选字节、16 块统计、位变化、数值变化、投影次数、精确 2^-298 平方和与原 edit/layout 相互绑定。

原 core 会因实际 L2 超限而抛异常，无法接收一个合法的科学拒绝结果。新差分改为返回 actual_L2_at_most_one_eighth；choose_restoration 显式合取该布尔门，wrapper 比较生产者保存布尔与独立重算布尔。质量可行、局部 cell 状态、参数帽分别报告，norm=false 不会被误写为数据损坏，也不能混进接受候选。core 的 normal 仅表示字节关系通过。

此任务不从历史 48 梯度重构 direction，不重新计算 48 个 exact basis norm 或 2,304 个 Gram 元素。direction 是完整身份绑定的输入。不能从逐词 F32 更新正确倒推出原 VJP 或优化方向正确。

## 媒体、原 train bank 与共享状态

原 bank manifest 的 8 个 train packet、72 个 train 文件逐字绑定，只新解码 32 个 target。旧 MEDIA.target_data 的 train+eval／64 target 菜单没有被调用。全部 8 个 baseline 和 24 个候选 ZIP 都经过 I.verify_tree、MEDIA.archive_quality、RAT.tree_snapshot 三层数据核验；每个 ZIP 的 76 个媒体都重新解码、评分、计算 feedback。没有调用旧负结果接收器的“媒体字节相同即可继承”分支。

I.verify_tree 使用的 shared_actor 字典在每个 checkpoint 开始时重新置空，只在该 θ 的 8 个 context 内共享。不同 θ 可在同一公开 key 下合法改变策略，不能用跨 θ 缓存阻止这一变化。保存的 head SHA／调用账本只作为身份和顺序证据，本包不反向认证神经 head 数值。

固定工作量包含 32 档案、2,432 次实际媒体解码／质量／feedback、38,912 个反馈 F64 词以及 32 个 target 解码。数值质量项、feedback 项、text edit cells 上限分别为 19,066,880、19,105,184、2,413,152；这些是输入菜单的静态计数上限，不是已经完成的实际 checkcount。

## 概率律、有理证书与公开分区

RAT 从保存的 F32 actor 词精确重建 continuous_q、fine64_q、legacy_hamilton16，保留合法动作、整数分配和 tie-break。三个 profile 都保留。mean 与 variance 独立用有理二阶矩核对；cubic 仅检查保存的 Q80 两端、相邻格点与两侧多项式不等式，不重新求根。四 cohort 最多 2,688 个局部证书、960 个 implicit 证书和 1,920 次端点多项式检查。

旧 entropic 证书输入与保存结果仍绑定，但没有重新进行 exp/log 严格计算。最终 RATIONAL 报告和 scope 明确保留这一条件性；不得把新 cubic 检查说成 entropic 全链重证。

root 类和全 cohort 的 child(context,leaf) 成员从实际 literal bytes 重建，不按 opaque 标签或旧策略分组。若 child alias 横跨 root 类，先保存完整全局诊断，再拒绝形成合法 nested partition；不拆分 alias 来制造通过。该情形会产生接收失败／不完整状态，不能声称科学可行。局部和跨 context 分组都与生产者结构记录完整相等。

每个 θ 的 19 个实际文本 payload 与 target 字节比较，同时独立检查 73 叶文本质量。三律都可用时各有 32 个 κ 门和 32 个显式 θ0 非退门；不可用 law 保留其 32 个 None 位置，不能用零值或可用子集替代。

## 选角及负结果

CORE.classify_actual_endpoint 与生产者使用相同 target=max(κ,Q0)、最大缺口和总缺口。全部动作支持、文本、完整性、值域、原 θ0 非退和实际 F32 范数必须满足，真实缺口还须严格字典序下降。选择按最大缺口、总缺口、实际编辑平方范数、固定 λ 序排序。使用完整分数分母或共同 2^-298 整数单位排序等价。

CELL_EXIT 与 PARTITION_CHANGED 是独立诊断，不自动覆盖真实门；跨 cell 候选仍按预先冻结规则判定。原 NDU 不参与恢复点排序，heldout 不被读取。完整 TRAIN_DECISION_FROZEN 与逐端点记录都由新数据计算重新构造后比较，不预设一定接受或拒绝。

新报告保存全部 32×73 叶的四维质量、三律概率、原叶序与完整 ZIP SHA。这些输出足以支持下一独立精确贡献分解，但本接收器没有预先执行该分解，更没有用分解结果重新选步。

## 正常终态与预算

接收器先核原 57 件完整名称、大小与 SHA，完成数据计算后再次完整读回已消费的原件和依赖。956 B 的 ROOT 原终态有唯一 job1a295b4904e-d253-118e、exit0、succeeded、完整且持久的输出声明；它是已保存的原工具响应，不是由 RESULT 内成功布尔推断而来。当前 receiver 自身的终态仍须由 ROOT 另行实际观察。

工作90 CPU／140 wall，发布软99／硬100 CPU／150 wall，service155，控制等待170 秒，1 GiB／swap0／CPU100%／CPU0／nice15不变。历史运行用时只是预算依据，不能保证本次正常完成。所有输出 exclusive 创建；失败保留已写前缀和可完成的 FAILURE／manifest。预算、输入或解码失败不能改写原科学作业结论。

本 peer 不关闭的事项：历史 VJP 微分真实性、新 Gram、basis norm、direction 组合的独立重构、优化全局最优、神经 forward 重新验证、encoder 训练、泛化与部署。

## 最终源码上限增量与冻结身份

ROOT 要求新接收器的完整源码上限显式一致。最终 receive_l2.py 为 1,047 行、66,362 B，SHA256 0440e7f608faebec90f687469ce541f0850d0e26fd852257e440a73742731e7f，Git 0b7f05ebe9e0f82354011d77ef66f31eaf953a01。新常量 SOURCE_CAP=131072，加自身大小／INPUT字段一致检查，加预算同字段检查，helper准入增加原固定size的上限检查；共四新增行、一修改行。独立逆文本运算与已完整审阅的 e3c57 正文完全相等，没有改解码、数值、科学菜单或选择逻辑。

最终 INPUT 为15,665 B／SHA e851252627ae5cb7a9a88e011527f2ef7ed277422d30bc719add2a4499dec3f7／Git 2d13ee8ca58cbf7f101d80cffd2e804c392923ad；PROCESS为4,814 B／SHA dc88af05f7b53661dfefb868be1ca2f6d17a17cf64d598e260d9381d0e9f4b23／Git 84a4591152b393a6c87d12262e33c07ea02b3d1c。实际 H 参数现在位于 PROCESS.request，外层是描述性合同，不能把整个外层对象发送为 tool 参数。INPUT只改变receiver_source、work_budget以及source_file_cap_bytes三个顶层字段，原科学输入、全部历史原件、实际57件、runtime及科学门未改。

最终作者 DELIVERY 为8,758 B／SHA 3be9fc6895b4d6eff2722753e21c77a0bb7f46ebd347ff7f36f6ed88c0e223fa／Git 7da48f5048572b83cadf4940f530ce85b842dd2d，绑定15件、358,141 B。五个source总241,996 B，单source≤131,072 B；单INPUT≤65,536 B；普通数据文件仍≤8 MiB，不能把这三种帽混为一谈。

本轮只读metadata记录89fdea正常exit0，157个显式比较中156个成立；唯一不成立的是本peer用difflib生成文本与作者保存patch文本逐字相等。3ca4d7保留了首个不同点：两个diff算法使用不同的合法行匹配，不是源码身份变化。随后9e5ef7正常exit0，2,742个逐行metadata检查完成两份保存patch的完整应用重建：core三hunk及wrapper十五hunk的原上下文／删除行均精确，重建postimage分别与ca755257和0440e7f6全字节相等。这些工具原件均封存在本peer，不掩盖先前的false比较，不把metadata计数称为科学测试。

最后结论仍为：无已发现的静态执行前阻断；仅允许 ROOT 在完整metadata stage和自身审阅之后，使用最终 PROCESS.request 唯一启动。实际接收、真实checkcount及科学状态未由本peer预填。
