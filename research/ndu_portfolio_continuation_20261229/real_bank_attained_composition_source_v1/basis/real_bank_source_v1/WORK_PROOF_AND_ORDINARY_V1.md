# Work, capacity and nonnumeric ordinary plan

SOURCE_ONLY; all quantities below are algebraic source bounds, not observations of execution.
The JSON ledger is the machine-readable companion; each number names the corresponding precharged block in source.

## 1. Normal acquire Work derivation

source_pins contains 68 inherited module rows, 403114 total source bytes.
A source pass charges 13*(2*65536+256) for own files plus sum(2*original_bytes+256) for at most 68 loaded inherited modules: 2530900 units.
Only modules actually loaded are read; the maximum charges all 68. Three passes give 7592700.
The additional explicit upstream files are 4854 and 13012 bytes, each charged 2*size+256; original type loading reserves 65536.

Private read caps are [32768,4194304,4194304,32768,32768,784,8192,4].
Their read sum is 16993832; original-byte retention sum is 8495892. Three bounded JSON parses charge 98304, initial conversion65536, four input rechecks262144.
Parent files are loaded four times into distinct original model instances, with 2000000 per load. This is a fixed logical reservation, not measured dense MAC.
Each complete parameter pass charges 2*(4*68592+16384)+2*(4*285024+16384)=2894464; six passes charge17366784.
The edit operation plus edit encoding/retention charges65536+2*131072=327680.
Generation and binding blocks charge2*65536.

Fresh readonly run observation charges262144.
Create, register, setup, initialize, readout and close charge65536+262144+262144+3*1048576=3735552 outside the nested model calls.
Eight original adapter delegates charge2477056+8*65536=3001344. These precharges do not replace the owner's actual four-axis admission.
Body construction/encoding/retention is3*262144. Four original losses add9764 original units plus4*256 new wrapper units.
Entry/request/final charge98304+4096+65536=167936.

For each committed owner observation let S=4*262144+1048576+4*65536=2359296 be maximum snapshot plus nonempty output bytes.
Preclose has16 raw rows: query+validation2*262144, raw reads2*S+16*256, nine decodes2*S+9*4096, retentionS; total12361728.
Postclose has17 raw rows (one additional empty coordinator outbox), the same nine decodes, then target recheck65536, four scores10788, receipt encoding/retention2*524288; total13486884.
The raw database bytes are stored before later validation/final checkpoints; a cap or semantic failure cannot turn them into a successful bank.

Summing all JSON ledger rows gives93248532<100000000.
This upper bound assumes normal-source gates pass and includes maximum admitted byte caps, not just expected small real artifacts.
It does not guarantee completion with an already spent Work, expired deadline, unavailable private files, slow CPU/Torch/SQLite or other failure.
Reservation does not itself demonstrate physical work. CPU/wall/peak RSS and actual original neural hooks remain separate observed evidence.

## 2. Meter and inherited call accounting

Maximum Meter steps by source path are:
entry/request2 + source243 + fresh1 + private20 + upstream/types3 + loads4 + parameters24 + edit3 + identities2 + input rechecks4 + lifecycle6 + adapter8 + preclose36 + bank/score wrappers7 + postclose44 + final1 =408.
The eight score_pair calls contribute19528 Work.take entries. Thus at most19936 take entries are added.
No retry path adds a second model invocation. A failure stops the finite path, while original fail_batch/rollback handling remains covered by its enclosing original-call reservation.
MAX_STEPS1024 is a separate structural guard; it is not an assertion that all 1024 slots are normally used.
A public readonly read_sealed_bank has at most18716620 units and209 Meter steps plus9764 score units,9973 total Work.take entries.
The public acquire uses internal closed_view once; it does not recursively construct another public Meter/Work.

All candidate NN/library calls in these bounds are future planned behavior. Actual author calls remain zero.
Workbykind and original counter fields may be nonzero at entry; snapshots retain them without subtraction or resetting.
A final returned local value precedes final check; returned remains false on a later error.
The declared block units are not a bit-operation complexity model for Torch, SHA or SQLite.

## 3. Retention, bits and encoding

Normal trace originals: 8 private-file records + 1 edit + 9 preclose owner records + 1 bank + 9 postclose owner records + 1 receipt =29.
The raw-byte cap sum is8495892+131072+2*2359296+262144+524288=14131988<16777216.
Readonly recovery has10 originals and at most2883584 raw bytes; the embedded bank/edit are also present in the coordinator original and returned container.
Source-pass bytes and Python object/tensor aliases are recorded references, not claimed to fit inside the raw-original byte sum. Runtime must bound the actual process and private capture separately.
The original owner retains only current snapshots and unacknowledged outboxes. Even its unchanged broad5*4MiB+4*4MiB bound is36MiB<64MiB.
New tighter readback gates giveS=2359296. Their violation is a failure, not a change to the original owner's quota.

Four complete outputs are39040 bytes. Two common target tensors are19520 bytes; combined hex is117120 ASCII characters.
Two bias before/after records contain39040 raw bytes or78080 hex characters before metadata.
The actual canonical bank/edit/receipt caps are checked; no claim that arbitrary overlong metadata must fit is made.
Each original file is read with an O_NOFOLLOW regular-file/size gate, bounded chunks, no short/extra read, and stable identity after reading.
SQLite reading is limited to this explicit run and at most5 process/snapshot rows,12 operations/outboxes,4 batches and38 events; metadata text gates and blob length gates remain explicit.
These are successful-record bounds on a trusted original owner; they are not a quota on unrelated runs, SQLite pages, WAL or adversarial external mutations.

Output words use exact finite F32. Original integer loss uses2^149-scaled words and squared scale2^298; total/divisor stay within313bits.
Parameter sizes and storage identities come from the real original architectures, with22 tensors per model; parameter observation is not an ideal model-error bound.
SHA strings identify exact bytes only. No cryptographic-origin attestation or natural conditional-law guarantee is claimed.

## 4. Ordinary source plan

There is one standard unittest file: tests/test_real_is_bank_units.py, class RealISBankUnits, six methods.
The methods cover strict request/path admission; entry BudgetStop retention; a locally returned value followed by persistent deadline; first-error versus cleanup-secondary; rejection of a fake Prepared marker before owner I/O; canonical-body and byte-cap rejection.
They do not create an owner, load a checkpoint, instantiate a model, execute a forward or build a bank. Synthetic data in these units is explicitly not a real bank or actual-owner fixture.
There are five original Work constructions, five Meter entry attempts (four return, one budget rejection), one extra late-checkpoint step.
Expected aggregate completed logical units are393217 and attempted units491521 across those separate unit Work objects. These sums are not a shared production invocation.
No actual producer count or quality result may be inferred from six passing units.

The test module imports Torch through the real package and inherited modules. Runtime must use a compatible real Torch environment; the old Torch-free ordinary512MiB route is not automatically applicable.
The ten explicit import roots are listed by actual saved parent paths in DEPENDENCY_MAP_V1.json, including the new science_repo and exact original model directories. No current top-level canonical installation is presumed.
A later actual acquisition must separately freeze its one caller-owned Work/deadline, existing owner/fresh run ID, two original private parents, target files, actual resource profile and complete private return capture.
No new generic qualification runner is included.
