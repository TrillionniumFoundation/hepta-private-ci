# B35 v2：完整七字段迁移记录的最小接收修正

## 实际失败与原因

ROOT 的 v1 原单次接收正常返回失败，原回执为 3264f514a6609d0ccb8022a561b9e485b14abf59，完整 FAILURE 为 73fdfffb33621318e0ad95bd825365819c1227b5。它已做 1,765,720 检查，读取并核完 97 项原文（14,995,888 B），在 original-input-and-data-validation 的 exact new same-blob transfer 条件停止；尚未做任何后像验证。失败出版正常，不能把这个前缀当成已接受 B35。

错误在接收器：对 new_paths 的原始七字段对象，旧源码使用只有 path、git_blob、bytes 的对象调用严格 same。same 会比较整个键集合，所以有四个额外证据字段的原件被拒绝。这不是源数据缺失、原作者研究失败或预算耗尽。原失败 work_wall_ms=18386 保留；新合同仍固定 60 秒协作门，不改任何限额。

## 仅一处功能改动

SOURCE_DELTA.patch 是 1 hunk、6 行新增／1 行删除；337 行源码变为 342 行。对每个新增路径，先显式核原 note 与完整 fixed tree 叶的 blob/bytes，再用已经验证的四叶迁移证明取得 DD25 叶，要求该路径未改变且两叶身份一致。然后严格比较全部七字段：

- path、git_blob、bytes；
- fixed_git_blob、dd25_git_blob；
- normal_fixed_tree_identity=true；
- dd25_same_blob_by_four_path_transition=true。

比较仍要求完整对象键集合相等，没有先删除原件额外字段，也不接受未验证的布尔声明。pending_predecessor_paths 原本只有三个字段，继续按原三字段合同核验。固定树、四路径 proof、完整前序集合、disjoint 和最终并集检查都保留。

## 失败点后的静态核对

我按原 JSON 实际字段重新读了失败点后的合同形状，记录于 SCHEMA_REVIEW.json：NEXT_SCOPE 的 50 项三字段菜单、15 个直接和 3 个嵌套 DEL 别名、28 项原 verifier 输入、原 8453 检查回执及完整 launch/readback 嵌套、34 项历史 materialization 回执、pre-freeze refinement。未见另一处同类三字段／七字段 schema 混用，故不扩展源码修改。

这份核对是字段读取和源码推理，没有执行接收器、原 verifier、项目代码或求解器。正常通过仍需 ROOT 对新 v2 完整一次运行并检查后像与出版结果。

## 输入、载体与失败历史

DEPENDENCIES.json 与 v1 逐字相同：97 个逻辑路径、96 个不可变对象、两遍原文 29,991,776 B。新增优先缓存来源 b35-git-js-independent-reception-v1:transport_files 只复用完整正常双读文本对；新 core 仍对每个原文和后像独立 hash。缓存不继承 v1 的失败结论，也不跳过新检查。

新的 attempt id 是 batch35-git-js-independent-reception-v2，store key 是 b35-git-js-independent-reception-v2。RUN 只更新这项身份、准确 INPUT pin 和说明文字，运输与出版控制流不改。格式 schema 保持 v1，因为数据布局不变；新 source/input/attempt 身份明确区分 v2。实际失败原 receipt、FAILURE、ATTEMPT 全文另存原件，INPUT 与 PROCESS 均固定其身份。

预算继续为 60 秒 cooperative Date.now、4M 检查、8 MiB 单件、64 MiB 读取、8 MiB 输出，失败出版另有 5 秒／32 检查／128 KiB。CPU／RSS 没有 OS 级计量或限额的等效宣称。新 v2 不会重放旧 ROOT 调用或移动 ref。

B35 正式覆盖仍为前序1693／1695；1743／1745待新的实际正常结果和 ROOT 正式接收。B36 原待绑定模板不改，未来需绑定真实成功 v2 的 source/input/attempt，不能使用失败 v1 身份。修正包准备阶段没有运行任何 receiver、H、项目、模型、solver、codec、AST/import/compile 或 ref 操作。
