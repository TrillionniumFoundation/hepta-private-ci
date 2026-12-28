# Physical science v3 / transport v6 独立只读审阅

**未发现源码层阻断。** 本次只读审阅与纯元数据准入验证，没有执行科学求解、owner、模型、运行时 CLI、provider 或远端任务；没有修改作者源码。

## 固定来源

- science freeze：20d94a790c94888dcfd78dd29d7181190499d096ea7f19e5e8f029165d8ae7a6。
- transport freeze：12ab48d936c1083e4c3c618a41b3a9e53d2ab85c355d8aec32b25ce7222ab702。
- supervise：a33419b56fb773b97e6b4990a6f4de8295af5089beaf155aa3c238ce5bfddbde。
- protocol：8aae874809692137c5746471220bd2de55e9a4b05dc552c5a670b591cf1c90f0。
- guard：c5aee48debf65ad4842509be8cbe3cc9d7b37cd2a1826c4d06361c00b9601a3b。

六份 science 源和三份 transport 源均核实际 SHA。science 五份 Python 与 v2 逐字相同，protocol 仅八个登记/版本/证据键改变；64/32/16、rho、beta、归一化、Q refinement、数值门、alpha 与 gap 求解均未改变。

## 实际执行的只读纯门检查

直接使用 root 原始 v4 32 文件、原 CPU create/bind 回执与 v5 14 文件，调用退役、绑定、新失败和跨协议 owner 登记纯门，全部通过。没有用合成证据代替原始回执；v5 fixture 与 root 原字节逐项相等。

v5 的15个 canonical/hash-chain事件与两命令完整一致：准备 rc0，controller init rc1，固定 stderr SHA 对应 unregistered owner pair。两组进程已停止且 leader 已 reap；original_keys=[]，original_identity={}，无 owner 或 cloud dispatch 事件。原 preparation/Q/packet 身份匹配，但新版本不复用它们。1.7380234519951046秒 command wall 与1.498519秒CPU保留为单独历史成本。

v4 的49事件退役证明仍绑定旧 e04bdff8... science，不能被当前 v3 freeze替代。新协议只使用既有 cloud-v2 的固定四项绑定，不新增 create/bind/reallocate 或自动换 key。登记门使实际 Colab origin 与科学协议一致，不冒标 cloud-v1。

## 静态差分与执行顺序

完整 supervise、guard 与 protocol 差分已读：只新增两个纯准入函数、历史 science显式pin，以及 prepare之前的证据/登记门；guard仅更新新 science SHA。未观察到原进程生命周期、CLI/owner协议或自适应反馈处理的改动。WNOWAIT保留leader、signal flag、清理/回执、unknown停止与原身份留痕延续既有实现。

prepare在第一条科学命令前核源、固定新 run/out、旧退役、同一CPU绑定、v5已知停止及跨协议登记。新输出create-only，原目录与源版本保留。作者43项transport回归及science3项登记检查的源码/日志SHA已核；未重复执行整套测试。

本次未审部署ZIP；首次真实数据/owner/云反馈与完整成本仍须由新固定运行产生。源码审阅不等于双节点成功，也不证明既有CPU runtime当前仍在线。

## 环境中断说明

完成上述真实纯门核验之后，本地exec环境断线并丢失/tmp中的repo副本。追加的AST自动比较与第一次报告写入未执行；没有将其记为通过。本报告从已保留的实际工具结果/functions store恢复到持久audit。伴随JSON保留实际门返回、历史成本及精确来源。

