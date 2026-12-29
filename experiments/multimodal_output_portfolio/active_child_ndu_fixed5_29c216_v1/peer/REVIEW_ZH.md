# Gain-continuation V1 独立源码审阅

## 结论与覆盖

**HOLD：MF 53f349d9f27b49ed58d20230ae809ea1226687c9ec4e24ee6f3c549947fb33ee 不得进入科学执行。** 已确认运行阻断 GC-B01：中心反向阶段没有恢复当前行 packet 身份，完整数字 stencil 请求保存必失败。另有 GC-P01：协议写每行 Recorder186，实际固定代码为194。全文审阅新21个Python及列明协议/模板，并核必要继承接口后，未发现其他确定执行或梯度阻断。

完整源码ZIP 1,215,593 B / b887218dab25dd019ee92e0235ad3aa969df78cf6deaee5d7aa0c934e96010ee，312成员全部SHA/CRC/EOF/磁盘原字一致。311 payload+MF，151 Python仅AST/compile，无警告。分层核Active268+MF、Joint240+MF、paired186+MF。身份/AST全覆盖不等于所有继承正文重审；READ_LIST.json严格区分全文与指定接口段落。

本轮0候选导入、0数学函数、0forward/VJP/FD/model/codec/native、0目标读取、0H调用、0Git ref/index改写。

## GC-B01：中心反向缺失真实行归属

精确调用链：
1. gc_qualification.py:80为生成行调用set_phase(case+"_row"+str(i),packets[i].identity)。
2. 第83行仅传case+"_objective"；第93行仅传"center_reverse"。
3. gc_retention.py:97–102的set_phase默认packet_identity=None，并直接赋值self.phase,self.packet_identity。因此两次单参数调用均清空packet。
4. gc_reverse.py:152–167的consume不接setter，遍历两实际row时也不恢复packet。
5. gc_active_reverse.py:60的C.call必须先完整保存candidate_raw.request。numeric候选原tape含真实{hint,spread,anchors}。
6. gc_retention.py:160–164的_stencil在packet_identity=None时拒绝："Stencil outside an explicit original row/mode"。

即使此前所有数学返回正确，中心第一数字模态候选PB的原请求也不能准入。此前text PB可完成不改变此结论。此处没有运行夹具或候选；结论来自确定默认参数、调用顺序和原对象字段。

最小修复须在独立版本给reverse传现有Capture/Store的setter；每实际row的任何原请求/返回保全之前，使用row["packet"].identity设置phase="center_reverse"。保留原phase名称以兼容reader；跨行聚合前清空packet。不得去掉stencil门、沿用上一行、猜归属或减少原字保留。原V1/MF/ZIP不动，修版独立root/key/profile并重新全字封口。

## GC-P01：194次Recorder.call

|每行段落|次数|
|---|---:|
|prepare_root的missing/input/initial/state_words/composed/initial_output|6|
|四次common actuator及四次validate|8|
|actual_common_raw与actual_common_parent|2|
|critic与policy|2|
|每child actor/event/drive3 + q.step16 + full_rollout1 + state_words/composed2|22|
|八child|176|
|每行合计|194|
|五N2十行|1940|

协议第40–41行少计八次gc.full_rollout。它们cost为零，仍是实际named calls，完整原请求/返回应保留。snapshot、active/terminal/CE/native和独立inputs65/checkpoint61另账。运行代码目前没有186行数门，只有资源向量闭合，因此这是确定计数文案错误，不单独造成失败。修版应改194；可按保存ledger.rows补核，无需重跑数学。

## Forward与五列链

实际root400由原input/initial生成，原readout/head后真执行四common actuator。h2_raw.root_from_actual提取真实raw，未从output反解atanh。各m/sign从同一parent400真走16次q.step，再用该child cache执行单个active candidate；其raw与common parent的current raw混合。未选择raw/output各自保持原对象。terminal→native→action/context消费同一真实child，而非旧paid_branch覆盖输出。

固定支持上的alpha=1-exp(-g*tau)。selected lambda=raw_bar+output_bar*sigma'(new_raw)；candidate_bar=alpha*lambda，parent_raw_bar=(1-alpha)*lambda，selected旧output_bar=0。inactive两条恒等路径分开。gain_bar=tau*exp(-g*tau)*sum(lambda*delta)，duration_bar=g*exp(-g*tau)*sum(lambda*delta)。代码没有把已raw seed重复乘tanh。

candidate_raw PB包含固定head到feature的链。每child/column合并后只做一次readout PB，把其state bar与terminal直接physical seed相加，穿真实16step trace回parent。drive_raw位于raw+sign*DELTA内部，偏导没有多余sign。

