//! Experimental HTE5 constant-drive runs for the existing typed owner.
//!
//! Q24 input and output, 48 extra state bits, external Q102 rates per microsecond.
//! The new drive applies from the preceding timestamp. Only coordinates whose
//! drive changes start a new run. An unchanged run is always evaluated once
//! from its original anchor to the requested time, never by folding samples.
//! This gives partition-invariant endpoints for this integer kernel. Every
//! tick still binds the complete prior receipt chain and its own observation.
//! Restore requires the exact external configuration and an independent pin.

use std::num::NonZeroU64;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellExecutionError::InvalidDefinition;
use crate::CellExecutionError::StateTransitionRejected;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;
use crate::relaxation;

const H: i64 = 8 << 24;
const SCALE: i128 = 1 << 48;
const MAGIC: &[u8; 5] = b"HTE5\x01";
const DOMAIN: &[u8] = b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1";
const HEADER: usize = 5 + 8 * 32 + 3 * 8;
const ROW: usize = 10 + 8 + 4 + 4;
const MAX_WIDTH: usize = 256;

// Use floor and a nonnegative remainder, including for negative states.
fn project(value: i128) -> i64 {
    let q = value.div_euclid(SCALE);
    let rem = value.rem_euclid(SCALE);
    let bump = 2 * rem > SCALE || (2 * rem == SCALE && q % 2 != 0);
    (q + i128::from(bump)) as i64
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AnchoredTraceConfig {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub weights_digest: Digest32,
    pub generation: Generation,
    pub rates_q102: Vec<u128>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AnchoredCheckpoint {
    // HTE5 | format | config, weights, predecessor, scope, objective, body,
    // NDU, input | sequence,time,width | rows | digest of preceding bytes.
    // Each row holds a signed i80 anchor, u64 time and two i32 channels.
    // Every field is big endian. Only validated constructors create this type.
    wire: Box<[u8]>,
    digest: Digest32,
    sequence: u64,
    time: u64,
}

fn read<const N: usize>(bytes: &[u8], offset: usize) -> [u8; N] {
    let mut value = [0; N];
    value.copy_from_slice(&bytes[offset..offset + N]);
    value
}

#[derive(Clone, Copy)]
struct Run {
    anchor: i128,
    since: u64,
    drive: i64,
    prediction: i64,
}

impl Run {
    fn unpack(row: &[u8]) -> Self {
        let mut x = [if row[0] & 128 == 0 { 0 } else { 255 }; 16];
        x[6..].copy_from_slice(&row[..10]);
        Self {
            anchor: i128::from_be_bytes(x),
            since: u64::from_be_bytes(read(row, 10)),
            drive: i64::from(i32::from_be_bytes(read(row, 18))),
            prediction: i64::from(i32::from_be_bytes(read(row, 22))),
        }
    }

    fn append(self, bytes: &mut Vec<u8>) {
        // The convex state range is [-2^75,2^75], strictly inside signed i80.
        bytes.extend_from_slice(&self.anchor.to_be_bytes()[6..]);
        bytes.extend_from_slice(&self.since.to_be_bytes());
        bytes.extend_from_slice(&(self.drive as i32).to_be_bytes());
        bytes.extend_from_slice(&(self.prediction as i32).to_be_bytes());
    }

    fn at(self, time: u64, rate: u128) -> Result<i128, CellExecutionError> {
        let elapsed = time.checked_sub(self.since).ok_or(StateTransitionRejected)?;
        let Some(dt) = NonZeroU64::new(elapsed) else {
            return Ok(self.anchor);
        };
        let y = relaxation::next(self.anchor, self.drive, rate, dt)
            .ok_or(StateTransitionRejected)?;
        let d = i128::from(self.drive) * SCALE;
        if !(self.anchor.min(d)..=self.anchor.max(d)).contains(&y) {
            return Err(StateTransitionRejected);
        }
        Ok(y)
    }
}

impl AnchoredCheckpoint {
    pub fn encoded(&self) -> &[u8] {
        &self.wire
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.time
    }

    fn rows(&self) -> impl Iterator<Item = &[u8]> {
        self.wire[HEADER..self.wire.len() - 32].chunks_exact(ROW)
    }

    fn run(&self, index: usize) -> Run {
        let pos = HEADER + index * ROW;
        Run::unpack(&self.wire[pos..pos + ROW])
    }
}

impl sealed::Checkpoint for AnchoredCheckpoint {}

impl CellCheckpointV1 for AnchoredCheckpoint {
    fn digest(&self) -> Digest32 {
        self.digest
    }

    fn sequence(&self) -> u64 {
        self.sequence
    }

    fn bounded_encoded_bytes(&self) -> usize {
        self.wire.len()
    }
}

impl AnchoredTraceConfig {
    pub fn new(
        model_digest: Digest32,
        normalization_digest: Digest32,
        weights_digest: Digest32,
        generation: Generation,
        rates_q102: Vec<u128>,
    ) -> Result<Self, CellExecutionError> {
        let config = Self {
            model_digest,
            normalization_digest,
            weights_digest,
            generation,
            rates_q102,
        };
        config.digest()?;
        Ok(config)
    }

    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || self.weights_digest.is_zero()
            || !(1..=MAX_WIDTH).contains(&self.rates_q102.len())
        {
            return Err(InvalidDefinition);
        }
        let mut bytes = DOMAIN.to_vec();
        for digest in [self.model_digest, self.normalization_digest, self.weights_digest] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.extend_from_slice(&(self.rates_q102.len() as u64).to_be_bytes());
        for rate in &self.rates_q102 {
            bytes.extend_from_slice(&rate.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn encoded_len(&self) -> Result<usize, CellExecutionError> {
        self.digest()?;
        Ok(HEADER + ROW * self.rates_q102.len() + 32)
    }

    /// Expected identity comes from an independently retained checkpoint.
    /// Loading a checkpoint does not replace the owner's journal recovery.
    pub fn restore(
        &self,
        bytes: &[u8],
        expected: Digest32,
    ) -> Result<AnchoredCheckpoint, CellExecutionError> {
        if bytes.len() != self.encoded_len()? {
            return Err(StateTransitionRejected);
        }
        let state = self.decode(bytes.into(), expected)?;
        let _ = self.scaled(&state)?;
        Ok(state)
    }

    fn decode(
        &self,
        wire: Box<[u8]>,
        expected: Digest32,
    ) -> Result<AnchoredCheckpoint, CellExecutionError> {
        let (sequence, time) = self.inspect(&wire, expected)?;
        Ok(AnchoredCheckpoint { wire, digest: expected, sequence, time })
    }

    /// Checkpoint rows carry no rate table. Use the bound table or decline.
    pub fn scaled(&self, state: &AnchoredCheckpoint) -> Result<Vec<i128>, CellExecutionError> {
        if &state.encoded()[5..37] != self.digest()?.as_array()
            || state.bounded_encoded_bytes() != HEADER + ROW * self.rates_q102.len() + 32
        {
            return Err(StateTransitionRejected);
        }
        state.rows().zip(&self.rates_q102)
            .map(|(row, &rate)| Run::unpack(row).at(state.time, rate))
            .collect()
    }

    pub fn trace_q24(&self, state: &AnchoredCheckpoint) -> Result<Vec<i64>, CellExecutionError> {
        Ok(self.scaled(state)?.into_iter().map(project).collect())
    }

    fn inspect(
        &self,
        wire: &[u8],
        expected: Digest32,
    ) -> Result<(u64, u64), CellExecutionError> {
        let size = self.encoded_len()?;
        if wire.len() != size
            || &wire[..5] != MAGIC
            || &wire[5..37] != self.digest()?.as_array()
            || &wire[37..69] != self.weights_digest.as_array()
            || &wire[size - 32..] != expected.as_array()
            || Digest32::of_bytes(&wire[..size - 32]) != expected
        {
            return Err(StateTransitionRejected);
        }
        let sequence = u64::from_be_bytes(read(wire, 261));
        let time = u64::from_be_bytes(read(wire, 269));
        let width = u64::from_be_bytes(read(wire, 277));
        if sequence == 0 || sequence > time
            || width != self.rates_q102.len() as u64
            || (sequence == 1) != Digest32::from_array(read(wire, 69)).is_zero()
            || [101, 133, 165, 197, 229].iter()
                .any(|&i| Digest32::from_array(read(wire, i)).is_zero())
        {
            return Err(StateTransitionRejected);
        }
        let limit = i128::from(H) * SCALE;
        for row in wire[HEADER..size - 32].chunks_exact(ROW) {
            let run = Run::unpack(row);
            if !(-H..=H).contains(&run.drive)
                || !(-H..=H).contains(&run.prediction)
                || !(-limit..=limit).contains(&run.anchor)
                || run.since == 0
                || (sequence == 1 && (run.since != time
                    || run.anchor != i128::from(run.drive) * SCALE))
                || (sequence > 1 && run.since >= time)
            {
                return Err(StateTransitionRejected);
            }
        }
        Ok((sequence, time))
    }
}

impl sealed::Kernel for AnchoredTraceConfig {}

impl CellKernelV1 for AnchoredTraceConfig {
    type Checkpoint = AnchoredCheckpoint;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if self.weights_digest != runtime.weights_digest
            || self.encoded_len()? as u64 > runtime.resource_envelope.checkpoint_bytes
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()?),
                self.rates_q102.len(),
            )
            .map_err(|_| InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        let config = self.digest()?;
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
        {
            return Err(StateTransitionRejected);
        }
        if let Some(prior) = previous {
            // The checkpoint is immutable and built only by decode.
            let bytes = prior.encoded();
            if bytes.len() != self.encoded_len()?
                || &bytes[5..37] != config.as_array()
                || &bytes[101..133] != frontier.scope.as_array()
                || &bytes[133..165] != frontier.objective.as_array()
                || &bytes[165..197] != frontier.body.as_array()
                || prior.sequence.checked_add(1) != Some(frontier.sequence)
                || frontier.monotonic_micros <= prior.time
                || Digest32::of_bytes(&bytes[..bytes.len() - 32]) != prior.digest
            {
                return Err(StateTransitionRejected);
            }
        } else if frontier.sequence != 1 {
            return Err(StateTransitionRejected);
        }
        Ok(())
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
        self.validate_frontier(
            &CellKernelFrontierV1 {
                scope: input.scope_digest,
                objective: input.objective_digest,
                body: input.body_digest,
                sequence: input.sequence,
                monotonic_micros: input.monotonic_micros,
            },
            previous,
        )?;
        let width = self.rates_q102.len();
        if input.ndu_digest.is_zero() || input.input_digest.is_zero()
            || input.drive_q24.len() != width
            || input.prediction_q24.len() != width
            || input.drive_q24.iter().chain(&input.prediction_q24)
                .any(|v| !(-H..=H).contains(v))
        {
            return Err(StateTransitionRejected);
        }
        let mut bytes = Vec::with_capacity(self.encoded_len()?);
        bytes.extend_from_slice(MAGIC);
        for digest in [
            self.digest()?,
            self.weights_digest,
            previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input.scope_digest,
            input.objective_digest,
            input.body_digest,
            input.ndu_digest,
            input.input_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for n in [input.sequence, input.monotonic_micros, width as u64] {
            bytes.extend_from_slice(&n.to_be_bytes());
        }
        for (i, &rate) in self.rates_q102.iter().enumerate() {
            let drive = input.drive_q24[i];
            let prediction = input.prediction_q24[i];
            let run = if let Some(prior) = previous {
                let old = prior.run(i);
                if old.drive == drive {
                    Run { prediction, ..old }
                } else {
                    Run { anchor: old.at(prior.time, rate)?, since: prior.time, drive, prediction }
                }
            } else {
                Run { anchor: i128::from(drive) * SCALE, since: input.monotonic_micros,
                    drive, prediction }
            };
            run.append(&mut bytes);
        }
        let digest = Digest32::of_bytes(&bytes);
        bytes.extend_from_slice(digest.as_array());
        let state = self.decode(bytes.into_boxed_slice(), digest)?;
        let activation_q24 = self.trace_q24(&state)?;
        let active = activation_q24.iter().filter(|&&v| v > 0).count();
        let error: i64 = activation_q24.iter().zip(&input.prediction_q24)
            .map(|(&x, &p)| (x - p).abs()).sum();
        Ok((state, CellKernelSignalV1 {
            activation_q24,
            active_fraction_ppm: (active * 1_000_000 / width) as u32,
            prediction_error_q24: error / width as i64,
            projection_count: 0,
        }))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cell_test_support::checked;
    use crate::cell_test_support::d;
    use crate::cell_test_support::definition;
    use crate::cell_test_support::id;
    use crate::cell_test_support::input;
    use crate::cell_test_support::scope;
    use crate::*;
    use codex_hepta_infer_core::NeuronFeatureObservationV1;
    use codex_hepta_infer_core::NeuronFeatureReceiptV1;
    use codex_hepta_infer_core::NeuronFeatureRequestV1;
    use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
    use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
    use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
    use codex_hepta_types::AuthorityPosture;
    use std::cell::Cell;
    use std::fs;
    use std::fs::OpenOptions;

    const Q: i64 = 1 << 24;

    const ONE: i128 = 1 << 72;
    // Independent integer-reference values, ordered by increasing encoded rate.
    const RATES: [u128; 151] = [
        220152716199, 331809274939, 500095555650, 753732893172, 1136009444258, 1712168155500,
        2580541744196, 3889335093721, 5861919306392, 8834954337085, 13315846578315, 20069347653892,
        30248074193699, 45589224333861, 68711064448396, 103559787353630, 156083007050249,
        235244835011667, 354555780578026, 534378582786135, 805403508793385, 1213886246328665,
        1829542338638989, 2757445501171250, 4155960499709369, 6263771185253947, 9440616546755254,
        14228687183319541, 21445160700902168, 32321669003072707, 48714500288181382,
        73421410821997257, 110659116591622969, 166782958100957601, 251371563136186545,
        378861626349624280, 571011812670781990, 860616297699890214, 1297101733153978345,
        1954962868641557652, 2946476533088969770, 4440863864630144464, 6693171197091738192,
        10087798689435727816, 15204105707440848081, 22915289795098581441, 34537414860011168556,
        52054023138195753759, 78454665349291369187, 118245125813394379813, 178216422393442215527,
        268603826096314048781, 404833709624696490311, 610156358642957182399, 919614086330822866103,
        1386021887338788678558, 2088981346346072420857, 3148466200458484658664,
        4745298196543714141512, 7152007847771070385453, 10779347079143622472016,
        16246392051828366638173, 24486200580033800694393, 36905056638601244145315,
        55622480141281560293483, 83832964337770582123724, 126351178369012309775679,
        190433684426511124726771, 287017411569705039792741, 432586255904552182187404,
        651984378836446132210961, 982656347594498630045076, 1481037780676628137821348,
        2232187186457484931816978, 3364302856007225482112844, 5070602400912917605986813,
        7642299105811722681521447, 11518303153127407083245881, 17360130203023918337486909,
        26164801938219102308432593, 39435007252824980410641450, 59435565409680611659123364,
        89579961604174893343098481, 135012924764714055364082682, 203488475849857864613718491,
        306693302703121274767419218, 462241321185924617256504138, 696679833333493222178322498,
        1050020342033331237778405332, 1582567294087325093557760485, 2385210209799319886072487455,
        3594935751665415292669719583, 5418207169123895552405681765, 8166201277434633584932681889,
        12307916848140400881647378091, 18550218393383309158511624950,
        27958476376464006706614587510, 42138393452667528078683185791,
        63510048933374115799886599425, 95720932504232359019722639774,
        144268459454216517883487007506, 217438211776433283201253447228,
        327718034277181176182168851707, 493929328764558867530549247810,
        744439293223219757846742718015, 1122002337218674387892305658544,
        1691056955461770122670596326020, 2548723413272436758960507206463,
        3841379213386261542369340348594, 5789641270682179570261235900158,
        8726018490019818012192988236343, 13151660893697494125244610963346,
        19821890643555021583320711973726, 29875112494220573409425395406158,
        45027104759683101196236832376344, 67863850334678648396671314245880,
        102282885093944743143177383966713, 154158488378533086901375256954732,
        232344243294729110637035905678198, 350184073287253653223863439660293,
        527789642838265693659588195096231, 795472805123386129556886385385322,
        1198918910738785893394183247476034, 1806983903496393110963446723672717,
        2723445929702624642583566171267444, 4104717102162387656380694066355776,
        6186538276757405577709406591960606, 9324212825683356636756091807011078,
        14053246085176943186283080388298987, 21180739781759148298845028826390949,
        31923139677728486568336787947148292, 48113845757238565151177363728606993,
        72516117678938040739904867691577693, 109294678911308440877555175875675991,
        164726507991139060082290519297536259, 248272127291525738406195999257237410,
        374190225614297934692063330113840524, 563971181432165163994545269873072551,
        850004814967673644590844780434325695, 1281108342510458840496949028612240182,
        1930857986154246644033076467876119936, 2910146190594500030036531230397876991,
        4386107580858154952527049041084913629, 6610643744646867449178947298550857838,
        9963415149540961985301939187054475286, 15016637603938103459208675058073228812,
        22632742041106056635963243504193607033, 34111565172546542745131534124315589371,
        51412191965407547682377430391399302828, 77487311687919879119692832479114365116,
        116787151900872069087381731056001797023,
    ];
    const SCALED_0: [i128; 151] = [
        205033, 309021, 465750, 701968, 1057991, 1594581, 2403317, 3622226, 5459338, 8228192,
        12401349, 18691037, 28170714, 42458274, 63992165, 96447568, 145363628, 219088825,
        330205802, 497678838, 750090469, 1130519664, 1703894081, 2568071244, 3870539833,
        5833591507, 8792259308, 13251497581, 19972362277, 30101899992, 45368913829, 68379017358,
        103059333368, 155328733938, 234108011359, 352842385262, 531796191482, 801511386062,
        1208020125505, 1820701051750, 2744120110043, 4135876766113, 6233501427504, 9394994638302,
        14159926850951, 21341526641807, 32165474018444, 48479086599319, 73066600358438,
        110124353724226, 165976974425425, 250156800245839, 377030757687858, 568252356659857,
        856457280869921, 1290833296168589, 1945515085047095, 2932236737550472, 4419401265785540,
        6660821664961145, 10039038603666093, 15130607434403705, 22804496304659231,
        34370387286892182, 51802187286520157, 78074886771520704, 117672238637681842,
        177351858902121077, 267298229529472041, 402860160824811139, 607168734214061260,
        915081367737455441, 1379122499940607668, 2078428799634299205, 3132211984333291902,
        4720006086492564946, 7112084744964094160, 10715081032796653069, 16140235872991934450,
        24305108412641811675, 36584266801162902735, 55030530828535277641, 82695220778983577500,
        124081321753426518126, 185761089685043921972, 277163833472548072937, 411456474439960622891,
        606233293227003076360, 883296873324644936299, 1266049105709500516602,
        1772056404528722952009, 2398263897772395873921, 3100208916212419317260,
        3778895043473898854251, 4305503862538864541817, 4600651779651970212619,
        4703332459514176826258, 4721204959346375318599, 4722349321310789313637,
        4722366452966893150287, 4722366482867567237820, 4722366482869645212572,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE,
    ];
    const READOUT_0: [i64; 151] = [
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 2, 3, 5, 7, 10, 16,
        24, 36, 54, 81, 122, 184, 277, 418, 630, 950, 1431, 2157, 3251, 4900, 7384, 11128, 16769,
        25267, 38068, 57342, 86349, 129973, 195508, 293792, 440825, 659956, 984684, 1461787,
        2153773, 3138101, 4497910, 6295609, 8520345, 11014155, 13425332, 15296222, 16344799,
        16709594, 16773089, 16777155, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q,
    ];
    const SCALED_1: [i128; 151] = [
        205033194, 309021468, 465750280, 701968459, 1057991240, 1594580855, 2403316781, 3622225573,
        5459337781, 8228192420, 12401348518, 18691036528, 28170714335, 42458273781, 63992165446,
        96447567784, 145363627978, 219088825403, 330205802401, 497678837514, 750090469354,
        1130519664086, 1703894080882, 2568071242814, 3870539831003, 5833591503450, 8792259300097,
        13251497562375, 19972362234772, 30101899895871, 45368913611561, 68379016863585,
        103059332244219, 155328731386022, 234108005562240, 352842372093228, 531796161569029,
        801511318110990, 1208019971148442, 1820700701116733, 2744119313550236, 4135874956811932,
        6233497317523242, 9394985302135866, 14159905643064030, 21341478466319765,
        32165364583824497, 48478838009590904, 73066035666781005, 110123070982620943,
        165974060580638596, 250150181239790166, 377015722189356257, 568218202712008988,
        856379698862218780, 1290657067470624121, 1945114785138300475, 2931327485765457740,
        4417336040278391030, 6656131072936793259, 10028386068545558826, 15106417997896148289,
        22749577715042850205, 34245736860388747612, 51519381290270875939, 77433657716233785206,
        116219688201164163774, 174066080357463347922, 259881224450410016421, 386170547831963428023,
        569790748402037428459, 831953748159248633388, 1196145175763600544117,
        1681663459686615022639, 2290112728784146452650, 2985104940144810583365,
        3676200224533599752122, 4235261065014131874525, 4568454127450942498546,
        4695254711785041882235, 4720386909311752957031, 4722328153281952593331,
        4722366382481564300702, 4722366482856751670588, 4722366482869645196097,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
    ];
    const READOUT_1: [i64; 151] = [
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 1, 1, 1, 2, 3, 4, 6, 10, 15, 22, 33, 50, 76, 114, 172, 260, 391, 590, 889, 1339,
        2019, 3042, 4585, 6910, 10414, 15694, 23647, 35628, 53669, 80823, 121665, 183034, 275100,
        412895, 618407, 923284, 1371953, 2024303, 2955693, 4249561, 5974469, 8136115, 10605223,
        13060487, 15046670, 16230409, 16680896, 16770183, 16777080, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q,
    ];
    const SCALED_2: [i128; 151] = [
        17714867968035, 26699454778514, 40240824058712, 60650074437141, 91410442287045,
        137771783841125, 207646565322474, 312960279139257, 471686760688447, 710915771561368,
        1071476390442715, 1614905279884236, 2433949091324803, 3668393429879543, 5528919857974070,
        8333062504360650, 12559400756203646, 18929236576973016, 28529695148491817,
        42999255798532794, 64807371861468103, 97675888826655538, 147214153954056949,
        221876142950690034, 334402801019642705, 503995409795426500, 759590107853823224,
        1144790609159961470, 1725296858950989391, 2600088105096118340, 3918247728489403826,
        5904253052739176239, 8895936836215439914, 13401351071921112750, 20183675767765826345,
        30387392539306991432, 45724388030509298428, 68745298186881487041, 103227973199167813454,
        154717339860928030573, 231238603411282838367, 344154528448983455671, 508997943362292194129,
        745794826091669265603, 1077785958845614612600, 1526534803728902688189,
        2100691619735493003441, 2777212860692033713790, 3481896939941080321984,
        4092668787563267950049, 4495725948964353700851, 4673786164037785073761,
        4717598403313622751304, 4722222293851989689663, 4722365743418872575948,
        4722366482608165689208, 4722366482869643571381, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
        ONE, ONE, ONE,
    ];
    const READOUT_2: [i64; 151] = [
        0, 0, 0, 0, 0, 0, 1, 1, 2, 3, 4, 6, 9, 13, 20, 30, 45, 67, 101, 153, 230, 347, 523, 788,
        1188, 1791, 2699, 4067, 6129, 9237, 13920, 20976, 31605, 47611, 71707, 107958, 162446,
        244232, 366739, 549666, 821525, 1222683, 1808324, 2649595, 3829065, 5423341, 7463156,
        9866642, 12370183, 14540080, 15972027, 16604624, 16760276, 16776704, 16777213, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q, Q, Q, Q, Q,
        Q, Q, Q, Q, Q,
    ];

    fn kernel(rates_q102: Vec<u128>) -> AnchoredTraceConfig {
        let base = definition();
        checked(AnchoredTraceConfig::new(
            base.native.model_digest,
            base.native.normalization_digest,
            base.runtime.weights_digest,
            base.native.generation,
            rates_q102,
        ))
    }

    fn tick(sequence: u64, time: u64, drive: Vec<i64>) -> CellKernelTickV1 {
        CellKernelTickV1 {
            scope_digest: d("exponential-test"),
            objective_digest: d("temporal"),
            body_digest: d("body"),
            ndu_digest: d("observation"),
            input_digest: Digest32::of_bytes(&sequence.to_be_bytes()),
            sequence,
            monotonic_micros: time,
            prediction_q24: vec![0; drive.len()],
            drive_q24: drive,
        }
    }

    fn cold(config: &AnchoredTraceConfig, state: &AnchoredCheckpoint) -> AnchoredCheckpoint {
        let restored = checked(config.restore(state.encoded(), state.digest()));
        assert_eq!(&restored, state);
        assert_eq!(restored.encoded(), state.encoded());
        assert_eq!(restored.bounded_encoded_bytes(), 317 + 26 * config.rates_q102.len());
        restored
    }

    #[test]
    fn spectrum_151_exact() {
        let cfg = kernel(RATES.to_vec());
        let mut reordered = cfg.clone();
        reordered.rates_q102.swap(0, 1);
        assert_ne!(checked(cfg.digest()), checked(reordered.digest()));
        let (initial, _) = checked(cfg.step(&tick(1, 1, vec![0; 151]), None));
        let first = cold(&cfg, &initial);
        assert_eq!(first.bounded_encoded_bytes(), 4_243);
        for (dt, internal, projected) in [
            (1_000_u64, &SCALED_0, &READOUT_0),
            (1_000_000, &SCALED_1, &READOUT_1),
            (86_400_000_000, &SCALED_2, &READOUT_2),
        ] {
            // Each interval starts again at zero, independently of other rows.
            let frame = tick(2, 1 + dt, vec![Q; 151]);
            let (state, signal) = checked(cfg.step(&frame, Some(&first)));
            let recovered = cold(&cfg, &state);
            assert_eq!(recovered.monotonic_micros(), 1 + dt);
            assert_eq!(checked(cfg.scaled(&recovered)).as_slice(), internal.as_slice());
            assert_eq!(checked(cfg.trace_q24(&recovered)).as_slice(), projected.as_slice());
            assert_eq!(signal.activation_q24.as_slice(), projected.as_slice());
            assert_eq!(signal.prediction_error_q24, projected.iter().sum::<i64>() / 151);
            assert_eq!(signal.projection_count, 0);
            let next = tick(3, 2 + dt, vec![-Q; 151]);
            assert_eq!(
                checked(cfg.step(&next, Some(&recovered))),
                checked(cfg.step(&next, Some(&state)))
            );
        }
    }

    #[test]
    fn arbitrary_partitions() {
        let cfg = kernel(vec![RATES[0], (1_u128 << 102) / 731, 0]);
        let (start, _) = checked(cfg.step(&tick(1, 1, vec![0, H, -H]), None));
        let drive = vec![Q, -H, H];
        let (direct, signal) = checked(cfg.step(&tick(2, 1001, drive.clone()), Some(&start)));
        let target = checked(cfg.scaled(&direct));
        assert_eq!(target[0], 205_033);
        let mut histories = Vec::new();
        // Enumerate all subsets of seven cuts, including differences in
        // prediction only. The final prediction is the same in every run.
        for mask in 0_u32..128 {
            let mut prior = start.clone();
            for (i, time) in [2, 3, 7, 17, 39, 202, 955].into_iter().enumerate() {
                if mask & (1 << i) == 0 {
                    continue;
                }
                let mut event = tick(prior.sequence() + 1, time, drive.clone());
                event.prediction_q24[i % 3] = H;
                let (next, _) = checked(cfg.step(&event, Some(&prior)));
                assert_eq!(&next.encoded()[69..101], prior.digest().as_array());
                prior = cold(&cfg, &next);
            }
            let last = tick(prior.sequence() + 1, 1001, drive.clone());
            let (end, got) = checked(cfg.step(&last, Some(&prior)));
            assert_eq!(end.sequence(), 2 + u64::from(mask.count_ones()));
            assert_eq!(&end.encoded()[69..101], prior.digest().as_array());
            assert_eq!(checked(cfg.scaled(&end)), target);
            assert_eq!(got, signal);
            assert!(!histories.contains(&end.digest()));
            histories.push(end.digest());
        }
        assert_eq!(histories[0], direct.digest());
        assert_eq!(histories.len(), 128);
    }

    #[test]
    fn coordinate_changes_and_full_width() {
        let unit = 1_u128 << 102;
        let mut rates = vec![0, 1, RATES[0], unit / 7, unit, 64 * unit + 1];
        rates.resize(256, u128::MAX);
        let cfg = kernel(rates);
        let seq = [
            (1, [-H, 0, 0, 0, Q, H]),
            (2, [H, Q, Q, -Q, -Q, -H]),
            (3, [-H, -Q, Q, Q, -Q, H]),
            (1001, [H, -Q, Q, -Q, Q, H]),
        ];
        let top = 8 * ONE;
        let expected = [
            [-top, 0, 0, 0, ONE, top],
            [-top, 0, 205, -628651344348955106187, -1247843397419975953034, -top],
            [-top, 0, 410, 83687387284604692255, -3444160871857145348242, top],
            [-top, 0, 205033, -ONE, ONE, top],
        ];
        let mut previous = None;
        for (i, (time, head)) in seq.into_iter().enumerate() {
            let mut drive = head.to_vec();
            drive.resize(256, if i % 2 == 0 { -H } else { H });
            let frame = tick(i as u64 + 1, time, drive);
            let (state, _) = checked(cfg.step(&frame, previous.as_ref()));
            assert_eq!(state.bounded_encoded_bytes(), 6_973);
            let actual = checked(cfg.scaled(&state));
            assert_eq!(&actual[..6], &expected[i]);
            assert!(actual[6..].iter().all(|&x| x == i128::from(frame.drive_q24[6]) * SCALE));
            if i == 3 {
                for (k, t) in [3, 2, 1, 3, 3, 2].into_iter().enumerate() {
                    assert_eq!(state.run(k).since, t);
                }
            }
            previous = Some(cold(&cfg, &state));
        }
        let last = tick(5, u64::MAX, vec![Q; 256]);
        let (end, _) = checked(cfg.step(&last, previous.as_ref()));
        assert_eq!(cold(&cfg, &end).monotonic_micros(), u64::MAX);
    }

    struct Encoder(Cell<usize>, AnchoredTraceConfig);

    impl CellInputEncoderV1<AnchoredTraceConfig> for Encoder {
        fn encode(
            &self,
            request: &CellEncodingRequestV1<'_, AnchoredTraceConfig>,
        ) -> Result<CellEncodedInputV1, CellExecutionError> {
            self.0.set(self.0.get() + 1);
            let prior = match request.checkpoint {
                Some(p) => self.1.trace_q24(p)?[100],
                None => 0,
            };
            Ok(CellEncodedInputV1 {
                encoder_digest: request.encoder_digest,
                feature_vector_q24: vec![Q, prior],
                consumed_bytes: request.observation.len(),
                truncated_bytes: 0,
            })
        }
    }

    struct Control(usize);

    impl NeuronInferenceControlPort for Control {
        fn execute_feature(
            &mut self,
            request: &NeuronFeatureRequestV1,
        ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
            assert_eq!(request.weights_digest, d("weights"));
            assert_eq!(request.expected_output_width, 256);
            let prior = [0, Q, 20_931_661][self.0];
            assert_eq!(request.feature_vector_q24, vec![Q, prior]);
            self.0 += 1;
            let mut drive = vec![0; 256];
            drive[..32].fill(Q);
            // A later drive consumes the reopened checkpoint through the encoder.
            drive[1] = Q / 2;
            drive[4] = 0;
            drive[100] = Q + request.feature_vector_q24[1];
            // Coordinate 101 starts a single run held across two commits.
            drive[101] = if prior == 0 { 0 } else { Q };
            drive[31] = H;
            drive[32] = -H;
            build_neuron_feature_receipt_v1(
                request,
                NeuronModelRuntimeTupleV1 {
                    model_id: request.model_id.clone(),
                    model_manifest_digest: d("manifest"),
                    weights_digest: request.weights_digest,
                    tokenizer_digest: d("tokenizer"),
                    preprocessor_digest: d("preprocessor"),
                    quantization_digest: d("quantization"),
                    runtime_digest: d("runtime"),
                    device_digest: d("device"),
                },
                NeuronFeatureObservationV1 {
                    encoder_digest: request.encoder_digest,
                    head_digest: request.head_digest,
                    prediction_q24: drive.clone(),
                    drive_q24: drive,
                    queue_age_micros: 3,
                    latency_micros: 20,
                    observed_memory_bytes: 4096,
                    transient_allocation_bytes: 4096,
                    status: NeuronFeatureTerminalStatusV1::Succeeded,
                },
            )
            .map_err(|_| NeuronModelError::Rejected)
        }
    }

    #[test]
    fn owner_reopens_and_replays() {
        let mut rates = RATES.to_vec();
        rates.resize(256, 0);
        let native = kernel(rates);
        let base = definition();
        let mut runtime = base.runtime;
        runtime.native_config_digest = checked(native.digest());
        runtime.state_width = 256;
        assert_eq!(runtime.resource_envelope.checkpoint_bytes, 8192);
        let spec = CellDefinitionV1 {
            cell_id: base.cell_id,
            bundle_digest: d("anchored-trace-test-bundle"),
            state_schema_digest: d("hte5-test-schema"),
            runtime,
            native,
            candidates: base.candidates,
            max_input_bytes: base.max_input_bytes,
            max_queue_age_micros: base.max_queue_age_micros,
            max_resident_bytes: base.max_resident_bytes,
        };
        let dir = std::env::temp_dir().join(format!("hepta-hte5-{}", std::process::id()));
        checked(fs::create_dir(&dir));
        let file = |name: &str| {
            checked(OpenOptions::new().read(true).write(true)
                .create(true).truncate(false).open(dir.join(name)))
        };
        let open = || {
            let witness = checked(FileAnchorWitnessStore::open(
                file("witness"),
                JournalScope {
                    scope_digest: d("hte5-owner-journal"),
                    objective_digest: d("hte5-journal-owner"),
                },
                checked(Generation::new(1)),
                64,
            ));
            checked(CellOwnerJournalV1::open(
                file("journal"),
                witness,
                vec![CellJournalPartitionV1 {
                    scope: scope("run1"),
                    definition: spec.clone(),
                    source_frontier: d("frontier"),
                    writer_epoch: 1,
                }],
                64,
            ))
        };
        let encoder = Encoder(Cell::new(0), spec.native.clone());
        let mut control = Control(0);
        let mut journal = open();
        for index in 1_u64..=3 {
            let mut frame = input("run1");
            let now = index * 10;
            let j = (index - 1) as usize;
            frame.operation_id = id(["first", "second", "third"][j]);
            frame.monotonic_micros = now;
            let prepared = checked(prepare_cell_step(&spec, &journal, &encoder, frame.clone(), now));
            let inferred = checked(infer_cell(prepared, &mut journal, &mut control, now + 1));
            let receipt = checked(commit_cell_step(
                &mut journal, checked(decide_cell(inferred, now + 2)), now + 3,
            ));
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(receipt.selected_candidate, id("a"));
            assert_eq!(receipt.cost.checkpoint_bytes, 6_973);
            assert_eq!(receipt.representation.drive_q24[100], [Q, 2 * Q, 37_708_877][j]);
            let snapshot = checked(journal.snapshot(&frame.scope));
            drop(journal);
            journal = open();
            let restored = checked(journal.snapshot(&frame.scope));
            assert_eq!(restored, snapshot);
            let state = checked(restored.checkpoint.ok_or("missing trace"));
            assert_eq!(state.digest(), receipt.checkpoint_after);
            assert_eq!(state.sequence(), index);
            assert_eq!(checked(spec.native.trace_q24(&state))[100], [Q, 20_931_661, 25_086_106][j]);
            assert_eq!(checked(spec.native.scaled(&state))[100], [
                i128::from(Q) * SCALE,
                5_891_738_786_960_918_495_882,
                7_061_111_092_421_412_054_618,
            ][j]);
            assert_eq!(checked(spec.native.scaled(&state))[101], [
                0_i128,
                1_646_800_985_260_620_946_745,
                2_719_323_482_205_490_428_693,
            ][j]);
            assert_eq!(state.run(101).since, 10);
            assert_eq!(state.run(100).since, [10, 10, 20][j]);
            assert_eq!(cold(&spec.native, &state), state);
            let replay = checked(enter_cell_step(&spec, &journal, &encoder, frame, now + 4));
            let CellStepEntryV1::Replayed(saved) = replay else {
                panic!("committed operation prepared again")
            };
            assert_eq!(*saved, receipt);
            assert_eq!(control.0, index as usize);
            assert_eq!(encoder.0.get(), index as usize);
        }
        drop(journal);
        checked(fs::remove_file(dir.join("journal")));
        checked(fs::remove_file(dir.join("witness")));
        checked(fs::remove_dir(&dir));
    }
}
