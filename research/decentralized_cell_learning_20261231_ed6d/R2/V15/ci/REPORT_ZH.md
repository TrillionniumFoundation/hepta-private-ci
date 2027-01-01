# PR 8906 固定事件对合并候选：原失败与 source-only 修复

状态：SOURCE_ONLY / ROOT_REVIEW_PENDING。基线 24acfd2b4d5aba567ace74085db6c0a9ea0e8181。本轮没有修改 ref、取消/重试/新建 CI、导入或运行候选 Python、执行原生编译；原科学与 Chain UNKNOWN 均未重启。

## 一、失败原件

run 53077636158 attempt 1，base-merge job 164359671728 的原 step 4 于 2027-01-01 03:27:50 UTC 拒绝：event merge ordered parents differ from event base/source。此前 exact-history fetch 成功，后续构造与该 lane 的功能步骤均 skipped。

| 对象 | 精确身份 |
| --- | --- |
| 事件 source | 24acfd2b4d5aba567ace74085db6c0a9ea0e8181 |
| 事件 base | a884f135ec66e39cb191aa7ca4790d348af0cab0 |
| 固定 GITHUB_SHA | 56ecd78578d3bb7576fbb061a3bed1115511d39c |
| 平台实际第一父 | 2cc7b274bca99b1c7bf0c789ea10b63192f41456 |
| 平台实际第二父 | 24acfd2b4d5aba567ace74085db6c0a9ea0e8181 |
| 平台实际 tree | 98ba64356e33652d7a3931a1913a9b11ecb7fdbe |
| 原进程实际重算 event-pair tree | 4aae9cf6d493209076e1e972941a637566be04cd |
| source head tree | 4aae9cf6d493209076e1e972941a637566be04cd |

Git commit API 原对象与原日志完全一致；只读 compare API 另确认 a884→2cc7 为 ahead 10、behind 0、merge base=a884。source 的父 e78bc9286e9ec85af6fecbd244b76af6ab698ec7 已有父 [2641e0f05f1202d6a29df533df0787bc0e4fcc21,a884f135...]。本轮没有自行运行 merge-tree，不把历史树值写成新执行。

04:41:23 UTC 末次只读：source-head job164359672095 completed/success；base-merge completed/failure；Architecture required job164386759299 queued、conclusion=null。main=99041e08440d9952b81fee198cb62eea6642189c。不能把 source lane success 或 queued required 写成整体通过。

原上传日志保留 artifact18378184066、771 B、报告 ZIP SHA256 97806386c5d70bf93cd1ac68c8e84eda310109aa3a6cad5ba7263181dd775a0a；本轮未重新下载/验该 ZIP。原 29,545 字完整失败日志及 jobs/run/PR、AGENTS、完整相关源码、固定 commit 原对象已保存/readback 为 Git blob 1a75c66bb9f9ad509be4e86b2d22406af69f61ae。新 compare/末次读数随候选包保存。

## 二、机制的准确表述

现有 helper 没有读取移动 refs/pull。它明确 GET /git/commits/{EVENT_MERGE_SHA}，而这个固定对象本身已基于较后的 main。把 ref 改为 SHA 已解决“查询时移动 ref”这一类问题，但不能令平台对象的第一父自动等于 payload base。已观察到两份输入不一致；不推测 GitHub 内部更细的生成顺序。

GitHub 官方说明 pull_request 的 GITHUB_SHA 是 PR merge branch 的合并提交，head.sha 是另一身份；rerun 保留原 GITHUB_SHA/GITHUB_REF。因此旧事件不能借重跑升级基线。
来源：
https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request
https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs

原拒绝正确，旧 run 永远保留失败。本候选采用显式 event-pair-v1 合同；原 event verifier 不放宽、不删除。

## 三、五路径最小接入

新增 scripts/hepta_ci_event_pair.py，继续复用原 verify_event_merge 的严格有序两父/tree判定。原 action 先构造以事件 B/S 为父的确定性候选 C，再由新 helper 验证。workflow 明示绑定 HEPTA_EVENT_PAIR_MERGE_SHA/TREE；docs consumer 重新核实际对象并复用同一 helper。新增14功能方法，原23方法保持，只迁移原 shell fixture 的绑定字段。

原 scripts/hepta_ci_merge_identity.py、hepta_ci_history.py、hepta_ci_candidate.py、synthetic-merge action 不改。新 helper 的全部 Git 对象读取禁用 replacement。没有新权限、daemon、moving-ref fallback 或扩大 native skip。

