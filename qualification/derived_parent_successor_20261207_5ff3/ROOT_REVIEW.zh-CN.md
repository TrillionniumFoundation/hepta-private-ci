# Stage8 真实 Prepare / exact-work / 双来源训练的独立复核
复核对象是不可变资格提交 d25ad935f56ffb93382ccff594b989ae1bc023da 导出的原受验 codex-rs 树 766fe23d4fe9ffb45f03ce34f2df231cc5bf8e29。最终格式树 2b4cd0193205b45d641b04486210ef27f4a6347a 与原受验树分开，本文不新增运行资格。对应五层草稿为 #8094–#8098；只有完整 stack 受验。

## 阅读范围与独立依据
已全文检查五个新生产文件、三份新增测试/fixture，以及相对 Stage7 0ba38a877d1401e875d8a321385bc7a0380c5e4e 的十一份既有文件差异。受验源码由 git show 导出，ROOT_SELECTED_INDEX.json 的 SHA256 为 0e0c40e9fe853dd661c46cdff89987bd2d15250292cc6ba85c0fab629685d0b2；没有把当前可变源码当作旧受验输入。
已读取完整原始 run/stderr、metadata/stderr 和 receipt 文件，核对 Nextest 实际结尾、所选测试、跳过项及 warnings；并检查 README、verification、source-identities、冻结 CONTRACT、实际摘要、实际三层计时以及不同 learner 拒绝记录。这里没有宣称逐行分析所有依赖 warning，也没有重新执行测试。

五个新生产文件的 SHA256：
- cell_head_artifact_preparation.rs: 8cac9d3a87a079c5f81a0edf6139fa0e8a0dda4e7611bd75ae0e6f4a296ba0b5
- cell_head_prepared_successor.rs: 95cb579682b7897926c5d751745866fb2d84cbd95501c61c9ca3b22824665209
- cognitive_current_cut_derived_pair.rs: 14e268f185e020e0926abd2216d59ea3f127065e61f131f90dc63f3c3d74ef37
- cognitive_current_cut_parent_preparation.rs: 0190d8f95ebb04078cf7c408c783b145959e5c0fbc366af6aded7365ea1a2a22
- shared_experience_origin_replay_pair.rs: 022e12adfe652c4a84f6034202f0aef6eb2df6ec47849a4096b323de1fa43c36

## 复核结论
在本层明确限定的同 agent、不同真实数据库、人工样例和原 owner 有效期限内，未发现把描述性 origin、Prepare 意图、旧 Replay 或公开 JSON 变为当前训练许可的新增路径。该结论限于所读源码与实际执行，不是全系统安全证明。

Prepare 具有独立操作类、目的地、原来源/consumer/CURRENT/预算绑定；调用方只选择 lease ID/revision，验证者仍由实际原 owner 提供。它既不能传给 ParentUse，也不提供 ModelUpdate。PreparedSuccessor 的内部字段私有，没有 Clone/Deserialize；其 actual work 只能来自真实 strict journal preview。重新进入时，代码复核源 grants、实际 rows、父 artifact/binding，再产生一次原 journal preview 并比较，最后由原 journal admit/run 保持已准入/未知/已完成的 once 边界。更换 learner 在更早的输入检查被拒绝，并未为负控放松生产验证。

两份实际 Current mutex 和 SQLite writer 采用相同 agent/path 顺序，路径/inode 别名拒绝。一个内容/执行预算覆盖两侧，旧侧 metadata 与新侧 Replay 的当前检查分离；fresh 嵌套 authorization 的附加检查仍触达旧 ParentUse。进入结果、两个 owner Current、旧源 metadata、新 Replay、派生 authority 与释放状态分别保留。同步回调不能以期限过期抹去已经发生的工作。

Artifact 读取继续经过原 owner 的 ACK、确切 payload、CURRENT 与完整 ancestor 检查。实际发布发生在 A ParentUse 和 B Replay 的 joint borrow 内；发布前后仍有当前检查，且 Artifact 原有期限并未被取消。此发布事实不产生完整后代来源权限。

## 实际运行核对
原生集成 Nextest 4191d5e6-b46b-4ee7-8adb-23cc14b9ad25 为 1/1，23.288 秒；完整 just 调用 29,567,176,792 ns。同一受验树的 Memory Nextest e2b2cae2-0a8c-4374-abe6-a13041d07f8b 为 7/7，0.858 秒，308 项未选；其中四个新增混合入口测试与三个原 metadata 回归。不能写成全 workspace 测试。
原始日志 SHA256 分别为 2b19fc2bb7239239419696204a65d19b03b6640123f49942fd8f3d3eec61796d 与 2b129ac9bab41b492be58d61698c514380600e684bd1092a43349bf5ec0d374e。

通过运行确实包括旧 Replay/Memory 自然到期、单独新 Prepare、实际新 work、分别签发的 ParentUse/ModelUpdate、一次新 fit 和 gen3 发布。实际 work 为 abeca050f813508b33f27a3efdb30a42961a22b9ecd678e6415f27121aae3e4b；Prepare 意图为 21cd9f6592dc72dce132b9a6c4ce4007fc8ba209fc950ccd4cef34a6de9a80c6，两者不同。gen3 字节 SHA256 为 0ad7061e67085f0ae212ecd01f6bd832c1be08a3a5132fe39f733efadbdfdf63。
不同 learner 的实际结果是 Err(Learner(InvalidInput))、fit_entered=false、journal=Empty。重复完成拒绝没有重新 fit。Memory 层分别撤销 A 和 B、反向并发锁顺序、共同预算和超期后返回实际值23且两个 postcheck 失败都有实际覆盖；它们不是尚未实现的后代 aggregate 撤销测试。

本层三次尝试合计 3 fits、5 publication requests、0 provider calls。首轮编译失败不算运行；第二轮负控断言失败已发生的初始 fit/发布必须保留。第二轮断言前未保存的 inner enum 不能倒填为观测。原 README 对此区分准确。
实际 proposal 429,500 ns 包含 fit、验证、冷解码、retention；父 wrapper 1,250,649,792 ns；双来源总计 1,700,145,792 ns。三者嵌套，不能相加，也不支持 CPU 或整体训练加速结论。

## 仍需保留的边界
Stage8 保留原 Published/shadow；本次不是整个训练/签发进程退出后的 cold 新 fit。Stage7 的 cold read 与本次新 fit 不可拼接成未执行的 cold continuation。新增 Prepare cold API 本层只编译，未获得实际冷恢复资格。

尤其关键：当前 strict completion/fresh source origin 只含 B 的训练来源；Artifact 祖先哈希不替代 A 的当前 source policy。必须把 A 与 B 的完整来源义务通过实际 joint completion 和 signed manifest/ACK 绑定，再由后代实际重新进入所有原 owner。不能让公开清单或 B-only origin 省略 A。原 owner、clock、Memory recovery、writer 和 manifest 的上限期限仍是独立阻断项。

下一层若收窄旧单源 profile，不能只比较 generation==2。必须验证已声明的无训练 gen1 配置字节、完整 binding、原 ACK 和第一次 strict completion；任意历史模型重编号不能变成无历史根。这个要求已经发送给实现协作者，尚不计作本层已实现。

没有外部用户轨迹、跨独立用户授权、独立 Evaluation/hidden-label owner、采用、PoUW、结算或 foundation-model 泛化结论。本文仅确认上述真实新授权到新训练发布的限定接线及其证据。
