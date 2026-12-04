# Q3C 实际四请求交付：独立源码审查

## 结论与范围

结论为 **SOURCE_ONLY_NO_NEW_STATIC_BLOCKER_IDENTIFIED_IN_REVIEWED_SCOPE**。我完整阅读冻结的 49,688 B patch、8 个候选文件、原四观察训练 helper 全文和新增 11,594 B 说明；另核原 CLI/owner、真实四请求调用者、独立父编码及模块可见性所需的具体范围。8 个 after、2 个 before 的大小、SHA256、Git blob 和文件类型/执行位符合冻结身份；在独立目录从两份 before 零 fuzz、零 offset 应用 patch，重构 8 个 after 全部相等。35 个局部组合实体也逐项匹配其清单。没有执行 Rust、Cargo、formatter、项目测试、example、模型或外部动作。

固定 manifest 为 `afcd5d92d67140ce3a192fc0de79830cb40fde42d810f0c0ecb4f0c3a993307f`；patch 为 `3abb0b411f786d317f6edb2f1506ef10a3dbf9403a6540d01ba65a99f340ace7`。自然差异为 8 路径、904 新增、0 删除：Hepta 两路径 238 行，Chain 六路径 666 行。此结论只允许进入正常格式及原完整资格队列，不能被写成互操作已成功、原生测试通过或完整仓库已审。

本轮自己的第一次机械核验错误地假设 Q3B 的局部 composed-source 含未改的 Cargo.toml，实际得到 FileNotFound，尚未执行 patch。该错误保存在 `MECHANICAL_READBACK_ATTEMPT1.json`。后续核实作者冻结 before 与已有原 reference、sole 的实际 Cargo 读回完全相等，见 `PARENT_REFERENCE_ADDENDUM.json`。未把选定目录缺文件当作完整 Git 树中的不存在证据，也未声称本轮重新读取了完整 7f58 树。

## 一、producer 记录真实调用结果，交付字节不自证来源

新私有 `native_cell_actual_handoff_tests.rs` 被原 `#[cfg(test)]` 下的 `cell_input::distinguishability_tests` 包含。`BoundedPayload` 在 capture 祖先模块内私有定义，经现有 `use super::*` 进入子模块，再由新子模块显式导入；`CellHeadOutputV1`、`Digest32`、Result 和原 packet 常量的访问链没有发现可见性缺项。生产默认 host 没有新增导出或读取环境配置的入口。

原实际调用者仍为 `native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone`。我重读了该调用者四次独立请求的具体范围：AZ/ZA/az/za 由实际 driver 发送，pre-send barrier 核 provider 请求为零且私有 input 已存在，mock SSE 分别返回 read/abstain，实际输出 DTO、schema 和请求数再核，随后才进入原 `exercise`。这是固定响应的真实 transport fixture，不能称外部教师实测能力。

本次 14 行原文件增量只在原 parent/candidate 两次实际 evaluate 后收集输出，并在原训练、retention、当前权限拒绝及冷读控制结束后导出。`Row::from_actual` 将固定文本与实际 pre-target `text_digest` 比较，输出的整数 logits/value/uncertainty/abstain 和 head identity 直接来自实际返回对象。候选参数没有从报告、解析答案或预设权重回填。

两条小写输入明确标记 `retention-used-by-selection`，因为原选择过程用到了它们；它们不是独立外部 holdout。原 full transport test 在新导出函数返回之后仍有断言和流程，所以 index 出现不代表整个 test 或 package 通过。后续 sole 必须绑定当次完整 gate、实际 producer 源和交付 SHA；run ID、JSON 声明、hash 或存在的文件本身不能证明训练历史。

## 二、配置、容量和失败保全

两个 handoff 环境变量同时缺失时不写文件，同时存在时才进入显式路径；只给一个、非 UTF-8 run ID、长度/小写十六进制错误均拒绝。测试通过直接调用 configuration，不修改全局环境。packet 使用已有 HQCX 最大字节门，observations/index 通过原有界 writer 在逐次序列化写入前控制 16,384/4,096 B。

