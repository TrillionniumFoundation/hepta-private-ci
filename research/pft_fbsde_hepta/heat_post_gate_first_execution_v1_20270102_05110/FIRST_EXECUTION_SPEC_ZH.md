# Common dyadic heat：首次生产与独立读回合同

本次尚未运行科学源码。目标是从实际绑定字节，经精确共同分母或向下dyadic后验、原始加权计数、保存候选，进入独立reference NLL与fresh原父gap核验。理想Gaussian来源保持未核验。

## 预定十五组

- 原producer六组源码、fixture和预算不变。
- 原independent reader七组源码、fixture和预算不变。
- root另加两组，分别让两个backend生产后，实际xb写入、flush、fsync和read_bytes，再交独立reader。

科学包选原21个Python源加root集成；不运行producer另备的无磁盘集成两例。root新输入另设operation_id及8192-bit oracle预算，core仍256-bit；两侧各有2,000,000显式工作上限。这是执行前固定的新输入，原13组不修改。

## 手算预期

S=1、G=2、V=3，每因子单basis。父行(4,12)/16与(8,8)/16；floor=1/16、c=1/2、kappa=0、epsilon=1/8。标签0、1、2权重3、1、0，Qc=16。

原token概率1/2和3/8；责任count为(12,52)、(28,36)，每因子质量64，原floor域gap11/64。两个backend应给保存行(3,13)/16、(7,9)/16。候选概率69/128、91/256；mean NLL改善为四分之一乘log((69/64)^3*(91/96))，严格为正，因为29894319>25165824。32项有理log须独立验证该正性；c^G=1/4。

粗网格不满足完整训练精度充分条件，precision assessment应false；直接收益门仍可核对这次实际候选。这不声称多步有限停止已执行。

## 实际文件与状态

每backend保存并读回task、parent、dataset、gates、counts、candidate、producer bundle，共7写7读。reader原第5组另有实际candidate文件。完整bytes与写读身份保留。

内存API的disk_readback_performed=false不改；磁盘事实由外层独立记录。reference可选择正收益候选，ideal仍选父。encoder真实执行、外部来源、真实任务质量、native、消费、付款、credit均未授予。

## 观察、预算与一次执行

固定37个函数边界和3类Budget构造器；拓扑加载后立即包装，在下游from-import前安装。typed编码整数、Fraction、Enum、dataclass、bytes与预算属性。未包装标量方法／Python指令不单列事件。按对象身份记录最终Budget，不重复相加累计快照或嵌套时间。

原13组加root2组固定顺序，无自动discovery、预热、调参或科学重试。subtest失败保留原traceback；每组持久checkpoint。wall、CPU、RSS、加载、捕获、归档与云阶段分别计量。

run_id=pft-heat-dyadic-colab-20270102-05110-v1。新目录xb写STARTED；同请求不重启。capture总24MiB、单8MiB、ledger4MiB、归档输入30MiB、产物32MiB，provider wall600秒。观察失败阻断后续原调用，原异常照常递送。硬中断后缀unknown；collect前核原终态与ZIP。源码先Library与Git，AST及字节准备不计科学运行。
