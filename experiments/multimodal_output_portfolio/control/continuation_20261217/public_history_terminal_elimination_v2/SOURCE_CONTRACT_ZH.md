# Terminal flow elimination V2：源码阶段合同
1. 新 flow 16c7b4be3b6ce5ce4edab73f8128d1e7e85cd7c6（365行）、driver cbacd3f5f38189f372326c676eabfb6f144200f6（142行）、tests ed684b47d6260cef1c701ceb818da174967e1e5d（193行），共700行独立新源码；均未执行/AST。
2. 原V1 flow54473/driverd964、已运行V1九旧例＋51/100、原parser35475/intervale51/有理simplexac3f全保留。不回写任何旧文件或结果。
3. 只对非根terminal x做精确K*u代入，根terminal固定x保留。全部history原字、hidden posterior、chance、STOP/failure、quality、root mixture/floor_scope原样。
4. 代入后的primal必须重构所有原x，核原等式/动作下限，并从原latent逐路径重算每个history概率及七矩；不只核最后目标。
5. 每个reduced dual/Farkas另补被删incoming行的c−λQ乘子，并核原全部x/u列及RHS。该完整lift成功前不能更新最终lower或infeasible。
6. driver有独立精确空行门：若某原代入不等式为0≥正rhs，构造单λ的Farkas，仍经reduced及完整原列验证。此分支无simplex/pivot，phase_i_value为null，不把它冒称Phase-I运行。
7. 被删列只减少solver矩阵，96变量/160行/2048非零/32768cells/256pivot原cap不增；原4MiB/1024latent/128group、2M共享work/45秒及2048bit retained Fraction原样。
8. 逻辑原127列仅用于按forest重构/逐列核，不分配127列tableau。单根全四模态H2上界54变量/67行/325非零/15946candidate cells；更大shape仍可unknown。
9. 临时整数可能超过2048bit；预算/bit/time不足仍unknown并保原已验证seed或lower。不能因reduced solver嵌套记录有farkas就绕过top-level完整lift状态。
10. six unchanged helper definitions是_row/matrix_data/_mix/evaluate_probabilities/check_counts/hamilton；新schema为hepta.public-history-floor-flow-lp-terminal-v2。原count/Hamilton/floor接受及CE有向变换不改。
11. tests只读原九例完整SHA，从其中六个可行law按固定合法count比较V1/V2原矩阵/原latent结果，不要求非唯一最优count同一性，也不声称重新验收全部九例。
12. 新宽图为解析fixture：82latent/public nodes、9decision、73terminal、45u。验证旧127列正常拒cap、新54列、原完整primal及常收益dual；故意改reduced cost会被完整原列门拒绝。
13. 新zero-text全支持解析fixture明确quality0、κ=1/4，手构Farkas及新driver完整lift须一致；不代表任何自然生成器已证明零质量。
14. 新纯terminal population用两个公开初态、等权混合及固定质量下限，验证无action时非零partition不丢。所有新fixture目标/概率事前固定，无模型、RNG、训练或eval选参。
15. proposed tests含10个记录（六旧可行law＋宽图、零质量Farkas、纯terminal混合、新driver）；test自身没有normal PROCESS/资源授权，未知仍须future runner保前缀。
16. 本阶段未写新runner或派发请求。下一执行包须固定新模块/原依赖完整字节、输入原件、同预算与失败出版；旧V1已通过结果不能充当本V2结果。
17. producer provenance、双mask实际trace、完整字节接收、NN表示能力/全局最优/部署授权均不由此源码阶段自动获得。ROOT独占H/ref。