原 action 本来就执行 merge-tree --write-tree B S，再 commit-tree tree -p B -p S，固定作者时间、detached checkout，核 HEAD/tree/恰好两有序父。冲突非零或输出不是唯一tree必须拒绝，不能读取冲突输出第一行并当成功。
Git 原始文档：
https://git-scm.com/docs/git-merge-tree
https://git-scm.com/docs/git-commit-tree

## 四、新合同

B、S、base ref、repository 与 PR number 必须来自同一 GITHUB_EVENT_PATH 并与 workflow 参数相等；参数平台 SHA 必须等于 GITHUB_SHA。

实际待测对象 C 必须满足：HEAD=C；父恰为 [B,S]；tree=重新计算的 merge-tree(B,S)=action输出。不存在“采用平台第一父替代 B”。

平台对象 G 必须存在并保持完整检查：恰有两个父，第二父为 S；第一父 B2 只能等于 B 或在完整历史上被证明是 B 的后代；其 tree 必须等于重新计算的 merge-tree(B2,S)。更旧/不相关第一父、错 source/数量/tree 或缺对象都拒绝。新候选限定支持这次实际观察到的 main 前进方向，没有任意 base 通道。

收据分别保存 candidate、platform_merge、platform_base_relation、platform_matches_event_pair、event_pair_verified，current_base_checked 保持 false。C 与 G 不等时不把二者 SHA 或树冒充同一对象。docs 新 marker 分支同样重新验真实对象；旧无 marker 分支仍要求旧 G=B/S，故不会自动升级历史合同。

这是新的、显式的资格对象定义：它替换了“平台 merge 必须就是 payload pair”的不成立前提，但不放宽待测 B/S/tree，也不把 B2 记成已测。若治理真正要求只资格化平台 G 本身，本候选不能代替该要求，应继续拒绝并使用真正固定的 merge group 或基线稳定后的新事件。root 需审阅该合同后才能发布。

## 五、最终采用门逐字不变

从 YAML required: 起全部字节相同：always()、needs: qualification、无 continue-on-error、最终 GET current base ref、要求 ref名称/类型/SHA恰为事件 B、要求两个 lane aggregate result=success。原 native scope/相同tree复用规则不改；从 Select exact-tree native execution 起整段后缀逐字相同。source-head 成功或相同 tree 都不能绕过 final freshness。

| 场景 | 结果 |
| --- | --- |
| G与B/S一致，C严格正确，最终current=B且两lane成功 | 仅该合同的C/B资格 |
| G基于B后代、其自身对象正确，C仍严格为B/S | 记录两个对象；仍须最终current=B |
| C错父、错顺序/数量/tree，或缺对象 | 拒绝 |
| G错source/数量/tree，或第一父更旧/不相关 | 拒绝 |
| main推进到B之外 | 最终采用拒绝，历史身份可保存 |
| rerun旧事件 | B/S/G不更新，不能借用新main |
| 任一lane失败/取消/跳过 | required不能成功 |
| required queued | 尚未给资格结论 |

旧 run 的 main 现在已是99041...，因此即便未来执行新合同验证旧B/S，最终current≠B仍应拒绝。这是由现有门得出的逻辑后果，不是对旧run运行新代码。

最终GET只是观察时点，不是与真正merge原子绑定的租约。无法在main任意持续推进时既只测固定B又保证最终current=B必过。候选消除身份混用，不承诺消除真实基线失效。branch-protection strict/merge queue没有在本范围被修改或核定；如要原子采用，另审merge_group/队列，不通过放宽当前门解决。

## 六、审阅与执行边界

完整diff约31.7KB、五路径，含214行新verifier和283行新行为控制。按AGENTS的小阶段建议可分为：A共享verifier及不依赖新docs分支的核心控制；B显式workflow/docs接入及相应接口控制。当前提供的是完整最终候选，不宣称任何中间提交已构造/测试；落地时须分别固定其父/树和适用结果。

当前0 AST、0 import、0测试、0原生、0科学、0ref写入。实际只完成V8文本差分重建、required/native后缀同一性检查及Git逐字读回。后续有限计划为14新增+23原身份方法（37），再运行原candidate/transport回归与仓库适用格式；失败保留首次原件，不自动重试。没有借原source-head成功作为新源资格。
