# e266 独立配置扩展

此稿只在已审fc27共享核心上增加phase18的真实父失败配置和epic18_01配置；docstring和source flat路径改为v2。
新源3b635188abb806bb553a347c40689cf29eec8c6a，38638B/518行，SHAa8992a5bd85d717ec23ef23c5e4b99cedf3eb4d5cd681935f7f7ce85d3f9e743。
完整4处正反替换可精确恢复fc27；从def need开始所有函数全文逐字相同。先前四项仍由已stage的v1执行，不覆盖它。
真实phase18 failed2原件DELIVERY 1e580d7eb7ca4161c03bb5388e9ad725158a3b93：完整208871B receipt+正常status+5相关原record全部接回。
唯一e266欠块，4个2MiB GET都在响应头前RemoteDisconnected、写0B；原阶段其他15canonical/60part完成。
本新阶段完整重取e266：8×1MiB GET、8388608B新body、16777216B新payload storage；0旧payload读取/复用。
较小请求不保证修复连接失败。只精确冻结方法变化，不把错误改成timeout或猜认证/配额问题。
新source flat为ndu-fixed-input-mib-recovery-20261218-v2.py，新输出recovery_epic18_mib_01；原failed目录不改。
900H/840checkpoint/1GiB/CPU100/nice5/2HTTP/socket20/无自动retry与所有HTTP、SHA/stat、publication门完全沿fc27。
1MiB metadata/262144B receipt/65536B源码和stdin均不增。完整成功预期25件（含receipt）：7初始+8父原件+8part+1canonical+1receipt；父原件为receipt/status/source/canonical及4part原件。
绑定stdin5602B，CREATE仅4支持字段，不传mode；未执行、未H mutation、未改profile/route/限额。
旧所有unknown/cost null与本次RemoteDisconnected父回执保留；新schema仍须统一assembler/P显式适配，不能假成功。