producer 固定三个 basename，目录必须为 absolute/canonical/current UID/0700，并与已打开目录的 device/inode 对比。文件 create_new/0600、普通文件、single-link、UID、长度和逐文件 sync 后才继续，index 最后，最后同步目录。既有 packet 导致失败时保留原 bytes、不产生新 document/index；这是有意义的拒绝控制定义，尚未执行。

上述范围没有承诺抵御同一受信 operator 的恶意并发目录替换。held directory 的比较与 path-based create 也不是跨主体执行证明。发生部分写、sync 失败或重试时保留失败材料并拒绝，不宣称回滚成功；晚返回错误不证明“没有写入”。

## 三、独立 approved parent 的语义核对

Chain `Approved::new` 不接受 bundle 的配置选择。它固定 cell `finite-ordered64-head`、read/abstain 顺序、generation 7、输入 64、action 2、四行全零权重、bias `[0,Q,Q/4,Q/8]` 和 threshold Q。现有 C1/C2 parent/profile 两个 whole-file 实体相等；我核了原 parent 构造和 ordered profile 的调用，数值及身份相符。

我另完整读取实际 `cell_head_artifact.rs`，对照其 WireHead 字段顺序、原 `canonical_cell_head_digest_v1` 的域、ID/向量长度 BE-u64、generation、encoder、width、threshold 和 BE-i64 向量顺序。新 fixture 使用相同表示；`&str` 与同内容 String 的 JSON 字符串表示不改变这些固定字段的 wire。原 ordered feature-space 构造与 Chain binding 使用原 Q1 的封闭 recipe/schema/encoder 域，未把 ByteClass64 改标签。

主程序在创建工作目录之前比较 bundle parent artifact SHA 和 head digest 与这个独立构造的 parent。对候选则没有构造参数的函数；候选只通过实际 HQCX preparation 进入 cache。generation 7 的测试 anchor 被明确声明为 origin，并不证明六次历史更新。这里核的是固定初始父数据，而不是授予外部模型签发身份。

## 四、17 次原 CLI 调用和 owner 状态

我核对原 `trnm-cell-adoption.rs` 的 init/status、observe、decide、observe-selected-q24、Common.setup/open/read_floor 和 output 合同，以及原 `CellAdoptionOwnerV1` create/open/snapshot/observe_candidate 的事务范围。新 example 的参数和返回字段符合这些入口。

固定 17 次为：init、observe parent、decide parent、4 次 parent read、status、prepare candidate、status、observe candidate、decide candidate、4 次 candidate read、final status。原 observe 只写候选/证据表，不改变选择快照或 revision；因此继续用原 floor 进行 decide 符合原合同。每次是新 CLI process，实际 owner 根据外部 floor 重新打开；这里的 cold 不代表页缓存冷却或断电恢复实验。

prepare 前后 status 和 snapshot 必须相同，且 candidate observation/adoption/training-history/current-ModelUpdate/external-action 均为 false。随后显式 observe 和 local-review decide 才改变本 fixture 的采用状态；最终要求 candidate 精确 commitment 和 revision 2。原 nonzero local-review 是 operator 的引用，不是独立 evaluator 或质量证明。floor 放在 owner DB 目录之外满足原路径门，但不同路径不等于跨故障域的独立 custody。

新 environment/policy pins 是显式开发 fixture，源中也写明没有 host attestation。Q3C 未把 Hepta 已撤回的 ModelUpdate/Replay 权利带入 Chain；导出数据在撤回后保持相同只说明历史字节可以读，不形成新授权。Chain 的独立测试 owner 可显式选择数据，不是默认生产采用已经闭合。

## 五、八次整数比较的准确对象

八次 original selected read 必须命中实际 TCV commitment、cell、generation、binding SHA、artifact SHA、head digest、action 顺序，以及每项原整数 logits/value/uncertainty/abstain。完整 parent-root 验证使用真正 prepared TCV 和原 anchor，environment 必须相等。

