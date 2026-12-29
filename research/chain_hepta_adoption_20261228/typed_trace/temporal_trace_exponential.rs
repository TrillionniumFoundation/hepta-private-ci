//! Experimental, explicit HTE3 exponential trace for the existing typed owner.
//!
//! Inputs and readouts use signed Q24. The state keeps 48 more fractional
//! bits. Each unsigned Q102 rate is in inverse microseconds. Over a positive
//! interval the new drive is held constant. The Q62 retention coefficient
//! is a fixed integer approximation to exp(-rate * dt). Very slow steps
//! can retain one exactly. Above 64 the coefficient is defined as zero.
//! No equivalence to real arithmetic, or to another trace format, is assumed.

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
use crate::coefficient;

const H: i64 = 8 << 24;
const SCALE: i128 = 1 << 48;
const MAGIC: &[u8; 5] = b"HTE3\x01";
const HEADER: usize = 5 + 8 * 32 + 3 * 8;
const ROW: usize = 16 + 4 + 4 + 16;
const MAX_WIDTH: usize = (8192 - HEADER - 32) / ROW;

// Use floor and a nonnegative remainder, including for negative states.
fn project(value: i128) -> i64 {
    let q = value.div_euclid(SCALE);
    let rem = value.rem_euclid(SCALE);
    let bump = 2 * rem > SCALE || (2 * rem == SCALE && q % 2 != 0);
    (q + i128::from(bump)) as i64
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExponentialTraceConfig {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub weights_digest: Digest32,
    pub generation: Generation,
    pub rates_q102: Vec<u128>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExponentialCheckpoint {
    // HTE3 | format | config, weights, predecessor, scope, objective, body,
    // NDU, input | sequence,time,width | rows | digest of preceding bytes.
    // A row holds a u128 rate, two i32 Q24 channels and an i128 trace.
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

impl ExponentialCheckpoint {
    pub fn encoded(&self) -> &[u8] {
        &self.wire
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.time
    }

    fn rows(&self) -> impl Iterator<Item = &[u8]> {
        self.wire[HEADER..self.wire.len() - 32].chunks_exact(ROW)
    }

    pub fn scaled(&self) -> Vec<i128> {
        self.rows().map(|row| i128::from_be_bytes(read(row, 24))).collect()
    }

    pub fn trace_q24(&self) -> Vec<i64> {
        self.rows()
            .map(|row| project(i128::from_be_bytes(read(row, 24))))
            .collect()
    }
}

impl sealed::Checkpoint for ExponentialCheckpoint {}

impl CellCheckpointV1 for ExponentialCheckpoint {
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

impl ExponentialTraceConfig {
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
        let mut bytes = b"hepta.cell.exponential-trace.hte3.q102.q62.q48.config.v1".to_vec();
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
    ) -> Result<ExponentialCheckpoint, CellExecutionError> {
        if bytes.len() != self.encoded_len()? {
            return Err(StateTransitionRejected);
        }
        self.decode(bytes.into(), expected)
    }

    fn decode(
        &self,
        wire: Box<[u8]>,
        expected: Digest32,
    ) -> Result<ExponentialCheckpoint, CellExecutionError> {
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
        let sequence = u64::from_be_bytes(read(&wire, 261));
        let time = u64::from_be_bytes(read(&wire, 269));
        let width = u64::from_be_bytes(read(&wire, 277));
        if sequence == 0 || sequence > time
            || width != self.rates_q102.len() as u64
            || (sequence == 1) != Digest32::from_array(read(&wire, 69)).is_zero()
            || [101, 133, 165, 197, 229].iter()
                .any(|&i| Digest32::from_array(read(&wire, i)).is_zero())
        {
            return Err(StateTransitionRejected);
        }
        let state = ExponentialCheckpoint { wire, digest: expected, sequence, time };
        for (row, &rate) in state.rows().zip(&self.rates_q102) {
            let drive = i64::from(i32::from_be_bytes(read(row, 16)));
            let prediction = i64::from(i32::from_be_bytes(read(row, 20)));
            let x = i128::from_be_bytes(read(row, 24));
            let limit = i128::from(H) * SCALE;
            if u128::from_be_bytes(read(row, 0)) != rate
                || !(-H..=H).contains(&drive)
                || !(-H..=H).contains(&prediction)
                || !(-limit..=limit).contains(&x)
                || (sequence == 1 && x != i128::from(drive) * SCALE)
            {
                return Err(StateTransitionRejected);
            }
        }
        Ok(state)
    }
}

impl sealed::Kernel for ExponentialTraceConfig {}

impl CellKernelV1 for ExponentialTraceConfig {
    type Checkpoint = ExponentialCheckpoint;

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
            let scaled = if let Some(prior) = previous {
                let prior_x = i128::from_be_bytes(read(prior.encoded(), HEADER + ROW * i + 24));
                let d = i128::from(drive) * SCALE;
                let dt = NonZeroU64::new(input.monotonic_micros - prior.time)
                    .ok_or(StateTransitionRejected)?;
                let y = coefficient::next(prior_x, drive, rate, dt)
                    .ok_or(StateTransitionRejected)?;
                if !(prior_x.min(d)..=prior_x.max(d)).contains(&y) {
                    return Err(StateTransitionRejected);
                }
                y
            } else {
                i128::from(drive) * SCALE
            };
            bytes.extend_from_slice(&rate.to_be_bytes());
            bytes.extend_from_slice(&(drive as i32).to_be_bytes());
            bytes.extend_from_slice(&(input.prediction_q24[i] as i32).to_be_bytes());
            bytes.extend_from_slice(&scaled.to_be_bytes());
        }
        let digest = Digest32::of_bytes(&bytes);
        bytes.extend_from_slice(digest.as_array());
        let state = self.decode(bytes.into_boxed_slice(), digest)?;
        let activation_q24 = state.trace_q24();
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
        262144, 262144, 524288, 786432, 1048576, 1572864, 2359296, 3670016, 5505024, 8126464,
        12320768, 18612224, 28049408, 42467328, 63963136, 96468992, 145489920, 219152384,
        330301440, 497549312, 749993984, 1130627072, 1703936000, 2567962624, 3870556160,
        5833490432, 8792309760, 13251379200, 19972489216, 30101995520, 45368999936, 68378951680,
        103059292160, 155328708608, 234107961344, 352842416128, 531796066304, 801511309312,
        1208020107264, 1820700966912, 2744119984128, 4135876819968, 6233501462528, 9394994537472,
        14159926767616, 21341526777856, 32165473973248, 48479086602240, 73066600445952,
        110124353756160, 165976974577664, 250156800240640, 377030757839872, 568252356667392,
        856457281040384, 1290833296049152, 1945515085044736, 2932236737534976, 4419401265705984,
        6660821665042432, 10039038603782144, 15130607434575872, 22804496304887808,
        34370387286801408, 51802187286514688, 78074886771544064, 117672238637550592,
        177351858902010880, 267298229529519104, 402860160824866816, 607168734213825536,
        915081367737409536, 1379122499940633600, 2078428799634371584, 3132211984333069312,
        4720006086492660736, 7112084744963940352, 10715081032796668928, 16140235872992016384,
        24305108412641831936, 36584266801162842112, 55030530828535138304, 82695220778983706624,
        124081321753426706432, 185761089685043790848, 277163833472548304896, 411456474439960583168,
        606233293227003280384, 883296873324644805632, 1266049105709500593152,
        1772056404528722874368, 2398263897772395924480, 3100208916212419282944,
        3778895043473898868736, 4305503862538864549888, 4600651779651970208768,
        4703332459514176826368, 4721204959346375318528, 4722349321310789313536,
        4722366452966893150208, 4722366482867567238144, 4722366482869645212672,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696,
    ];
    const READOUT_0: [i64; 151] = [
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 2, 3, 5, 7, 10, 16,
        24, 36, 54, 81, 122, 184, 277, 418, 630, 950, 1431, 2157, 3251, 4900, 7384, 11128, 16769,
        25267, 38068, 57342, 86349, 129973, 195508, 293792, 440825, 659956, 984684, 1461787,
        2153773, 3138101, 4497910, 6295609, 8520345, 11014155, 13425332, 15296222, 16344799,
        16709594, 16773089, 16777155, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216,
    ];
    const SCALED_1: [i128; 151] = [
        204996608, 309067776, 465829888, 702021632, 1058013184, 1594621952, 2403336192, 3622305792,
        5459410944, 8228175872, 12401246208, 18691129344, 28170780672, 42458152960, 63992233984,
        96447496192, 145363566592, 219088945152, 330205757440, 497678811136, 750090452992,
        1130519592960, 1703894056960, 2568071151616, 3870539906048, 5833591617536, 8792259422208,
        13251497671680, 19972362302464, 30101900006400, 45368913743872, 68379016996864,
        103059332195328, 155328731530240, 234108005633024, 352842372098048, 531796161754112,
        801511318124544, 1208019971142656, 1820700701252608, 2744119313395712, 4135874956904448,
        6233497317452800, 9394985302166528, 14159905643159552, 21341478466281472,
        32165364583967744, 48478838009672704, 73066035666767872, 110123070982606848,
        165974060580562944, 250150181239983104, 377015722189222912, 568218202712143872,
        856379698862148608, 1290657067470396416, 1945114785138350080, 2931327485765489664,
        4417336040278269952, 6656131072936940544, 10028386068545432576, 15106417997896094720,
        22749577715042769920, 34245736860388885504, 51519381290270901248, 77433657716233728000,
        116219688201164099584, 174066080357463360512, 259881224450409990144, 386170547831963468800,
        569790748402037386240, 831953748159248693248, 1196145175763600421888,
        1681663459686614960128, 2290112728784146494464, 2985104940144810576896,
        3676200224533599771648, 4235261065014131855360, 4568454127450942495744,
        4695254711785041881088, 4720386909311752956928, 4722328153281952592896,
        4722366382481564300288, 4722366482856751670272, 4722366482869645196288,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
    ];
    const READOUT_1: [i64; 151] = [
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 1, 1, 1, 2, 3, 4, 6, 10, 15, 22, 33, 50, 76, 114, 172, 260, 391, 590, 889, 1339,
        2019, 3042, 4585, 6910, 10414, 15694, 23647, 35628, 53669, 80823, 121665, 183034, 275100,
        412895, 618407, 923284, 1371953, 2024303, 2955693, 4249561, 5974469, 8136115, 10605223,
        13060487, 15046670, 16230409, 16680896, 16770183, 16777080, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216,
    ];
    const SCALED_2: [i128; 151] = [
        17714868097024, 26699454669824, 40240824031232, 60650074548224, 91410442407936,
        137771783934976, 207646565233664, 312960279326720, 471686760708096, 710915771468800,
        1071476390505472, 1614905279983616, 2433949091353600, 3668393429869568, 5528919858158592,
        8333062504221696, 12559400756177920, 18929236577099776, 28529695148726272,
        42999255798509568, 64807371861240832, 97675888826609664, 147214153954226176,
        221876142950661120, 334402801019471872, 503995409795434496, 759590107853647872,
        1144790609160083456, 1725296858950897664, 2600088105096141824, 3918247728489461760,
        5904253052739250176, 8895936836215562240, 13401351071921264640, 20183675767765821440,
        30387392539307182080, 45724388030509364224, 68745298186881495040, 103227973199167915008,
        154717339860928168960, 231238603411282879488, 344154528448983608320, 508997943362292294656,
        745794826091669336064, 1077785958845614619648, 1526534803728902611968,
        2100691619735492975616, 2777212860692033762304, 3481896939941080330240,
        4092668787563267937280, 4495725948964353698816, 4673786164037785074688,
        4717598403313622751232, 4722222293851989689344, 4722365743418872576000,
        4722366482608165689344, 4722366482869643571200, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
        4722366482869645213696, 4722366482869645213696, 4722366482869645213696,
    ];
    const READOUT_2: [i64; 151] = [
        0, 0, 0, 0, 0, 0, 1, 1, 2, 3, 4, 6, 9, 13, 20, 30, 45, 67, 101, 153, 230, 347, 523, 788,
        1188, 1791, 2699, 4067, 6129, 9237, 13920, 20976, 31605, 47611, 71707, 107958, 162446,
        244232, 366739, 549666, 821525, 1222683, 1808324, 2649595, 3829065, 5423341, 7463156,
        9866642, 12370183, 14540080, 15972027, 16604624, 16760276, 16776704, 16777213, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216, 16777216,
        16777216, 16777216, 16777216, 16777216, 16777216,
    ];

    fn kernel(rates_q102: Vec<u128>) -> ExponentialTraceConfig {
        let base = definition();
        checked(ExponentialTraceConfig::new(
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

    fn cold(config: &ExponentialTraceConfig, state: &ExponentialCheckpoint) -> ExponentialCheckpoint {
        let restored = checked(config.restore(state.encoded(), state.digest()));
        assert_eq!(&restored, state);
        assert_eq!(restored.encoded(), state.encoded());
        assert_eq!(restored.bounded_encoded_bytes(), 317 + 40 * config.rates_q102.len());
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
        assert_eq!(first.bounded_encoded_bytes(), 6_357);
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
            assert_eq!(recovered.scaled().as_slice(), internal.as_slice());
            assert_eq!(recovered.trace_q24().as_slice(), projected.as_slice());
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
    fn signed_resume_and_advance() {
        let unit = 1_u128 << 102;
        let cfg = kernel(vec![unit, unit, unit, unit, 0, u128::MAX, 1]);
        let drive = vec![-H, H, 3, -3, -H, H, -Q];
        let initial = tick(1, 1, drive.clone());
        let (start, s) = checked(cfg.step(&initial, None));
        assert_eq!(s.activation_q24, drive);
        let first = cold(&cfg, &start);
        let frame = tick(2, 2, vec![H, -H, -4, 4, H, -H, Q]);
        let (state, output) = checked(cfg.step(&frame, Some(&first)));
        let expected = vec![
            9_982_747_179_359_807_520_768_i128,
            -9_982_747_179_359_807_520_768,
            -401_057_906_890_198,
            401_057_906_890_198,
            -i128::from(H) * SCALE,
            -i128::from(H) * SCALE,
            -i128::from(Q) * SCALE,
        ];
        assert_eq!(state.scaled(), expected);
        assert_eq!(output.activation_q24, vec![35_465_842, -35_465_842, -1, 1, -H, -H, -Q]);
        let restored = cold(&cfg, &state);
        let final_tick = tick(3, u64::MAX, vec![Q; 7]);
        let resumed = checked(cfg.step(&final_tick, Some(&restored)));
        assert_eq!(resumed, checked(cfg.step(&final_tick, Some(&state))));
        assert_eq!(resumed.0.trace_q24()[..6], [Q, Q, Q, Q, -H, Q]);
        assert_eq!(project(-3 * SCALE / 2), -2);
        assert_eq!(project(-5 * SCALE / 2), -2);
        assert_eq!(project(3 * SCALE / 2), 2);
        assert_eq!(project(5 * SCALE / 2), 2);
        let widest = kernel(vec![unit; MAX_WIDTH]);
        let (wide, _) = checked(widest.step(&tick(1, 1, vec![H; MAX_WIDTH]), None));
        assert_eq!(cold(&widest, &wide).bounded_encoded_bytes(), 8_157);
    }

    struct Encoder(Cell<usize>);

    impl CellInputEncoderV1<ExponentialTraceConfig> for Encoder {
        fn encode(
            &self,
            request: &CellEncodingRequestV1<'_, ExponentialTraceConfig>,
        ) -> Result<CellEncodedInputV1, CellExecutionError> {
            self.0.set(self.0.get() + 1);
            let prior = request.checkpoint.map_or(0, |p| p.trace_q24()[100]);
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
            assert_eq!(request.expected_output_width, 151);
            let prior = [0, Q, 20_931_661][self.0];
            assert_eq!(request.feature_vector_q24, vec![Q, prior]);
            self.0 += 1;
            let mut drive = vec![0; 151];
            drive[..32].fill(Q);
            // A later drive consumes the reopened checkpoint through the encoder.
            drive[1] = Q / 2;
            drive[4] = 0;
            drive[100] = Q + request.feature_vector_q24[1];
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
        let native = kernel(RATES.to_vec());
        let base = definition();
        let mut runtime = base.runtime;
        runtime.native_config_digest = checked(native.digest());
        runtime.state_width = 151;
        assert_eq!(runtime.resource_envelope.checkpoint_bytes, 8192);
        let spec = CellDefinitionV1 {
            cell_id: base.cell_id,
            bundle_digest: d("exponential-trace-test-bundle"),
            state_schema_digest: d("hte3-test-schema"),
            runtime,
            native,
            candidates: base.candidates,
            max_input_bytes: base.max_input_bytes,
            max_queue_age_micros: base.max_queue_age_micros,
            max_resident_bytes: base.max_resident_bytes,
        };
        let dir = std::env::temp_dir().join(format!("hepta-hte3-{}", std::process::id()));
        checked(fs::create_dir(&dir));
        let file = |name: &str| {
            checked(OpenOptions::new().read(true).write(true)
                .create(true).truncate(false).open(dir.join(name)))
        };
        let open = || {
            let witness = checked(FileAnchorWitnessStore::open(
                file("witness"),
                JournalScope {
                    scope_digest: d("hte3-owner-journal"),
                    objective_digest: d("hte3-journal-owner"),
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
        let encoder = Encoder(Cell::new(0));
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
            assert_eq!(receipt.cost.checkpoint_bytes, 6_357);
            assert_eq!(receipt.representation.drive_q24[100], [Q, 2 * Q, 37_708_877][j]);
            let snapshot = checked(journal.snapshot(&frame.scope));
            drop(journal);
            journal = open();
            let restored = checked(journal.snapshot(&frame.scope));
            assert_eq!(restored, snapshot);
            let state = checked(restored.checkpoint.ok_or("missing trace"));
            assert_eq!(state.digest(), receipt.checkpoint_after);
            assert_eq!(state.sequence(), index);
            assert_eq!(state.trace_q24()[100], [Q, 20_931_661, 25_086_106][j]);
            assert_eq!(state.scaled()[100], [
                i128::from(Q) * SCALE,
                5_891_738_786_960_918_582_272,
                7_061_111_092_421_412_206_006,
            ][j]);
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
