# 全局终端 NDU：二次参数外层与信息集序列递推

三份正文给出同一声明目标的精确表示、内层完整信息策略递推及保覆盖外层。
先读 QUADRATIC_COORDINATE_CONTROL_REVIEW_ZH.md，再读 PERFECT_RECALL_SEQUENCE_DP_ZH.md 和 ADAPTIVE_COVER_AND_SOURCE_SCOPE_ZH.md。

固定两参数后，内层最大化期望二次效用；同一信息集共享动作，同一父序列下不同信息集的最优贡献相加。
外层在覆盖全部策略接触点的二维矩形上自适应细分，以完整上下界差控制误差。一次内层递推不等同于外层已完成。
实现可直接返回可行策略的 F 下界，因此外层目标界本身无需重新求每条策略的 NDU 平方根。

二参数表示与 sup 交换来自原 V2（785842677cdc0da113c2728b07cd2aea7213e038）；本次增量是精确残差形式、信息集序列接口、保覆盖上界与停止规则。
本版本是完整证明与实现合同。新求解器尚未执行；未改变原 256 策略准入及旧实际记录。
历史 V2 和原 16 件信息集包原字保存在 ORIGINAL_COMPLETE_PACKET.json 的 complete_original_utf8 中。
root 独立审阅及纯有理参数域补充见 ROOT_REVIEW_ZH.md。
