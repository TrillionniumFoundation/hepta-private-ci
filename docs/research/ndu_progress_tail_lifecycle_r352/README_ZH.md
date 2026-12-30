# progress-tail 后继维护修复

source/qualify_tail.py 为最终后继源码；完整差异与旧冻结 manifest 原文独立保留。PEER_REVIEW_ZH.md 和 ROOT_REVIEW_ZH.md 说明首错保留修复、已有 789 个 mock 检查及未覆盖的外层出口。

COMPLETE_MAINTENANCE.original.json 保留全部 25 个成员；utf-8、base64 和 gzip-base64 各按其显式格式恢复，不能把压缩身份与解压后身份混用。完整旧/新源码、固定回归协议、执行原件、失败见证和全部 fixture 均可恢复。

FUTURE_STAGING_CONTRACT.json 记录将来新资格目录需要的源身份。这份源码本次没有执行原63件科学菜单，也没有修改旧 SOURCE_CANDIDATE_V1。下一次新调用必须使用自己的完整冻结 manifest 和执行记录。
