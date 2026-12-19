# 原 TT 动作值 → 既有 rational selector：同数据消费合同

此目录是首跑前源码候选。尚未 AST/import、加载 native、执行 VM 或调用任何计算门。实际输入 index 已冻结，完整监督器为待独审候选；执行仍由 root 唯一授权，不能直接运行本 worker 代替监督器。

## 1. 仅消费已完成的真实 q

上游是固定 `ndu-teacher-tt-action-values-20261217-v1` 的唯一实际记录。其 16×9×8 状态、4,608 个动作值和 2,304 个 host reference 已由独立 gate 验收；本入口不重算 Q、LP、CDF、exp/log、actor、RNG 或训练，也不调用旧 830-case cohort。

root 回收并冻结以下 20 份原字节：`result.json`、`prompt_00.json` 至 `prompt_15.json`、`child_receipt.json`、`parent_receipt.json`、`artifact_manifest.json`。parent 原名 receipt.json 可按明确逻辑名复制为 parent_receipt.json，内容不得改写。新 index 的 schema 为 `hepta.tt-native.actual-input-index.v1`，另含 producer_task_root、producer_source_manifest、original_physical_input_index 和每个文件的 bytes/SHA256/Git-blob。外层必须预先固定 index 的 SHA，不能让 worker 自选身份。

这20份原字节已从发布 commit `60203a185844d76a0b9f99ce1b9e0b37145f3a0d` 逐份取回并独立核 SHA/Git，合计785,629字节，最大47,039字节；取回、JSON结构读取和字节hash不执行任何Q或selector。`TT_ACTUAL_INPUT_INDEX.json` 为6,216字节，SHA256 `221c6f522e29aa66acf1405bc86e2712b1b0e45f445ea1da2eb968deb63dd78c`，Git blob `ab63af13eaac67db88c3b530bc5dab12de389ade`。

producer manifest 固定 b68b3bc2fe763a9e14c1ec5e01a5bfaf7f9eb66c；原物理输入 index 固定3ef4bcd259ab43180c7bfb4d5247076fbd4f9112。实际 parent/child 均须 passed，source/input 前后恒等，并匹配上述固定11源/17物理输入。parent须记录一次 child、exit0、reaped/group absent；完整20文件逐字hash，artifact inventory另绑定17数学输出、child receipt及11源snapshot。缺失/部分/失败记录均拒绝。

## 2. 唯一请求顺序与数学角色

先 odds 20086/1000 的 optimistic_Rhi，再20085/1000的 feasible_Rlo；每组按 prompt0..15、gap_bin0..8、最近TEXT count0..7，一次各1,152请求。

每项直接从原 q_catalog 的 lower/upper u16 words 重建 `[T,A,I,V,STOP,mask]`，VIDEO仍65535、mask23。每个区间仅做精确 Fraction 向外量化一致性检查；不重新求其区间。原四元组 N/D/highmask/packed 须等于独立前缀整数公式。该2,304次检查不运行角点 oracle，不更换原本的 q 或 tau。

Rhi下界是乐观局部partition下界；Rlo上界对应一条局部可行概率分布。原 tau 是 `log(U/L)/eta` 的已记录外包，本 consumer 不重新计算 logarithm。原同状态b=6含decoder2、policy后T/A/I/STOP、费用、覆盖count和目标不变。

## 3. 不变的实际 backend

`frozen_native_host.py` 是冻结 `verify_rational_native_selector.py` 3cd3cb5f164f874353d55e78fa98ab8249f01dde 的逐字副本，只复用已审输入读取、host准入、same-byte Hepta importer、assembler/Core shape、编译/VM与JSON helper。其run/main/host_rejections/compare_case设禁止guard；不调用frozen_cases，也不导入旧角点 oracle。

固定上游 bundle 6eeec3d60281c507b3676241b2682a7367f70e41、Hepta dc7c2d68440cc030426054e19665b6f20a85290a，两个173-op selector及Core均保持原字节。每variant只生成一次实际object/ELF，保留canonical Core、linker commands、build receipt和ELF身份；不把旧artifact成功当本次调用。

