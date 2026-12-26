# HIA 类型、直接后端边界与原测试漂移复核

## 源身份先分开

- 本次 Hepta 产品审计源：hepta-private-ci@4bc24cc98e5ed93657a8f53b2df42b56ceee9d32。该源以及所核对的 main494689 没有 hia/ 编译器集成目录。
- 独立已发布集成候选：hepta-private-ci@84bd4e794cc0a95d8a3caed2eaee9ad65b16d360；其 hia/toolchain.json 固定外部 **Hepta@0de5657a80f96b138525ac7ee9ce11712a83a10d**。
- 外部 Hepta 当前 default main：**8766ad36c5ef20ed292fa996316de0b7e9d995ca**，tree9970524c338769e3934cdb3e4795c7c234cf5683。它的 direct backend仍支持v1..v8；pinned 0de源码支持v1..v9。这两个源不能互换。
- 会话中另有 live HIA catalog/profile 捕获。源码 pin 和 live backend digest 是独立身份；本目录不把源码测试当作已部署 binary 的资格证明。

## 精确语言/编译范围

以下路径均位于 [外部 Hepta@0de5657](https://github.com/TrillionniumFoundation/Hepta/tree/0de5657a80f96b138525ac7ee9ce11712a83a10d)。完整测试 projection 的194个实际 Git blobs、SHA-256及来源在 native/attempt_02_original/SOURCE_MANIFEST.json。

| 项目 | 精确实现位置 | 可以得出的结论 |
|---|---|---|
| primitive 类型与 effect | hepta/hia_opcodes.py:16–27；hia_program.py:_type | i/u8、16、32、64、isize/usize、bool/unit、buffer/readbuf/mutbuf/chain；effect为alloc/read/write/trap；没有浮点、vector、tensor或i128类型 |
| opcode/terminator | hepta/hia_opcodes.py:_table、TERMINATORS | checked/wrapping integer、bit、compare、bool、select、buffer/borrow/owner/chain/call；ret/jump/branch/trap |
| version | hepta/hia_schema.py | v8新增显式parameter loan return契约；0de的v9新增四个固定u64 byte load/store，不是SIMD/tensor拓展 |
| composite | hepta/hia_program_composite.py:_Type、_Types、_Elaborator | record/enum/task/generic/partial-record归一化为primitive slots，仍需完整Core复核 |
| direct machine profile | hepta/hia_program_native.py:TARGET、PROFILE、WIDTHS、_TYPES、SUPPORTED_OPCODES | x86_64-unknown-linux-gnu / direct-linux-x86_64.v1；显式支持集合外拒绝 |
| native ABI | hia_program_native.py:wrapper、render | 普通外部ABI是整数/bool输入、至多一个scalar/unit结果；buffer外部接口另有显式byte ABI profile，不能据此推定通用tensor ABI |
| backend拒绝边界 | hia_program_native.py:render | 新Core schema/opcode/type不随verifier自动开放；必须有单独审查过的lowering |
| binary64 | docs/HIA_AGENT_BINARY64_NATIVE.md | 用整数limbs把十进制JSON数字转换成IEEE754位串，再由Python装箱；不等于浮点ALU、矩阵或训练kernel |
| hosted / native余项 | docs/HIA_CORE_ONLY_SCOPE.md；README.md | durable metadata/ref authority、request intents、crash recovery/publication、完整build/install/runtime等仍有hosted owner；不能称whole-product native |

关联原测试包括 test_hia_program_native.py 中的 scalar C ABI、所有整数width/wrap/shift/division、checked arithmetic/comparison/cast、isolated abort、v8 returned-loan等；仅这些测试名的存在不构成此次fresh通过证据。本次实际执行仅为下述单类范围。

对 Neural Circuit，HIA 的类型、借用、effect、明确trap与有界对象协议适合表达 Cell 间可验证的消息/资源/执行规则，也可以承载已明确整数语义的窄kernel。但当前上述profile不能直接承担FP32/BF16或GPU tensor训练。拓扑选择、有效梯度/编辑目标、跨节点通信代价、fresh泛化和当前use授权仍需各自算法与实验证据。

本仓已有 Q24 边界证据位于 qualification/model_update_owner_20261204_5362/Q24_EXACT_RETENTION_AND_HIA_BOUNDARIES.zh-CN.md：完整Cell路径使用i128累计并最终toward-zero；单i64累计不能覆盖最大4096维最坏界。原row64 retained HIA候选把权重固化为常量，不能称任意新权重ABI。整数分解数学证明也不自动证明native速度或完整Cell拒绝/uncertainty/identity语义。

## 真实发现：pinned候选的future schema测试已过期

原 tests/test_hia_program_native_review.py::test_future_verifier_admission_cannot_silently_extend_machine_lowering 把version=9当未知schema；同一0de源码的CORE_SCHEMAS已经包含v9。对当下main8766，这个固定v9仍是未知schema，因此不能称当前main原测试已出现同一回归。

已在独立native目录执行：

| 尝试 | 源与设置 | 实际结果 |
|---|---|---|
| attempt_01_resource_error | 191个精确Git blobs，漏source-layout pyproject marker | 1 test、4个FileNotFoundError；属于audit projection不完整，不能归因backend语义 |
| attempt_02_original | 194个精确Git blobs，补原pyproject与四个ABI资源，原测试不变 | **1 test，1 failure，0 errors，0 skipped**；仅construct=schema，原line286报HIAProgramNativeRejected not raised |
| attempt_03_fixed | 同194文件projection，只应用future_schema.patch | **原DirectNativeProfileReview整类3 tests通过，0 skipped**；包含loader hook拒绝和private hook保持原名改写边界 |
| cloud_main_fixed | 独立cloud目录，当前main8766的194个原Git blobs先全部核验，再应用同一测试patch | **原整类3 tests通过，0 skipped**；实际支持集合v1..v8，derived future=9 |

第二、三轮分别wall0.764789s、1.118725s；desktop Python3.12.3。独立cloud检查使用Python3.12.16、Linux x86_64；测试本体0.066秒，源核验加测试0.284838秒。无第三方依赖安装，无ambient HEPTA_HIA selector。原测试请求实际object生成；本次没有执行生成的native机器码。两个原始其他非法op负例和u128类型负例均保留，修复未扩大编译器支持集合。

另两次desktop current-main请求不与cloud结果合并：原job1a24aee5c6a-e37d-13a8e为launch_unknown，后续观察原remote jobdir不存在且system/user unit not-found；guarded job1a24af129b4-e37d-13aa0获launch acknowledgement，但后续SSH读取中断，最终结果仍未观察。它在执行前要求原job/unit/phase不存在，并使用create-only目录防止重复admission。cloud完成不证明任一desktop job结束。后续没有为这些未知结果继续启动native新key或改原目录；NATIVE_JOBS.json保留各自身份。

`future_schema.patch` 唯一改变是导入显式CORE_SCHEMAS，并取其中最大版本+1作为未知schema。当前main计算仍为9，0de候选计算为10。所有四个负例和原assertRaisesRegex不变。外部PR输入在 EXTERNAL_PR_INPUT.json；正文在 EXTERNAL_PR_BODY.md。此审计目录只保留可审阅patch及证据；不修改依赖pin、不宣称全套CI/产品release通过。

复核基线原文件blob758075e689d26e80bf2871bff8b1f2dc3c020007；修复后blob67fdc008f010de3f1d1bba7d4ad65eeaae605e54，SHA-256 d759c86e3d8dd14184ecb884a81249d44283a05eb40e65366a3b43a3a0993cf2。

普通完整源码checkout可用以下原测试入口复核；依赖文件必须与所选commit一致：

```sh
python3 -B -m unittest tests.test_hia_program_native_review.DirectNativeProfileReview -v
```

native/中的receipt、stdout、stderr、实际import哈希、source manifest和create-only投影runner保留全部尝试。预备source probe曾有错误转义Git NUL的辅助脚本问题，该次不是身份凭证；后续正确probe与每轮逐blob验证才用于认定源身份，相关job明确列在NATIVE_JOBS.json。
