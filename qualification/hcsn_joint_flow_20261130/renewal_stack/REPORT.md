# Two active layers of boundary-crossing and reset on eight temporal datasets

Each layer carries an eight-bin live population and one refractory compartment. Both layers evaluate a homogeneous He–Xiong equity and a supplementary American put sharing its wall. The first layer changes its liability scale with the observed sequence. The second layer uses only the first layer's continuous messages. The wall translates surviving reserves; a crossing contributes a real-valued mass to the spike channel. Old refractory mass re-enters the live population one step later. The local drift depends on mean equity and put relative to their reset values. Prices affect dynamics as chosen model feedbacks, whose signs and gains require empirical testing. The channel model describes a population expectation, without resolving a particular neuron's random spikes.

For log margin starting at x>0, let K(i,j) be the absorbing drifted Gaussian transition integrated over bin j; F(i) is the first-passage probability in the step. At an instantaneous wall increase Δb, use x = x_i − Δb. For x <= 0, assign the entire bin to a hit. Otherwise use the reflection formula. Denote the live row vector by p and the refractory scalar by r. The update is p_next = pK + r e_reset and r_next = pF. Consequently p_next 1+r_next = p1+r because K1+F=1. The empirical 20-step maximum mass error across all tasks and ablations is 5.11e-15, the single-row maximum is 7.55e-15. Seventy-two one-step checks independently integrated the positive killed heat kernel and hitting-time density, including six instantaneous crossings. Maximum disagreement was 1.93e-15.

Test accuracy counts on eight official UCR/UEA partition pairs:

|Dataset|Test|NN|Raw ridge|Fixed LIF|Single price|Two price|No local price feedback|Two polynomial|Wall only|No reinjection|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|ArrowHead|175|140|114|89|107|110|102|109|108|106|
|BasicMotions|40|24|34|35|33|32|32|32|33|34|
|GesturePebbleZ2|158|125|121|118|108|109|108|109|108|106|
|GunPoint|150|135|114|123|111|103|105|107|111|100|
|ItalyPowerDemand|1,029|986|969|834|937|939|937|938|939|926|
|JapaneseVowels|370|357|360|363|360|359|359|359|360|359|
|PickupGestureWiimoteZ|50|34|30|31|26|26|26|26|27|27|
|RacketSports|152|122|122|118|123|122|124|123|124|122|
|Pooled correct|2,124|1,923|1,864|1,711|1,805|1,800|1,793|1,803|1,810|1,780|

Across the eight tasks, mean balanced accuracy was 79.63% for raw, 76.86% for fixed LIF, 76.22% for one price layer, 75.54% for two price layers, 75.13% without local price feedback, 75.87% for two polynomial layers, 76.64% for wall only and 75.41% without reinjection. Pooled correct estimates weight ItalyPowerDemand heavily. Relative to fixed LIF the two-price model won three tasks and lost five, including a 105-example improvement on ItalyPowerDemand. Against raw ridge it tied one and lost seven. Held mean cumulative hits per sequence and coordinate across tasks ranged from 0.617 to 0.928 for the full two-layer model. A mean below one is compatible with multiple hits on a subset of paths. For the absorbing model, cumulative hits equal final absorbed mass. The recurrent price model carries live and refractory mass and its total hits can exceed unity on individual paths, although this assay does not count exact paths.

The single-step constants are analytic under a piecewise-constant wall and drift after each instantaneous jump. Each tick reprojects its live distribution to eight representative starts; this approximation changes later hitting laws. The arbitrary unit of time and fixed coefficients have no biological calibration. This is a fixed-reservoir comparison on separately supervised temporal datasets. Four hard LIF units plus input per coordinate and affine ridge are a low-cost comparator; these tests do not qualify an advantage over trained LIF, Transformers, or multimodal pretraining. The second layer's feedback prices are not a task-independent accuracy improvement in this assay. Durations are CPU, environment-local, and subject to concurrency. All code and results carry source-data/predictor checksums.

Use `python verify.py` from this directory or any working directory. For a full rerun call `python run.py DATA_DIR CONVEX_SPEECH_DIR DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY DATASET --out RESULTS_DIR`. Data archives are https://www.timeseriesclassification.com/dataset.php . Original financial model is https://www.princeton.edu/~wxiong/papers/rollover.pdf .
