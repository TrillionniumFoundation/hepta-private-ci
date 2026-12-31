# SOURCE_ONLY 嵌套重绑定验收方案 V1

## 准备与停止边界

本文件只是待审方案。尚未导入候选、构造MIB1、调用新入口或运行参考；没有可直接启动的execution argv。当前不得运行旧box面板、旧校准56例或普通Owner。根审设计后，下一阶段才冻结专用qualifier/reference/supervisor/输入展开与唯一create-only目录，再申请一次实际资格。

原基线必须逐字保持 SHA256 20418e7606520fb0dfba994288b8578051c4669c6e20a67baaf26609df7551a5。新接口/方案/证明与历史初稿分别保留。SOURCE_ONLY状态不能借旧成功记录升级。

## 待冻结的有限矩阵

### 八个正常值级提案

Q=65536，M=1073741824。所有历史是作者构造的ASCII +/-，不是取得的真实标签；所有外部ref都只是明确的测试声明。

| ID | 旧盒(pL,pU,hL,hU) | 历史 / cursor | 原I的Q30整数 | 新盒 | 原generation |
| --- | --- | --- | --- | --- | ---: |
| P00 | (1,65535,0,65536) | 空 / 0 | (536870912,536870912) | (49152,57344,4096,8192) | 0 |
| P01 | (16384,57344,0,65536) | + / 1 | (268435456,939524096) | (49152,57344,4096,8192) | 7 |
| P02 | 同P01 | + / 1 | 同P01 | 同P01旧盒 | 7 |
| P03 | (8192,57344,0,65536) | +-+ / 3 | (0,1073741824) | (16384,49152,16384,49152) | 2 |
| P04 | 同P01 | + / 1 | 同P01 | (49152,49152,4096,4096) | 7 |
| P05 | (16384,57344,4096,61440) | 空 / 0 | (536870912,536870912) | (32768,49152,24576,40960) | 12 |
| P06 | (1,65535,0,65536) | +-+-+- / 6 | (0,1073741824) | (1,65535,1,65535) | 18446744073709551614 |
| P07 | (32768,32768,0,65536) | ++-- / 4 | (536870912,536870912) | (32768,32768,32768,32768) | 5 |

P00/P05的全参数包含来自uniform初始；P01/P02/P04来自原首个+解析后验[pL/Q,pU/Q]；P03/P06来自全支持；P07来自p=1/2无信息观察。全部是解析前提，不通过调用候选来制造正确期望。

每个只检查四个参数字改变；magic、cursor、L/U保持；history完全相同且复用不可变对象；generation恰加1；old snapshot未变化；返回SOURCE_ONLY、外部认证false、coverage_verified=false、consumer_commit=false。同盒P02的32B应完全相同，但sidecar generation变化。

另设一条链：从P01的replacement再次收窄到(50000,55000,6000,7000)。它只消耗最新snapshot，不消费观察；预期generation=9、历史与I不变。使用第一次的旧expected snapshot请求第二次则必须拒绝。该链须在最终展开中列为单独调用，不能藏入八行计数。

### 四条后继轨迹，最多16个逻辑步

| ID | 起点 | 后继Y | 真参数(p,h) |
| --- | --- | --- | --- |
| C00 | P00提案replacement | +-++ | (4/5,1/10) |
| C01 | P01提案replacement | --++ | (4/5,1/10) |
| C02 | P03提案replacement | +-+- | (2/5,3/5) |
| C03 | P05提案replacement | ++-- | (2/3,3/5) |

四组真参数均位于相应新盒，其中有不在Q16网格的有理数。新盒分支与保留旧盒分支各调用原step一次/步，共32次；不要重跑旧116步。原历史参考递推分别0、1、3、0步，后继共16步，即独立真模型权重更新共20次。

每步独立验证：真实固定模型后验在新I内；新I是旧盒分支I子集；cursor与新prefix一致；两个baseline的同信息集条件风险差非正。不能要求它等于新盒从头重放区间，也不要求严格变窄。新入口本身不含step，此部分检验的是显式值接续关系，不是普通Owner采用。

### 四十个拒绝输入

最终fixture须逐条固定expected error code，不以裸异常都算通过：