Chain local UTF-8 input digest 与 Hepta raw-text digest 属于不同域。新 code 分别校验固定文本对应的各自定义，没有把整份 observation 对象或所有 feature/source digest 等同。`input_source` 必须仍为 local-submitted-utf8，而非 Hepta pre-target capability；没有从分数自动执行动作，也没有 argmax dispatch。

这组定义将来若实际通过，证明的是这四个输入、两份实际 head 的跨实现整数读回及原 owner 调用。它不证明任意自然语言、全部 Q24 输入、外部泛化、完整训练历史、hidden reasoning、FinalUse、奖励或共识正确性。

## 六、原全门与显式 example 分开保留

Cargo TOML 解析比较表明仅增加 `[[example]]`，name/path/test=true/harness=true；dependencies、features、原 targets 和其余表逐项相同。没有 lock 改动。原 CI 已保全实体的 rust-baseline 命令仍选择 workspace/all-targets/all-features；我核了其精确命令范围及 sole 原读回身份，没有执行脚本。

该 libtest harness 编译新 main 和模块、运行两项无需外部 bundle 的 Chain 小测试，而不执行 example main。Hepta 新增两项小测试也不能代替原真实 transport test。必须另执行 manifest 明列的 `cargo run --locked ... --example cell_q24_actual_handoff --`，四个参数全显式，且指向当次真实 bundle 和同源 CLI。无缺包成功、feature 隐藏或 skip 互操作的后门。

实际 target discovery、完整树中新增路径/target 名无冲突、两侧新源全门和显式 main 都仍 NOT_RUN。局部 Hepta11/Chain24 清单不是完整 workspace 或依赖闭包。当前旧 worker / A / D 或先前 Chain Python 门不能给 Q3C 赋予资格。顺序仍为新完整输入/preflight/format/graph、两侧完整 tests、当次交付和显式 main、原 fix/finalfmt、最终 freeze，不在冻结后补测并借旧结果。

## 七、取消、日志和可执行文件边界

Runner 最多 17 次调用，固定 label 形成 create-only 独立 stdout/stderr。已终态且有界完整读回之后才记录 `.call.json`，记录真正 exit/success 和原字节 SHA；然后才判断退出成功和四个 false 外部权限字段。spawn、try_wait、超限或 timeout 可能在 call.json 前失败，因此原日志/顶层 request 加 sole 外层 supervisor 才是相应失败依据，不声称每次失败都有完整子 receipt。

OwnedChild 对自己的未终态 child 执行 kill/wait；不操作其他 PID。35 秒轮询区间、1MiB 日志门和 `read-ms=30000` 都不是整个 example 的硬进程组时限、磁盘 quota 或 RSS 上界。17 次监督区间还可能累积，原 outer budget、终态确认和 descendants 清理仍属 sole 控制义务。取消时原 observe/decide 可能已经提交；不会把错误转换成“未执行”，也不会自动重发或清理证据。

开始/结束的 binary SHA 可以绑定普通冻结执行，但不能证明同 UID 恶意 ABA 替换未发生，也不能从 SHA 推导同源编译或执行 attestation。Cargo 原 binary 可有多个硬链接，与私有 packet/JSON 的 nlink=1 合同分别处理。notes 对这些范围已明确；本审没有把它们升级为生产安全证明。

## 八、完整性记录与后续门

`READBACK.json` 保存 8 after/2 before、零 fuzz/offset 重构、自然行数、TOML 差异、35 局部实体和两个继承 fixture 的 whole-file 比对。`PARENT_REFERENCE_ADDENDUM.json` 补齐 Cargo 两个既有实体与 frozen before 相等，仍保留未在本轮重新核完整 Git 树的限制。`READ_SCOPE.json` 区分全文与函数范围阅读；没有把所有未改 parent 文件的哈希核对描述为语义全文审查。

本轮未识别必须修改冻结 Q3C 源码的新阻断。后续最有意义的证据是新组合正常原门与实际 explicit handoff：源、同一 cycle 的 producer 完整 gate、传输内容、实际 CLI binary/17 个调用、8 个整数比较、原 failure/UNKNOWN、final fix/fmt 的最终变化都须逐项绑定。当前仍是源码定义，不能预记这些运行的结果。
