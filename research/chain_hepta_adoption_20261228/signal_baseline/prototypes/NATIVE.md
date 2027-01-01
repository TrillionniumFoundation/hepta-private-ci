# Raw windows and native decision replay

Run from the prototypes directory on a host with C++17 and Python 3.12.
A frozen member must be extracted and checked against its expected frame
digest before reading. The C++ programs operate on local files and need
no Python calls for inference.

```sh
g++ -std=c++17 -O2 -fno-fast-math -ffp-contract=off cpp/describe_fold.cpp -o describe_fold
g++ -std=c++17 -O2 -fno-fast-math -ffp-contract=off cpp/score_fold.cpp -o score_fold
./describe_fold FOLD.bin WINDOWS.f32 FEATURES.f64 NORMALIZED.f32
./score_fold FOLD.bin FEATURES.f64 456 19 SCORES.f64
```

Here 456 and 19 apply to the observed DSADS member. Read the corresponding
dimensions from the pinned manifest when using other members. Supply N by
125 by 9 little-endian float32 windows, already formed in the same sensor
channel order. The reader applies the two stored axis vectors, creates
N by 234 float64 features and scores them in the second executable.
All output paths must be new. The window builder is outside this interface.
NumPy is needed only for the separate reference and verification runs.

For a synthetic functional test use the accompanying verifier and explicitly
select the previous reader.

```sh
python3 -IB cpp/raw/verify.py --reader cpp/score_fold.cpp --reference .
```

On the authorized staging layout raw_score.py takes the staging root and
the directory of both compiled readers. Its optional third argument replaces
the first DSADS frame with bytes independently materialized by a receiver.
Its directory names preserve the observed offline layout. The two public
studies supplied 11,801 windows. The complete normalized FP32 inputs were
byte-identical. The largest absolute score difference was below 1.22e-13.
All predictions agree, without claiming bit-identical scores. See
ALLOCATION.md for a different check on group-level changes. Supply the
directory containing the two joint.py results to allocation.py.

These functional checks do not demonstrate continuous service, blind
generalization, economic adoption, or production authorization.