- R00-R02：new_box为list、含bool、长度3 → BOX_FORMAT。
- R03-R08：pL=0、pU=Q、p逆序、hL<0、hU>Q、h逆序 → BOX_DOMAIN。
- R09-R12：分别越过旧p下界／上界／h下界／上界的合法域盒 → BOX_NOT_NESTED。
- R13-R18：expected old raw参数字、old interval字、同长度不同history、stream、initial instance、generation分别不同 → STALE_OR_DIFFERENT_SNAPSHOT。
- R19：cursor与完整prefix长度不等 → CURSOR_HISTORY_MISMATCH。
- R20：prefix含非+/-字节 → HISTORY_ENCODING。
- R21：65537字节prefix → HISTORY_BOUND。
- R22-R24：model contract、initial law、conditioning basis改变 → 相应MODEL_CONTRACT / INITIAL_LAW / CONDITIONING_BASIS。
- R25-R27：raw非bytes、长度31、错magic → MIB1_FORMAT。
- R28：generation为bool → GENERATION_RANGE。
- R29：generation为2^64−1 → GENERATION_EXHAUSTED。
- R30：将declared-count结果dict当premises → PREMISES_TYPE。
- R31：inclusion_scope只声明单个未知真θ → INCLUSION_SCOPE。
- R32-R33：预测路径标签或无标签Y充当校准role → CALIBRATION_ROLE。
- R34：独立性scope未知或不同 → INDEPENDENCE_SCOPE。
- R35-R38：空ref、纯空白、513字符、非ASCII → REFERENCE_FORMAT。
- R39：cursor0但非uniform后验的32B → MIB1_FORMAT。

其中若拒绝发生在声明/snapshot构造而不是主函数调用，实际计数必须单列。最终qualifier应固定构造次数、主入口次数、codec次数与后继step次数，不能把每行都称为一次主入口。当前方案尚未声称这些次数已实测。

### 语义边界见证，不能记为安全续接成功

S00构造格式合法但实际错误的旧恢复状态：p=3/4、h=0、history='+',cursor=1,I=[0,0]，scope/ref仍填合法声明。新盒等于旧盒。格式函数可能返回条件性proposal；独立解析q=3/4不在I，必须记录外部前提未认证、无消费者提交，禁止从此proposal继续step。这证明接口不是标签或包含证明验证器，不能记作覆盖正例。

另外保留纯解析反例：相同p/h和Y后加入同路径真实X标签时，条件后验由3/4变为1。它不属于允许的独立D续接，也不靠篡改字段来将假统计前提“检测通过”。

## 独立参考与输出顺序

值级参考手工按小端u32布局读取/写入32字节，依据固定输入替换仅四个参数字，不调用候选loads/dumps或新函数。history和generation依据原fixture比较。后继真模型参考用两状态未归一化有理权重递推，不用候选四角或ratio作为oracle。比较两个原MIB1分支的区间包含是关系检查，不冒称第二个独立数值实现。

全部输入及源hash先封存；全值级候选原返回/异常和后继输出先封存，再导入独立reference检查。保留每个原32B、history、generation、真参数分数、两baseline风险差、拒绝点/代码以及source-only标志。不得边验边修改期待结果。历史资格不重新计算。

## 拟资源界限，尚待完整runner冻结

单逻辑CPU；child RLIMIT_AS≤512MiB、CPU≤30/35秒、工作≤42秒、wall≤45秒；parent≤128MiB、CPU≤10/12秒、总墙钟≤60秒；外部观察≤90秒。每文件≤1MiB，完整结果目录写后≤4MiB。独立有理数整数位数建议预先给4096bit门，须从这20个固定权重更新的分母规模静态核定后冻结。上限不能自动增加。

未来仅一个新create-only输出namespace、一个child，无自动重试。精确argv当前为空，不是可执行占位命令。失败保留原件、非零退出、完整owned组回收和输入前后pin；目录大小为写后门、RLIMIT_AS为每进程，均不冒称硬总内存/文件系统配额。

## 通过后的声明边界

即使未来全部有限资格通过，最多说明固定值级检查、字节保留、显式嵌套续接与选定后继实例符合证明。真实标签/采样、独立D、同时覆盖事件、完整历史来源、消费者原子采用与ordinary Owner仍需独立证据。不能从source-only、字符串ref或有限测试把这些状态改为已完成。
