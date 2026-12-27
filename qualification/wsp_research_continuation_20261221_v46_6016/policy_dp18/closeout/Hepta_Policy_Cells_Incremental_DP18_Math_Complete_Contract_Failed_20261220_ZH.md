# 策略分段 / 增量 DP 新18项：数学用例完成，原执行合同失败

日期：2026-12-20。唯一原 key：`wsp601614-coordinate56-policy-dp-functional18-20261220-v1`。根唯一调用 tool235ec2 返回 exit2。本报告保留原失败，不重跑18例、不修改原RESULT/TERMINAL。

## 实际结论

18/18合成数学用例全部完成，逐例passed=true；functional、incremental、original-core三组预冻结计数完全相等。全局结果仍为`FAILED_WITH_RETAINED_PREFIX`、passed=false、exit2。

唯一断言失败位于所有数学例和操作数检查之后的`not denied`。Python尝试读取6个目标模块的`source/__pycache__/*.cpython-312.pyc`，audit hook正确拒绝；普通source loader把OSError当作bytecode不可用并回退源码，所以18例仍完成。原合同要求没有denied capability，不能删除这6次记录或把总结果改成通过。

因此必须同时保留两条事实：固定数学例实跑成功；原封闭加载及整体执行合同失败。这不是18数学例失败，也不是整个资格通过。下一loader修复不会产生重跑18例的权限。

## 完整实际工作

12策略例共14条仿射行，20个cell、9个switch；实际64次动作查询、60次F32 rank解码、37次二分、9次策略变更、3个零原字封装检查。singleton、相反斜率、同rank原子变化、mask和first-legal tie的完整输出均保留。

6个DP/拒绝例中，新后端9次full seed、10次incremental，54行recurrence、46边项、18祖先顶点、8反向边检查、13策略变更；原完整core独立19次full DP、76行，全部逐状态等于字面预期。2个预声明错误例的原错误文本保留，未发生部分策略写入或错误图DP。

日记154条，含18个CASE_STARTED和18个CASE_COMPLETED。RESULT为12,764B / `61a17c42a765ca525a1e76e86bf52776a9a8f79f3bbde39a5a6178e70dbb6e3e`；事件23,802B / `3950c918ec3260bdfd77bf034b2243059fee3f4035bbc8f719eba4f6aee53925`。完整六个actual文件、原准备、根准入及工具回执随包保存。

## 另行字节读回，不追认原末尾guard

原程序在not-denied失败后进入finally，末尾源码、解释器和资源读回没有运行，RESULT也没有`original_inputs_unchanged=true`。

本次单独只读核对12件READY绑定准备文件当前字节与原pins一致，解释器当前whole SHA一致；并核六件actual互相SHA、154事件、18逐例记录和预冻结操作数。记录为`POST_EXECUTION_BYTE_ONLY_READBACK.json`。它证明的是这次后续读取的字节身份，不能追认原guard已通过，也不能重建已结束进程的末尾RLIMIT/affinity。

根最初保存的637B工具本地JSON将output引号错误嵌入，外层parser在char106拒绝；原字保留。根从原typed functions store另存703B有效外层JSON，并提供`ROOT_POLICY_DP18_EXEC_RECEIPT_SERIALIZATION_REPAIR.json`。本审核其中结构化stdout对象与实际TERMINAL完全相等。坏本、重新序列化本与修复来源说明全部保留；没有新执行，也没有把派生本冒充另一条工具调用。

## 成本及范围

原进程CPU快照0.106474695秒；模块CPU delta 0.06665664999999998秒；模块wall 0.07036580100066203秒；maxRSS 24,064KiB。工具报告wall 0.017799308秒属于另一采样范围，不相加、不冒称wait4。runner未调用wait4。

原封套保持5/6CPU秒、15wall秒、256MiB。真实模型、实际Actor、真实177 DP、当前H/V读取和模型候选均0。旧25RN32及旧18rank/ball未重跑。这里的合成DP是已完成的真实功能成本，不能笼统写成“零DP调用”。

## 加载机制与最小后继

随包保存安装的CPython `_bootstrap_external.py`：69,428B / `e6ad72f3f0f9b65c99ab52598cd02ab748511dcdce1dd51f18dace9be9a680c6`。其SourceLoader.get_code先尝试读bytecode，OSError后转源码；`sys.dont_write_bytecode`只控制后续cache写入条件。这与本次实际审计路径一致。本审仅引用随安装分发的源码，没有额外证明其与解释器冻结内部对象逐字相同。

后继只准备直接compile/exec已验证内存source bytes的加载器，固定依赖顺序和module identity，不允许未绑定cache读取。原18请求保持失败且不再执行。新有限资格只检查loader本身的合成模块、错误pin/身份、编译失败和执行失败清理，0目标算法调用；新唯一请求另行冻结供根审阅。
