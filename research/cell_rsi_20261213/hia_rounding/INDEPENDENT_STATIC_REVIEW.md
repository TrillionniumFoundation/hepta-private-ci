# rounded-only shift/mask：独立静态复核

结论：**有界静态通过，未发现阻止预资格冻结的实质错误。** 同团队另一审阅者仅做源码、数学与证据身份复核，不构成独立 evaluator 托管、native qualification 或性能通过。审阅目录为 `/workspace/scratch/0a09960735c7/hia-rounding-recovered`。未修改包或 root worktree；没有编译、链接、加载、执行 HIA/Rust、运行 driver/generator/analyzer 或新增实验。

## 固定身份

| 文件 | SHA-256 |
|---|---|
| baseline.hepta | `22d9961785d2065f71bf177cca455c5e94c180e68ecdfa92922a414178c3fd98` |
| candidate.hepta | `abd9df8f10d3275a89fa25721cedddc40f1779901bd7398a73bd1129e85cbab1` |
| PROTOCOL.json | `6f220bb1dbb36d0b5ccb7a442b14545c1039f935476316861a762d901f068a98` |
| investigate.py | `82989ac798bd6b0f48ff76db49771c06819a03f6da7a0e66d99795d6931cf76d` |
| SOURCE_PINS.json | `945937135a58b14bb0dbb4f622ce1c38864d4f3321366d7883b7ad61e4174fe3` |
| FROZEN_MANIFEST.json | `38825f3af4c0efd057e47963f7585d2a4beda1d8eed9d59980e7dcedf82903c4` |
| ENVIRONMENT_LOSS.json | `b79b288f548682abf09bbb73fd043ed421759469011693323ff51dd0f2f42f75` |

14 个冻结文件逐一匹配长度/摘要；原 HIA 包 manifest、前轮性能包 manifest/protocol/driver 和 C timer 与恢复仓库中的对应文件摘要一致。

## 数学与源码

`SOURCE_CHANGE.patch` 只替换 `rounded` 内的三项运算。原 `abs64` 仍先执行；`i64::MIN` 的 checked-negation trap 保持。成功返回后 a∈[0,2^63−1]，Q=2^24，因此非负 signed `a >> 24` 等于原除法，`a & (Q−1)` 等于原余数，非负 q 的 `q & 1` 等于原 q%2。同类型 shift 常量 24 小于位宽。

原条件 `2r>Q` 或 `2r=Q 且 q 为奇数` 才加一，随后恢复原符号，故正负 ties-even 均不变。q≤2^39−1，加一≤2^39；r<Q，故2r<2^25，不新增 overflow/trap。新增 v30/v31 不与原 v0..v29 重名。

逐函数字节比较：word、put、abs64、clip、raw_delta、count_change、plasticity_step 七个函数全部相同。raw_delta 的两次独立 ties-even 与最终一般 signed projection division 未改。证明基于现有 HIA shift/AND 声明语义；不替代固定 compiler/native 的后续验证。

## 原语料与测量完整性

仅离线解压读取已有语料，解压 SHA-256 为 `98dbbd659f9316b0fc5f6e0dcf29d53fb87cccb4b945a3130b9029f3a43d3464`，2235 valid + 39 invalid，共2274；全部 invalid 的 expected bytes 等于 input。未重算候选结果。

新旧 protocol 共同测量字段完全相同，唯一变化是候选描述：2 paths ×4 sizes ×12 orders ×3 implementations =288 main blocks；6 helpers ×12 orders ×2 implementations =144 helper blocks；共432。全部六 helper、输入/workload、256/8192 calls、32 warmups、顺序重复、affinity 和 clock scope 保留。

独立 AST 比较确认 block 函数、主循环及 helper 循环相同，包含 workload 公式、调用和后置输出检查。对应 AST SHA-256：

```text
block  7c2573428ae059f4e4153f3ef55514fcb4f9918b120edb6222ab59d001126b6f
main   7e88c5ddac0fcb803b32e98531362c9b5f704c71fcb1facbdb27f02c389ffb42
helper c555bcf2965268da457d29d1ff78ba8708c27758e68437bb0e9054b2c77554e7
```

C timer 字节相同，SHA-256 `bbc82df478a38183aa4d3fb9308e0b443cd478f976098bf0b7e42d4f2e123077`。Driver 绑定 compiler/Rust/corpus/冻结文件、验证精确 candidate 再生成、运行后复核源字节；freeze commit 如实标为 invoker attestation，不声称程序自行验证远端提交。

## 环境丢失与结论边界

README、ENVIRONMENT_LOSS 和新 manifest 明确旧 unpublished 包及 /dev/shm 丢失，旧 DEVELOPMENT_EVENT、反汇编、objects/libraries、stdout/stderr 不存在且未补造。旧 IDIV/指令/栈帧数字仅标为会话报告的历史观察。本次没有重新验证机器码数字，也不据其推断速度。恢复阶段只做源码/静态检查，没有新的编译或 native 执行。

后续仍须先由 root 推送新冻结提交，再执行全部2274条三实现资格比较和432块固定有限测量，保留失败及负结果。静态通过不等于 compiler/native parity 或提速；header caching、head 优化、生产接入和 RSI 不在此次变更范围。
