# HIA native gate 与真实共享 owner：实际结果

源40c9d14ae846e570b58bc878b8155509243b958f，请求b4be3716e8ed5dc47aae5fa2629dfcd0dfe58fb6，根执行冻结2c6fb74d236d3a2a4fa1a98fe4fc159d20808f68。唯一原生job为1a28945b165-774e-5633，request digest为9ee66131abe0954a70dc7ee175e3e5ae2f9800c02326741f5c4b1065ebbb3314，实际succeeded/exit0、无timeout，原生输出完整且durable。

## 已实际发生的串联

模型前DATA_ADMISSION通过原24个checkpoint身份；HIA_ADMISSION实际加载既有13728字节shared library，SHA256 784f46fa14700d775369fe57cde39b8413f1007bcfc8cfe706ffe5046c0fc2a4。当时Torch未导入、native gate调用0。没有编译、替换binary、改权限或张量后端。该.so的执行前后Git blob始终44e30028f9dd1ddcf5b9aa829cd92d31379f74a6。

| 真实owner状态(k,B,H) | 四个预定score | native返回ID | 由ID提供的实际动作 | 新模型调用 |
|---|---|---:|---|---:|
| 0,16,3 | 0,2,1,-1 | 1 | advance到1 | 2 |
| 1,14,2 | 0,-1,2,-1 | 2 | advance到7 | 12 |
| 7,2,1 | 1,-1,-1,-1 | 0 | paid FINISH | 2 |

3次native entered/completed均完成。H由同一owner已完成事务数导出，B为真实remaining；选择前后owner与独立模型meter完全不变，实际begin再校验相同token。旧revision与closed owner的两次选择请求均在FFI前拒绝，新增native/模型调用均0。原六个物理预算边界拒绝仍通过。

独立进程实际通过旧12组与新3组全部检查，新3组分别核对精确binary/ABI准入、native输出与同owner实际目标/费用的耦合、两个零FFI拒绝。独立读者没有加载gate或模型，没有再次执行生成。

两个原prefix NPZ及终端数组与旧参考字节相同，整个68970字节OUTPUTS.npz也与前次continuation成功原件完全相同，SHA256为2ad8cfe28bffa65f5159973c6e1e4d2660c747812bab4abf754c4f2fba2ec57e。37层整数账本、原前16条decoder trace、75模型张量、RNG和原forward均通过，源与原参考前后一致。

## 实际工作和资源

本次16 batch NFE、128 sample NFE、576次Linear调用、8,782,872,576 MAC；3次FFI另列，不计为decoder NFE。记录的3个native调用区间为28.815、18.163、17.891微秒，包含该区间的Python边界处理，不是独立硬件benchmark。

科学源码wall24.03554270742461秒、CPU18.71207344秒、peak RSS688,480,256字节；SCIENCE子阶段25.248419131152332秒，AUDIT0.42307187989354134秒，outer25.751613003667444秒。SCIENCE实际UTC从2026-12-18 13:09:37.433367到13:10:02.681768，AUDIT截至13:10:03.138075。这些带计量和验证开销的一次观测不构成墙钟加速或HIA独立开销比较。

该连续路径系列的已知新增工作为34 batch、272 sample、18,663,604,224 MAC：旧schema失败2、schema修正成功16、本次HIA成功16。失败不退款，不由本次覆盖；更早launch历史unknown及未来fence继续单列，不能将34冒充包含未知历史的精确总量。其他研究实验成本不在此小计内。

## 完整原件与结论边界

全部27件远端非源原件均已按原生文件version取回并逐文件核对长度、SHA256和Git blob。results_v1包括新增HIA_ADMISSION/HIA_CHOICES/HIA_AUDIT及旧全部原始数组、checkpoint、三阶段事务、模型和调用账本；execution_v1包括原生start/status/read、两个子阶段dispatch及完整stdout/stderr、SOURCE_BINDING、START/END和传输审计。取回阶段未重跑native、模型或audit。

实际闭合的是已验证HIA整数选择器与真实共享owner的预算/动作接线。这里的rank在观察前固定，不是已学习的NDU Q值；不能将1→2→0这条验收路径称为学习到的自适应调度。旧拟合策略144条全部FINISH0、768个child全部FINISH1属于另一份证据，仍原样保留。把该策略接到native gate需另证状态/预算/continuation-plan语义；尤其root的full head不是native ID2直接跳到7。
