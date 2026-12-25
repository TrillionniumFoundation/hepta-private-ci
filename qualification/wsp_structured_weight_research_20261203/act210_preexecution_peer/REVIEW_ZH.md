# ACT210 owner 与固定增益：独立只读静态复核

结论：原 owner 的 watchdog 声明和正常退出后后代清理存在缺口；已核对修订版 `3c2547091e0cc605d317c50f40762076bf1086454d413678dbfaa30226f86cd8` 的完整差异，本文范围内已处理。它选择的是诚实缩小 watchdog 声明，未提供整个归档阶段的95秒停止保证。完整40CPU/90wall资格门仍在归档和hash之后，未放宽。

本次只读原始 owner/协议、diagnose 的最终结果与成本写入段、完整 format_words 数学辅助；没有执行这些模块、源码测试、tensor/head、格式控制、增益计算或任何新的数值研究。没有修改另一 owner 的文件。

## 精确版本

- 原 owner：13592B，SHA256 `2afb98261f0c7d72bf60b1140fe7295cadfd241e0d53cce476c3156f1d7ef900`，已留在 `draft_history_v1_before_parent_receipt_patch`。
- 最终复核 owner：18122B，SHA256 `3c2547091e0cc605d317c50f40762076bf1086454d413678dbfaa30226f86cd8`。
- 配套待审协议：18927B，SHA256 `aa8807f80e30c9d619b209a16fcb09044439ad7759c83c22a0d129074343fa43`。
- diagnose 最终收据段所处文件：38835B，SHA256 `144f82997954b2e13fb013ab57ee20ba8573675f98bc42007ac61419a9d525b5`。这里不冒称重新审过整个38KB科学主体，完整主体由root审查。
- format_words：9139B，SHA256 `bcc273b675ecd7a365a89706aabb945a4854a4db91482be0a5aa10e5adc67c06`。

## 1. 完整预算与 watchdog 是两个不同结论

原代码在 child try/finally 后取消95秒alarm，后面的输出文件核对、完整ZIP创建和hash不在该alarm内。因此原`whole_owner_watchdog_seconds`不真实。但其完整owner CPU、waited descendant CPU和ENTRY_WALL观测是在这些操作之后才取样，成功条件仍有40CPU/90wall门；没有发现利用该scope缺口把越预算运行标成PASS的路径。

修订版明确写为`setup_and_child_wait_watchdog_seconds`，并在receipt说明归档在alarm外、在完整验收snapshot内。这个窄声明成立。95秒从设置alarm时开始，不能改称从模块ENTRY_WALL起算的整个owner硬截止；90秒资格门确实从ENTRY_WALL起。仅最终小receipt序列化、回读、hash、打印、exit在完整snapshot之后，且披露post-snapshot耗时。

若后续需要整个owner的强停止保障，应另用覆盖输出/归档的外层期限，并把有限kill/reap和最后收据的清理宽限单列；这不是本修订版已经具备的能力。

## 2. 子进程生命周期

原owner只在异常路径调用terminate_and_reap。主child正常返回但留下被subreaper接管的后代时，它虽然将cleanup标为false、阻止PASS，却未杀死这些进程。

最终版在正常wait后记录unexpected_owned_children，若非空就进行一次最多5秒的kill/reap；同时永久保留`no_unexpected_descendants_after_normal_wait=false`，不因清理成功把科学资格变为PASS。异常路径也保持`no_owner_exception=false`。这些清理的waited CPU进入完整RUSAGE_CHILDREN，异常/意外后代的waited wall被延伸到清理之后，避免只记主child返回前的片段。

初始child集合必须为空、Linux subreaper开启、最后remaining集合为空的结构未变。0重试、0provider调用、0自动新科学执行。

## 3. 收据一致性与成本权威

原版只将CHILD_COMPLETE_COST里的result SHA连到RESULT，没有检查其status、counts和自身数值成本字段。这个缺口不会低报权威的waited成本，但会使“完整收据一致”的声明过强。

修订版增加child cost status/counts与RESULT相等，child/result/phase各成本字段finite、nonnegative且排除bool类型；完整owner最终CPU/wall字段也检查finite/nonnegative。waited子进程CPU与真实wall仍单独执行30CPU/60wall资格门，owner自身加waited成本仍执行40CPU门。没有用子进程自报phase成本替代或相加重复计算全量waited成本。

PROGRAM绑定source/protocol、输入矩阵及承诺前0新head/0新weight；TARGET实际文件SHA、42个bool正确性位、RESULT/PROGRAM目标内容相连；假想W1诊断的文件、两组gain、两个格式和每项196608计数连到PROGRAM。所有30矩阵、5输入与210逐行record仍完整字节核对。原RESULT的实际head资格与效果判断仍由已审科学源码负责，本owner不是独立重跑神经网络。

若归档/输出检查本身异常，当前脚本可能没有最终owner receipt；这种情形只能保持不完整失败，不能由残存RESULT宣称完整PASS。窄watchdog声明不掩盖这个限制。

## 4. 固定TRAIN增益公式的纯数学复核

给定N=32*768个有限F32 TRAIN坐标，p_i=n_i*2^-149，S=sum n_i²，B=N*2^298。对于S>0，t=floor((S-1)/B)满足ceil(S/B)=t+1。令b=bit_length(t)，k=ceil(b/2)。t+1<=2^b<=4^k，故S<=B4^k；k>0时t>=4^(k-1)，故S>B4^(k-1)。S=0直接k=0。因此它是最小非负k，不是访问head效果后搜索出来的尺度。

有限F32有|p_i|<2^128，所以S/B<2^256，k<=128成立，与数值结果无关。所有原坐标至多24有效二进制位，乘2^-k后最小非零精确值为2^-277，仍远在F64正规范围内；F64的ldexp中间结果可精确表示，最后F32存储可用作独立格式转换检查。

在目标仍正规时，二次幂缩放保留原有效位，是精确F32；进入次正规/零的量可能舍入，逐坐标绝对误差不超过2^-150，符号零身份另保留。实数缩放前述mean-square界与最终存储F32的范数需区分；该误差界并不宣称一切舍入后的聚合等式完全相同。

这些结论限于已指定TRAIN统计和有限F32输入。它们没有证明不透明backend的完整RNE/GELU一致性、无label偏差的未来效果、NDU收益或P64许可域内的weight repair。
