# I/S 原 12 项普通测试准备

完整准备、原来源和精确差分保留于本目录。ROOT_PREPARATION_ACCEPTANCE_V1.json 已接受此绑定；当前环境离线，BUILD 和测试仍为 0。未来只允许在新鲜环境身份、目录与容量门通过后调用原套件一次，不能重放 UNKNOWN。

原 58 文件的 path、text、bytes、SHA256、Git blob 和 lines 保持相同。输入行省略原 role 并新增 staging origin；原 role 和完整来源仍在原 packet/map/freeze。冻结 handoff 中的 original58_full_objects_unchanged 只应按原文件正文及身份理解，不能用它声称整个原 JSON 行对象逐字相同。ROOT 接受明确记录这一投影，没有重建原 58 源。

执行源共 61 件，正常最多 70 个 pre-manifest 原件、71 个归档成员；显式 95/96 计数帽、4 MiB 展开、2 MiB ZIP 和原 20+5/45 秒保持。原 12 项 scalar codec 测试不导入 Torch、owner 或 capture，也不读取历史 outbox；这不代表真实 H36 新目标闭环已经运行。
