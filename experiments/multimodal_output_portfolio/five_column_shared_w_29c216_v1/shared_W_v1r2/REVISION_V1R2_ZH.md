# V1R2：仅将 shared-W 的固定 provider 来源接到 Desktop V4

旧 V1、V1R1/acb8 和同点 58b6 全部保持原字。V3 preparation 的顶层 wheel METADATA 选择失败仍作为失败原件保留；本版不把它追认为成功，不下载、不安装、不启动模型或候选。

新 provider whole MF 固定为 `026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145`，其48个payload已逐字SHA核对。同点的7算法、9helper、NDU boundary pins及2个desktop边界文件共19件仍与58b6原门完全相同。因此不修改或重封same-point，不改变F/R数学，也不放宽任何来源/环境门。

本包唯一运行源码差分是 `source/sw_contract.py` 的 KEY 与 PROVIDER_SOURCE 两个字符串。新key前缀 `ndu-shared-projection-endpoint-29c21622-v1r2`；project/trial仍各自独立进程/normal。模板的provider source、prepared venv和preparation归属改为 `/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4`。其余11个shared-W运行模块和505个继承成员完整原字。

equal-five条件列混合、1/16唯一F32候选、共享W两行求和、实际新投影、完整新N2输出/72payload封存、旧目标后读、实际J严格上升与四H不降门、所有资源和调用数量都不改变。新五列方向研究是另一包，不进入本修版。

`metadata/PROVIDER_V4_COMPATIBILITY.json` 记录19件原门与V4路径；V3对应文件仍是历史记录。`REVISION_V1R2.patch` 和完整差分索引给出当前最小变化。所有actual preparation/F/point/R/project/trial字段保持null/false，必须由root在真实完整normal/归档/typed读回之后填入新binding。源码兼容不代表V4 preparation或任何科学已经通过。
