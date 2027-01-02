# 四个固定 Git 树的完整路径差分与旧审计范围接合

## 已完成的结果

本次恢复已取得四个固定提交的完整物理 commit/tree 对象，生成全路径、mode、type、Git OID 清单，并按 Git 对象编码独立重建全部目录的 SHA。没有读取新的源码正文，没有把目录枚举计为语义审计，也没有修改共享工作树或普通分支。

| 快照 | 固定 commit | 非目录 blob 路径 | 目录路径 | 全部条目 |
| --- | --- | ---: | ---: | ---: |
| current | b16af72e22148822ae4956c71bf6e508e480de83 | 56,192 | 9,332 | 65,524 |
| previous | 8403ecd72bcc57559ac3b1a6cea24184d46dd1c1 | 55,836 | 9,287 | 65,123 |
| original_map | 3c3ad76133539a319d9687719cbee6719d52f203 | 55,432 | 9,191 | 64,623 |
| audit_base | 85f378d4738b655294ff3b31647a2817ba87232c | 29,670 | 4,488 | 34,158 |

每棵树各有一个 mode 120000 的 symlink blob；不跟随链接。四棵树都没有 gitlink。共有 8,185 个不同 tree 对象通过目录对象哈希重建，另已核全部四个 commit 原对象哈希、两个物理 pack 的 verify-pack，以及浅克隆/promisor 语义下的 connectivity 检查。对象包总约 4.8 MB，采用 blob:none，没有为本次树枚举获取全部文件内容。

### 完整文件路径增量

| 比较 | 修改 | 新增 | 删除 |
| --- | ---: | ---: | ---: |
| previous → current | 26 | 356 | 0 |
| original_map → current | 26 | 760 | 0 |
| audit_base → current | 1,094 | 27,388 | 866 |

这些计数只针对非目录项。目录本身的 OID 随子树变化，完整目录差分另有文件，不能与文件修改数相加后称源码修改量。没有启用 rename 推断：改名若存在，仍表现为一个删除和一个新增。

previous → current 的 382 条文件变动由完整树算出，超出 GitHub compare 曾返回的 300 项。因此旧 compare 响应不能用作全量增量表。

该最近增量按顶层路径分为：

| 顶层路径 | 修改 | 新增 |
| --- | ---: | ---: |
| codex-rs | 20 | 14 |
| experiments | 0 | 4 |
| research | 2 | 283 |
| tools | 4 | 55 |

具体路径和双侧 OID 全部保留在 deltas/previous_to_current.files.json。新路径中的 Hepta neuron、infer-worker、marked_event_ndu、程序单元与 feedback 等只作路径发现，本文没有据名称推断它们的实现正确性、训练效果或实际集成完成。

## 旧 canonical 审计不能转换成当前 main 覆盖

旧完整 canonical 3,898 行与 remaining 1,858 行均按已发布原始文件的完整字段和原顺序核对。旧 accepted 2,040 行由精确差集得到；所有旧路径/OID 都匹配 audit_base 的物理树。

| 旧基准范围 | 当前身份完全相同 | 当前身份改变 | 当前路径删除 |
| --- | ---: | ---: | ---: |
| 旧 accepted 2,040 | 1,638 | 401 | 1 |
| 旧 remaining 1,858 | 1,784 | 74 | 0 |

唯一删除的旧 accepted 路径是 codex-rs/hepta-cognitive-store/src/production.rs，原 blob b682ad0cc05f3194b98974a9b1de7aa3cf20449f，旧登记 5,772 B。这里只证明该路径在固定当前树中缺席；未推断其功能消失或替代位置。

“身份相同”意为 path/mode/type/OID 相同，不是本次又审读了一遍。旧 accepted 中改变的 401 行不能继承旧正文审阅结论。旧 remaining 中相同的 1,784 行也不会因此成为已审。正式旧基准仍为 2,040/3,898，本次新增 canonical 语义信用为 0。

## 获取方式与失败原件

最早的完整 API 枚举曾仅留于 V8 store，运行时替换后没有可证明的完整本地原件。该损失已在 RECOVERY_ERRATUM.original.json 保留；本次不把重取后的内容冒充先前遗失的回执。

恢复阶段已逐批保存 42 个 API 批次、168 个完整子树响应及原始四根响应，最后批次 blob 为 51ee0b467c8cbf16b468c3ac1aa50c7fb8c7da19。每批原始内容都有不可变 blob、固定字节 pin、本地完整回读和串接前件。第 7 批大 blob 的一次读回失败与随后按同一原字节分片恢复保留；没有为此重做已成功的 source tree GET。

根代理随后实测普通 Git 读取通路可用。本次先只读确认现有 checkout 不含四个目标 commit，再在本任务新独立 bare 目录获取固定对象。首次 fetch 因缺省 CA 配置返回 exit128，完整 161 B TLS 诊断保留。只读旧 checkout 得到原已配置 CA 路径 /opt/codex/browser-runtime/acs-proxy-ca-bundle.pem；后继以进程级 http.sslCAInfo 使用同一 CA，保留默认 TLS 验证，没有复制凭据、关闭验证或改共享配置。后继两个当前提交及两个历史提交的 blob:none/depth1 获取均真实 exit0，四个根 SHA 与原 API 根回执完全一致。

本地验证 v1 因 audit_base 原响应使用 commit.tree、另外三个使用 tree 而抛 KeyError，原失败目录与完整 traceback 保留。v2 仅增加这两个已观察格式的显式分支，保留所有身份断言；成功结果与源码前后身份另存，不覆盖 v1。

## 文件说明

verified-inventory-v2 下：

- inventories/*.tree.json：四份完整 path/mode/type/OID 清单。
- raw_git/*.ls-tree.stdout：Git 原始 NUL 分隔全表；*.commit.stdout 是原 commit payload。
- deltas/*.all_entries.json：包括目录的完整差分。
- deltas/*.files.json：不包括目录的完整文件差分。
- canonical/CANONICAL_3898_CURRENT_IDENTITY_JOIN.json：3,898 行旧字段、旧 Git 身份、旧审计范围和当前身份。
- canonical/*CHANGED_OR_DELETED.json：旧 accepted 和 remaining 的具体待重审路径。
- API_RECOVERY_BATCH_CHAIN.json：42 批恢复索引。
- VERIFIED_TREE_OBJECTS.json：重建校验的不同目录对象。
- SUMMARY.json、MANIFEST.json、RESULT.json：计数、完整产物 pin 与成功收据。
- VERIFY_INVENTORIES.py：本次成功验证实际使用的完整源码。

原始根、42 批 API 回执、失败/成功 Git fetch 双流、两个验证版本、物理对象包均随完整归档保留。所有大文件的本地路径和 pin 由交付索引绑定；归档不包括重复的 transport_parts 中间副本。

## 明确边界

完整 Git 树不包含 blob 的长度字段。此次 blob:none 路线没有下载全部文件正文，已保存的 API size 只覆盖部分 blob。API_ADVERTISED_BLOB_SIZE_HINTS.json 明确是部分广告长度；SUMMARY 中 full_blob_byte_total 为 null。先前遗失 API 枚举的总字节观察没有被当成本次完整、可审验的字节合计。

本次没有源码语义增量接受、Rust 编译/测试、H 作业、模型运行、训练、优化或测试集选权。视频固定测试仍是根代理唯一原作业；本目录与该科学执行相互独立。

