# 三臂 TRIAL 保存值 reader：四关系模块独立源审

## 结论和范围

**ADMIT_LIMITED_SOURCE_CAUSAL_RELATIONS。** 冻结 reader MF `3c6d3f7b6b1b6de23a9ea393567f726f029b74318743640986f5a4ba0b9dbc61` 的四个新增关系模块及 `data/ARMS.json`，在所审范围未发现确定执行阻断或因果错接。根负责 ENTRY、normal/admission、retained、完整源码和实际归档的准入；本片不替代这些检查，不声称实际 reader 已执行。

全文阅读：`trial_origin.py`、`trial_generation.py`、`trial_native.py`、`trial_objective.py`、`trial_counts.py`、ARMS、协议和 ENTRY。生产者对照包含 `sw_trial/sw_load/sw_accept/sw_contract`、cached ticket 准入函数、58b6 checkpoint 恢复函数、`gh_codec/gh_targets/gh_terminal`、GC forward/objective/cells 和原 `native_c0_client/modal_native_adapter`。辅助接口 `reader_io` 读至第125行，`project_relations` 读至第140行；不将部分阅读记为全文。GC forward/objective 延用本次会话已全文读过的原字来源。三臂差异已逐项对照，其中 J-priority 的 trial 与 equal 同字。

## W、票据及真正的新行

`trial_origin` 从真实 root-review 的原始文件集合接到 PROJECT 独立 reader 以及 PROJECT 成功 normal，再核 result、全部 `768×512×4` 字节 W、两张票据和各自 descriptor。外层 normal JSON 的排版差异只作内层语义比较，各原件仍保留逐字身份，没有把不同包装说成同字。

两张票据核 V5 F / V6 R 来源、同点 identity、旧 W / 新 W、原 forward journal 和四个模态的 raw/unit 词。保存的 F32 单位词提升与实际 `<f8 (1,4,768)>` 新 embedding 逐词连接，票据先于 embedding 保存。随后原8份 observed、58个 checkpoint 数组、owner、native binary/资格和原 NDU 环境再次绑定。本片不重新调用 Linear/pool；PROJECT 的8次 Linear/8次 pool 来自已绑定的上游完整独立准入。

## 新生成、封存和目标放行

`trial_generation` 将两个新 row 的 input/initial tape 与新 embedding 相接，核9节点有序集合、原 owner/费用、固定 duration/gain、完整 raw/output 数组、18个 bundle 和72个新 payload。emit 的原请求、返回及 ACK 都回连本次新节点。

TRIAL 生产者把本次首个新72-payload封存标签命名为 `before`；reader 另核新 run/source/row identities 和 `single_trial_first_gate`，旧五值 baseline 则由58b6原件独立绑定。因此该标签没有将历史 before 输出当成新生成。

前置 full typed readback 的 entry 全集、外置图报告与最终 retained 读回对应，随后才允许本次 generation seal。3份已暴露 development export 的实际原返回必须在 seal 之后、target return 之前；18个 hard 返回必须在该 release 之后。原 target request/return、generation identity、目标 law、node/output/bundle 与完整 codec 请求均有因果连接。没有重新评分或把既有 target exposure 改成未接触目标。

## native、费用和400-state边界

forward-only 的39个 callback 与原 client 相符：start request/return 各1、wire request/return 各10、scalar request/return 各8、terminal 1；10命令为 HELLO、8 LINEARIZE、QUIT，VJP为0。没有把历史58b6含反向的71回调合同误套到 TRIAL。

wire 核完整 LF 字节、请求SHA不含LF、返回SHA含LF、序号、conditioning digest、DENY_ALL、8 contexts 与终态完整流计数。13个 primal 字段接实际wire词；400-state、8 feature、child、概率/增量、current fee、h1时钟、原 binding 和 outer scalar step 逐项连接，不把 covariance 强制为1，不冒称 HIA 返回。

费用顺序与生产者一致：terminal fee 进入 child；current fee 在 C0 之后扣一次；dynamic root fee 在 host action 值中扣；critic仅进入 J 的相应位置。四 H 不扣现金费用。reader 验保存关系和必要的有限标量加减，不重算 cubic/tanh/native，也不据此声称全400-state已被另一后端替代。

## 47个CE、五值与接受门

18个 terminal 原返回接18个实际 hard 值及原 provider/source ACK；五个 hard 常值的 derivative 为 None。47个 CE 节点为2个 J action、40个 H row子图、5个 context；每个接 raw/zero 两次实际返回，共94次。输入 values/logs、请求顺序、posterior/prior、归一化差值、五列 scalar graph index、目标/生成 identity 和公共 result 互相连接。没有新 exp/log/CE 求值。

接受门以保存 binary64 词转精确 Fraction 比较：J 严格增加；equal、J-priority 另要求四H不降；NDU-only仅按J接受，四H仍完整报告。三分支与冻结 `sw_accept/sw_trial` 一致。HOLD 选择旧 W，接受选择新 W，无外部 owner/adoption/checkpoint mutation。ARMS 中既有 outcome 不替代实际五值比较。

## 计数和限制

`trial_counts` 覆盖1次新N2、2行、18节点/生成、72序列化、152解码（含8输入）/144 visible、8LINEARIZE、0VJP、47CE/94raw、1次目标放行；核原 snapshot 和最终 entry 全集，而非只核前缀计数。

本片完成36项静态身份/映射检查、5份 AST/compile-only，零warning；详见 `STATIC_METADATA.json`。所有候选模块 import/函数、reader、H、科学调用均为0。完整实际 ZIP、typed/raw/alias 全集、normal异常路径、资源实耗和最终 PASS 仍由根的实际 reader 给出。

本结论不扩大到理想实数梯度、changing-codec梯度、whole-IEEE误差界、性能、容量或未见实际原件的运行通过；没有新增科学门或修改作者冻结源码。
