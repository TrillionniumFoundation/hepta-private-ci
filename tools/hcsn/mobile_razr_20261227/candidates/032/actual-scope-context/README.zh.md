# Calculator032 实际调用入口复现

使用未修改的实装032 classes JAR（8368658 B，185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378），输入原失败后的完整 Recents 及后来两份完整 Recents。三份输入均在 SelectedUnassignedRecents.detect 和 PublicDormantRecentRead.physicalScopeSelectedIfPresent 复现 PHYSICAL_HISTORY_CANDIDATE_IDENTITY。

同样三份输入进入原 typed scope parser 或原 owned-pair parser 均通过，3875 保留为 live leaf。这明确定位 selected-history 预扫描的上下文传递缺口；旧 HOME 分支诊断已撤回。

ScopeContextProbe 使用原始目标 wire；Binder Task、token、cookie 和时间值为显式 HOST 夹具。结果仅验证解析分支和原错误调用链，不授予设备权限，不表示真实回收、手机业务或修复后 APK 已通过。真实 cleanup 仍必须从原 retained 句柄和新 census 获得 OwnedPair。

源、命令和所有原始输入的路径、长度、SHA256 均在 RESULT.json。phone_operations=0；production_classes_modified=false。
