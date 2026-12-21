# A4b：scalar temporal-credit 持久训练的执行前合同

日期：2026-12-20。固定基础为A4a产品提交2a361f8fb985e2243dab2fb352cadf44e91debff；父研究头e17882499dbf82ea3ddc5cefc4300cfe657b0492。本文件在A4b训练、journal接纳或资格执行之前固定。只有后续实际执行和审阅记录才能给出通过结论。

## 1. 范围与原主干

复用codex-rs/hepta-neuron/src/cell_head_training_frame_store.rs的Store<Profile,W>。原blob为c8592d0c31992d2d3c8b9ee4560c4ad76288bbe1，其frame、LockedFile、witness、fsync、CAS、两帧上限及恢复逻辑保持原字节。Raw/Strict profile、原授权consumer-entry、原codec和live permit不改变。

现有Store/Profile是内部接口，而A2/A3位于独立研究crate。新增有限的数据存储facade使typed profile能复用它，避免复制日志或把全部研究learner迁入产品。facade只提供历史数据持久化与回读，不发放训练或动作权限。

## 2. 拟实现的最小公开接口

~~~rust
pub trait CellTrainingDataProfileV1 {
    type Owners;
    type Status;
    const PROFILE_ID: &'static str;
    const SCHEMA_VERSION: u32;
    const MAXIMUM_PAYLOAD_BYTES: u32;
    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, CellHeadTrainingErrorV1>;
    fn empty() -> Self::Status;
    fn transition(
        status: &Self::Status,
        payload: &[u8],
        owners: &Self::Owners,
    ) -> Result<Self::Status, CellHeadTrainingErrorV1>;
}
~~~

CellTrainingDataJournalV1<P,W>字段私有，提供open(File,W,Owners)、binding_digest(&Owners)、readback(&mut self)、append(&mut self,&[u8])和recover(&mut self)。不暴露可变File、W、status，也不提供permit、learner构造或propose入口。transition是profile的纯数据校验/状态转换合同，不能用它执行训练或外部动作。

## 3. 身份、边界及写入顺序

facade使用固定新MAGIC HPTXFR01及独立extension.frame.v1域；外部profile不能选择MAGIC或frame domain。PROFILE_ID必须在hepta.cell-head-training.extension.*命名空间，schema非0。header绑定facade版本、完整profile ID、schema、固定max和完整owner bytes，不能把raw/strict文件重新解释为新profile。

owner bytes最大64KiB；MAXIMUM_PAYLOAD_BYTES为1..=1MiB的关联常量，运行中不变。进入原Store前检查u32/usize/u64转换和最多两帧加40字节header的全部长度运算。

append顺序固定为healthy检查、size检查、纯transition、原persist、成功后更新内存status。任何persist失败返回原error，不伪装完成；不确定状态下readback继续受healthy约束，recover只恢复data。合法文件路径、独立witness和host所有权仍由原运行环境管理；复制历史字节不转移live attempt所有权。

## 4. 独立temporal profile及材料

研究crate使用PROFILE_ID=hepta.cell-head-training.extension.scalar-credit、SCHEMA_VERSION=1，状态为Empty→AdmittedUnknown→Completed。

Admission保存实际HEPTACH1源bytes、A3 source receipt中各自有类型的身份、scope/真实bundle、声明的cell frontier、A2合同/单一坐标/1..64完整rows、原request与预算、两类authority observations。不将bundle owner、registry receipt、声明frontier或payload/semantic-head身份混为同一对象。

A2增加只读borrowed_inputs getter，并将原new中的纯source/row身份检查抽为inspect_inputs(&ScalarCreditInputsV1)返回typed输入身份，new继续复用同一检查。propose及数值算法保持原字节；冷codec复用这项纯检查，不构造learner或重新计算credit，不复制身份规则。材料在A3 CURRENT纯闭包内从真实回读port冻结。run再经同一真实工件/bundle owner和CURRENT回读实际payload，逐字段核对后调用新的A2 port。journal fsync在A3纯闭包之外、原model authority consume闭包内，遵守原A3外部效果边界。

rows来源权限和model update权限分别由原owner适配器提供；调用者不能提交boolean或自报receipt替代权威读取。本轮独立验收使用明确命名的ControlledQualificationAuthority，处理管理员持有的受控rows/use/budget policy；不声称获得真实用户轨迹或生产Memory权限。所有原候选/来源声明的authority bits继续保持DENY_ALL。

## 5. attempt生命周期与冷读

只有Empty状态的成功durable admission可以产生一次live permit。run消耗它；源码/权限改变、fit失败或提交不确定也不能恢复这个许可。非空journal重开、历史readback或lost ACK均不能重新创建learner许可或再次计算credit。

Completion保留原request、credit_calls、完整typed frozen receipt、credit/head错误、elapsed/result及实际可选HEPTACH1候选bytes。codec做canonical roundtrip、字段关系和严格head解码；冷读不调用credit，不重新构造候选来修补记录。

受控集成的完成判据为真实A3发布/读取/接纳→typed durable admission→一次实际A2调用→原候选及receipt持久保存→冷恢复同一字节。独立评价、selection/adoption、下一run实际消费和真实用户来源仍需其各自路径验证。

## 6. 有限验证与交付

分别保留旧raw兼容、新facade状态机、typed profile和A3受控整链的执行记录，不能把不同测试拼成未实际执行的入口。验证普通合法流程、合同边界拒绝、完整/不确定记录恢复、canonical字段关系及实际credit_calls；不扩大为整个工作区或生产部署资格。

旧profile固定文件/codec不变；原测试中的实际成功与ignored显式probe分别记账。记录全部实际失败、源manifest、依赖锁、stdout/stderr、构建/测试成本和最终格式化前后pins。

按三个可审阅阶段交付：facade及普通功能gate；typed material/receipt codec与profile；真实A3受控集成与冷恢复。每个Rust文件不超过500行，每次提交手写diff不超过800行；生成证据另记。子代理只上传Git对象，根代理核对父blob后更新研究分支。