每条原请求一次实际ctypes六u64 ABI调用，再一次同参数VM175 ticks核对，故成功总计2,304 native+2,304 VM。所有raw返回必须原生Python int，逐完整u64比较原host tuple与分解N/D/mask；不经过float、JS Number或浮点tensor。没有新增invalid/tie/random/cohort病例。

## 4. 有界、无损的实际返回原件

每次调用的六个原输入、四个原host整数、native和VM完整返回word均保存为十进制字符串。每variant的实际VM非结果字段保存一次为独立template；每行保存VM word及完整decimal-string VM record的canonical SHA。将template加上result与values=[result]必须逐字重建原实际VM序列化，才可标complete。并非丢弃VM字段或只留摘要。

已静读固定上游 `hia_program_runtime.py` 的实际结果构造：`input_sha256` 是 `self.program.input_sha256`，与program身份绑定，不是本次参数hash；其余非结果字段仍须每次实际比较。即使未来某字段随调用改变，本入口也拒绝，不用模板掩盖差异。

单条成功记录≤768字节；2,304条≤1,769,472字节。失败行保留已返回字段及实际VM对象，≤32KiB；即使在完整成功前缀后追加一失败行，保守总数仍<2MiB。所有prefix、template、build、source/input原件和失败日志保留。失败不自动再试。

## 5. 监督器前提

仍采用原Linux x86-64 LP64 little-endian、Python3.12.16 -I -B、optimization0、1CPU/nice15、AS256MiB、CPU20/21、CORE0、FSIZE8MiB的native profile。host不是当前Mac q求值环境。whole60秒、parent权威remaining-duration和共享2秒cleanup保持；outer90不扩科学/调用成功窗口。aggregate parent+reaped descendant CPU≤20秒。候选 `bounded_runner.py` 从已审 aa79d10db81b7b71a0803fe9dd775cf25c9e0379 窄改 source pins、worker CLI 和结果验证，资源与最终publication路径保持；独审及实际执行仍待。

source+20实际输入+index总量须≤原2MiB输入包络；原8MiB完整制品、2MiB case JSONL、2×256KiB最终inventory/receipt预留不扩大。worker本身声明输出verification≤64KiB。真实体积由取得的原字节和最终closure检查，不从上游通过猜测。

CLI为 `consume_tt_native.py --root SOURCE_SNAPSHOT --actual-inputs ACTUAL_SNAPSHOT --input-index INDEX --input-index-sha256 FROZEN_SHA --worker-sha256 FROZEN_WORKER_SHA --output NEW_OUTPUT --remaining-seconds REMAINING`。所有路径和两个外部SHA须由唯一root监督入口预先固定。

唯一监督入口为 `python3.12 -I -B bounded_runner.py --sources FLAT_PINNED_INPUTS --output NEW_OUTPUT --runner-sha256 FROZEN_RUNNER_SHA`。`SOURCE_CLOSURE.json` 明列34个源/实际数据文件的逻辑名、原仓路径及字节身份，连同监督器自身逐字复制到独立snapshot；外层将20份原结果按index逻辑名复制，不能JSON重写。父进程不再调用 admission 的prefix公式，而直接从原prompt六字段核2304行输入/原四元组、native/VM全word及完整VM重建SHA；两侧真实source/data身份均再次核验。缺行、顺序错、variant错、bytes不符、超时/资源失败均不接受，也不自动重跑。

## 6. 结果范围

成功只说明这1,152个已准入状态的2,304原host requests被既有native/VM完整执行并相合；不重新证明上游区间，不证明全u64机器正确性、SafeCore refinement、共享85参数可表达、F64 physical sampler无偏、全状态Bellman或一般递归NDU最优。accepted始终false，未执行policy override、采样或质量比较。若未来采用保守终端局部override，须单独执行已审local-switch的真实状态、费用及优势门；本次调用本身不产生训练收益结论。
