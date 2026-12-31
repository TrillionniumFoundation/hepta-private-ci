# Fixed15 v3 最小同值 wire 修订

本版 SOURCE_ONLY，0 AST/import/候选/参考器/模型/风险/H/provider 执行；普通 refs 未改。Root 审后才能以新 owner_id 启动一次。

## 保留的前驱

v2 完整原件 f816d2e5b67af3de82ca60c0c9181abf995fb45f，184429 B，92ce68cd19df600d0420736a1fc832d7100b7f9aba81f8ba40f67e577c393269。
Root 报告它唯一实际在 canonical reduced rational wire pair 门拒绝，4 个模块加载、57 谓词，case/candidate/reference 全部 0；原流由 Root 保留。本子代理不重构或冒称已全文读取这些实际流。v2 不再是 UNRUN，也没有科学资格通过。
更早 fixed14 包 9f08d63d15a75da0902a3b444fd0bf6cd0138058 继续 SUPERSEDED_UNRUN。

## 唯一科学输入更正

cases[14].expected.probabilities[2].q：
原 ["111","481"]；现 ["3","13"]。
gcd(111,481)=37，且111*13=3*481=1443，数值未变。
原14对象原文39886 B / bb1dc710a87c769fe2dad39ddb311914042593f29e69f829e3d7a6112e538e9f逐字保留。全部其它spec字段、15项顺序和每项期待不变，原 q 解包规范门完全保留。

此前纸面数值审阅与封包漏检了规范编码要求；这是本方实际输入格式错误，不能用数学分数等价取消失败记录。新元数据扫描只读取 JSON，并以 BigInt 检查308个q对象的既约/正分母/十进制规范，未运行候选/参考器。

## 必要派生更新

QUALIFY_GATE_VERTEX15.py只换spec长度/SHA常量，其余字节不变。
LOCAL_OWNER.py只改描述与owner receipt schema到v3；start/case/summary/spec的v2 wire schema保留，菜单验收逻辑不变。
SOURCE_FREEZE/RUN_FREEZE与合同更新来源、身份和错误记录；owner_id=ndu-r385-gate-vertex-fixed15-282018-local-v3-once。
原三候选/依赖和独立reference四源逐字不变，没有更换预算/解释器。

预声明工作仍15 outer、10返回(8分解+2STOP)、5精确拒绝；inner166/165，reference652，symmetry8/7/1，G9四不动点与六双轨道。以上是未执行v3的期待，不是本版实际。

## 有界运行计划

新独占目录仅放10件runtime；旧失败四流与历史原件不得放入该目录/覆盖。
唯一未来命令：
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12 -I -S -B LOCAL_OWNER.py 5bd3d70e9aa812054f5879790358c239d3f721f9377029a729e5cba10ba7b819

原45秒外墙、CPU25/30、AS256MiB、FD64、每流2MiB、单CPU、总6MiB均不变。
精确10源127354 B；两流4194304 B＋两回执524288 B，总4845946 B<6291456 B。
本包只封源码，不自动重试v2，不执行v3。
