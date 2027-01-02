# Guard48 R2：按官方 baseline-VM 投影核对 native prepared cases

这是原 48 例有限资格的接口修订。R1 的失败、原 store 和旧 source freeze 完整保留；本包是新的 v2 namespace。所有原输入、独立算术参考、作者、旧九函数 Core、open guard 和资源上限保持。新源当前没有生成、编译或执行。

`source/runner_custody.py` 只观察原 runner：在入口检查前记录尝试；先保存完整 VM/native 返回 Python 对象的规范 JSON，再按固定官方 `_value_observation` 投影 baseline。reference 入参必须仍是原 planned；native 入参必须等于本次 baseline 形成的全 48 prepared 对象。candidate VM 的 value、first_trap、ledger.resources 必须一致。原 SDK、expected 检查、selector 和授权不变。

16 个不支持域病例的 VM-derived expected 仅提供有限差分参照。它们仍须独立返回 2、保持输入身份并通过 VM/native buffer 哈希比较，输出必须丢弃，不能宣称独立完整 scratch 算术正确性或 raw native 字节已回收。

完整规则见 `R2_CUSTODY_CONTRACT_ZH.md`；R1 已发生成本见 `history/R1_FAILURE_REPORTED.json`。所有模板均 false。Root 必须依序审源码、create-only 字节物化、绑定 Node、一次源生成及静审、fresh metadata，然后另签唯一资格 admission。压缩字节 stager 和实际 payload 在独立 delivery 包，不含科学派发授权。
