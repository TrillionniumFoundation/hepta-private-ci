# v3 原 147 参数：HIA 原生写回与整模型回滚补充

v3 的既有负质量结果现已绑定到实际 P641 F64 原生写回事务。HIA kernel 返回 34592 字节的原网络参数区，其中 147 个原 F64 词改变，4177 个受保护词保持。host 仅负责精确球范数验证和 gzip 物化；所得完整 checkpoint 的 162022 字节与 v3 封存的 selected_direct 候选逐字相同，SHA256 为 `aceda1cc5d8e85126374beba5f3684babda4ba3c10151e51eb9a104990dc8408`。

同一事务随后将实际 forward 返回的网络字节作为 inverse 输入，精确恢复原网络与完整 172222 字节 gzip，SHA256 为 `da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d`。全部非网络字段保持，实际保存词范数与 v3 证书相同。

| 验证项 | 实际收据 |
|---|---|
| 原生调用 | 4 次：2 次准入、2 次 owned stage/inverse |
| Core 准入 | 2 次 |
| 新 Actor、拟合、质量评价 | 全部 0 |
| 旧质量绑定 | candidate、seal、full materialization 与 RESULT 摘要全部绑定 |
| 租约 | generation 1，释放 1，active 0，pending 0 |
| 完整模型回滚 | 实际 inverse 消费 stage 字节后恢复原 gzip |
| 生产采用 | false |

既有科学评价摘要为 `88e0bf752fbae5a753fc5f19db8f42cc9c912aaa3ffa0f74d9e69067fdf14c08`。其两种 law 下 mean 门通过，risk 与 calls 门失败，决定仍为 REJECT。checkpoint 完全相同允许复用这一既有评价，不构成新质量结果，也没有把原负结果改称提升。

原生数学范围是原 F64 词的整数替换；质量计算仍是此前完整 checkpoint 上的 Python 原 Actor。这里闭合的是实际原生写回、既有质量身份绑定、失败 inverse 与租约关闭的链路，不代表整条质量执行器已原生化。

证据位于 `hia_wsp_runtime/f64_v3_bridge_v1/run_q1/RESULT.json` 和 `hia_wsp_runtime/f64_v3_bridge_v1/READ_ONLY_AUDIT.json`。独立只读审计核验了 69 条工件记录、原生/准入调用状态与 buffer hashes、147 实际变更词、4177 保护词、所有非网络字段及原 gzip 恢复。审计自身新增 Actor、Core、native 调用均为 0，原数据库摘要保持。