16个真实ActiveStep context一次移交五列事务，移交前核identity/remaining，之后旧context清空；每列扣一次reverse_work，最终预留归零。不是重复reset旧单列能力。五列真实返回与receipt全部保留。

## J、H、费用和偏好

J保留原raw-log负指数CE/eta4/native C0。Stop先扣static15；paid child先扣terminal，再进C0；current在inverse外，dynamic_root再外扣；action CE外扣critic，最后两行raw context CE。terminal中的P就是active整块candidate+flow的P，不重复收第二次。费用是规范价，不宣称等于硬件耗用。

H_T/H_I/H_A/H_V是本profile新normalized event/action/context CE，无cash/C0risk。本次只用固定output-affine probe，不能称实际hard质量梯度。hard_constant要求derivative=None；smooth/lower要求完整output/raw/physical三类boundary。若provider另直接依赖theta/gain/budget/eta/utility，必须增加直接adjoint，不能默认零。

normalized CE实际保存raw与zero两路再相减。value_bar=seed*posterior，log_bar=seed*(prior-posterior)/eta；raw CE log_bar=-seed*posterior/eta。critic actor/log-policy路与terminal/native value路共同合流。H的pbar含log(1-p)和log p两路；J的native pbar含weights和increments(p)两路。

native full_state已经含psi随state变化的链。固定偏好参数不等于固定rho/kappa/A；coefficient bars仅诊断，不重复加链。原native保持真实两原子covariance，没有换Gaussian或强制C=1。

根处汇总八child raw/output carry、trace初值state、kernel/critic feature、native psi state与Stop。common四candidate selected raw PB分别一次；其余坐标经fixed head两类bar；全部feature合并后root readout一次，再initial一次、input一次。embedding返回是两路之和。

活动参数仍为16255词：八生成块+drive20+critic115；gain/duration另外返回。旧23块固定，embedding截止保存的promoted unit-F32，不包括F32/L2/tower PB。原critic22未增加raw槽，不能称观测充分/alias已经解决。该图是一层H1、两个已曝光development contexts，并非H2第二层或自然heldout。

## 固定矩阵独立核算

- 五N2、十行：input/initial各10，root10+child80 readout/head共90；common actuator40、active candidate80、q.step1280、actor/event各80、critic/policy各10。
- terminal每行9，共90。每行J action1+四H各(event4+action1)=21；两行42+context5=47/N2；五图235 cells，raw/zero470原调用。
- 每N2八LINEARIZE，合40；center八handle各一次VJP。HELLO1+40+8+QUIT1=50commands。worker start2+HELLO2+40×4+8×4+QUIT2+terminal1=199callbacks。
- center16contexts×5columns：candidate raw PB80、child readout80、physical PB80；common PB2×5×4=40；root readout/initial/input各10，critic10，event-law40。
- 五列×两方向=10固定中心差分。±2^-14，方向2^-6，clipping先保存后拒绝，无重选。2^-18+2^-8*max容差及absolute-floor标志保留。这只是有限endpoint经验检验，无统一Jacobian/曲率证书。

## 保存、reader和资源范围

所有新源码/原继承子MF、root review、原24文件预飞、环境和新资源批准先于科学。模板null/false不是实物。installer只SHA/CRC/AST，bootstrap拒绝已加载同名异源模块。

Store保持原27类、完整array字、tuple/list与alias，dense/stencil仅无损表示；文件/目录fsync及全字比较成功后才ACK。每次独立完整图，汇总真实entry引用。B01必须修调用归属，不能放宽完整性门。

reader完整核normal四原件、canonical job.id与请求、两流、source前后、ZIP全成员SHA/CRC/EOF、CAS/typed/dense/stencil以及实际node→physics→active→terminal→native和center五列candidate/readout return关联。它不重新求forward/梯度/FD，不是数学导数重证明；普通exit0或生产者close不代替其实际成功。

工作超时先武装不可捕获closing硬截止再抛WorkDeadline；统一期限min(entry+4500,work_end_or_expiry+900)，receipt/stdout/ZIP同一截止，期限到直接_exit124，不在unwind中继续大I/O。native额外CPU20/25、AS128MiB、command5s/totalIO60s保留。失败前缀不得当成功，不能自动换key重试。

science声明AS3GiB、CPU4200/4500、math3600/close900、normal4800；raw23GiB/evidence24GiB/ZIP25GiB/free64GiB。reader另AS3GiB/CPU3300/3500/wall3600。文稿明确这些是cap而非完成时间、RSS静态充分性或实测预测；聚合normal内存/共享磁盘可更早失败。未准入public600/art32或privateCPU600/art96，迁host不能静默套旧身份。

此源码同行仅支持修复B01后继续root源准入流程；科学执行及完整独立读回仍由root单独决定、实施和发布。没有实际训练、hard收益、全模型优化或泛化结论。

