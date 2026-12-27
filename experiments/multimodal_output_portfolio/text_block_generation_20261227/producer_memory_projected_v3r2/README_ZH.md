# 独立 T producer V3r2

原 T V2 的 FAILED、原 Direct 零参数回退与 memory-only V3 保持原字。新候选的数值变化只有确定性盒投影：Shared和Direct使用相同规则；完整原OptimizeResult不变，仅复制并夹紧6392参数到原[-4,4]，保留gamma以及所有原在盒内的词（含正负零）。全部原Fraction margin严格为正才支持，owner只取proposal_check.projected_x；否则仍回退零T。不能把solver的success或gamma当成精确最优或投影后margin下界。

原保存Direct两词投影及744条margin正的分析，只证明历史solver返回存在合法候选；本轮仍执行新的LP和完整硬生成/评分，不能用旧数组替换新返回，也不预设新返回只改两词。所有24bundles/96payloads、可见位、目标顺序、费用、CE及递归NDU均保持原实测矩阵，没有探索偏置。

四份memory-only Python（a72g_typed、tb2_artifacts、run_text_block、tb2_success）逐字继承。每次独立数组出现仍核全NPY字节和声明；缓存仅持有原不可变字节的只读view，128MiB/32768内容界保持。完整图解码2M visits/256 depth、完整比较2M visits/48 depth、整数/Fraction4096bit原门均不扩大。相同图内对象别名仍按原引用处理。清理释放缓存及大图引用、保留首错。原actor72_io本来已是1MiB流式SHA/CRC/EOF归档，本次没有改它。

M01–M05唯一正常作业1a2b64c1f21-d253-3b20b已通过：59原观察、29调用/12返回/17预期拒绝，完整175264B原ZIP和正常182/0两流已独立核验。此范围仅小型合成内存语义，不能代替完整T的2GiB/180s实际门。

调用仍1208 named、647 snapshots、3063 captures、2 events、3065 frames；两LP、128物理ticks、8目标payload读取、8fresh LINEARIZE不省略。新增后处理不是零成本：最多复制2×6393个F64词、扫描2×6392参数，保留变化记录；原Direct曾在盒门提前拒绝，新规则会实际执行完整margin检查。新增数组、Fraction和metadata都计入原work/raw/AS。正常300s/1CPU/2GiB、child240s/work180s/CPU190–200、native20–25、raw768MiB、science ZIP1GiB/outer2GiB、4GiB盘门全保留；进程CPU限额不冒称全树加总RLIMIT。

SOURCE_PACKET含61个science payload、6个executor payload及两MF。内部v2 schema/phase保留作兼容接口；独立revision、MF、owned root和normal key标识新版本。源码物化只做54 AST/compile，不导入候选。科学启动只由root在完整审阅、Git发布和真实metadata绑定后执行。

cohort binding只改source manifest，其余旧输入路径/大小/SHA及监督曝光状态保持；复用历史operator_preparation读数，不重复复制/打开targets凑数，也不把历史2descriptor+8payload读数计为本轮新增staging。新科学仍实际读取原合同中的2descriptor/8payload。

完整raw x和projected_x都保留在返回图。新recovery须用projected_x核支持的owner；旧T2独立reader的raw-x盒/metric/owner规则不能直接追认本版本。独立reader补丁另行保全，未执行的reader不能称为实际通过。详见RECOVERY_INTERFACE.json。
