# F64 字值固定资格：实际通过

固定入口已实际退出 0，12/12 案例通过，19 次 API 启动包括 15 次正常返回和 4 次预期拒绝。29 件原件共 1,892,479 B 全部原字节保存；Root 对大小、SHA、manifest、全部 19 个完整 observation、旧 API observation 的投影、源码及 runtime 首末和实际 H 终态做了独立核对。

正例完整形成并复核 2048 行；2^53 原字造成小步消失时 p=0，正确拒绝；真实 hard 点积为零但向外包围未定号时保留 bounds_unresolved。末 root bound、p/4、RN 字和第九步的篡改按指定标签拒绝。偶/奇舍入、一次内缩、负零及 subnormal 半途归零均按固定要求通过。

这里没有真实矩阵、模型、AD 或新 LP 调用。资格通过只允许下一固定真实字值阶段；模型端仍须通过原五门。旧失败、未决和负结果保留。

详见 ROOT_FULL_REVIEW.json、原 RESULT.json、QUALIFICATION.json、MANIFEST.json 和每个独立 API 原件。EVENTS/RESERVATIONS 压缩流保留原字节；本 Root 核收没有重跑或解压其中的计算。
