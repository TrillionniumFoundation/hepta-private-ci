// Harness only. native_q24.py prepends exact source slices from the pinned checkout.
use std::io::{self, BufRead};

fn values(field: &str) -> Vec<i64> {
    field.split(',').map(|v| v.parse().expect("signed integer")).collect()
}

fn main() {
    let mut rows = 0;
    let mut readouts = 0;
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let fields: Vec<_> = line.split('\t').collect();
        let a = values(fields[1]);
        let b = values(fields[2]);
        match fields[0] {
            "feature" => {
                assert_eq!((a.len(), b.len(), fields.len()), (18, 18, 7));
                assert_eq!(shared::canonical_shared_encoder_input_digest_v1(&a).to_string(), fields[3]);
                assert_eq!(shared::canonical_shared_encoder_feature_digest_v1(&b).to_string(), fields[4]);
                assert_eq!(runtime::canonical_feature_vector_digest_v1(&b).to_string(), fields[5]);
                assert_eq!(binding::stem_feature_vector_digest_v1(&b).unwrap().to_string(), fields[6]);
                rows += 1;
            },
            "cell" => {
                assert_eq!(fields.len(), 3);
                cell::CellRepresentationV1 {drive_q24: a, prediction_q24: b}.validate().unwrap();
                readouts += 1;
            },
            _ => panic!("unsupported fixture"),
        }
    }

    let m = 8i64 << 24;
    let valid = |d, p| cell::CellRepresentationV1 {
        drive_q24: d, prediction_q24: p
    }.validate();
    assert!(valid(vec![m; 256],vec![-m; 256]).is_ok());
    assert!(binding::stem_feature_vector_digest_v1(&[m; 512]).is_ok());
    assert!(binding::stem_feature_vector_digest_v1(&[-m]).is_ok());
    for (d, p) in [(vec![], vec![]), (vec![0; 257], vec![0; 257]), (vec![0], vec![0; 2]),
                   (vec![m+1], vec![0]), (vec![0], vec![-m-1])] {
        assert_eq!(valid(d, p), Err(cell::CellExecutionError::ModelBindingMismatch));
    }
    use binding::StemFeatureBindingError::{InvalidFeatureWidth, InvalidFeatureValue};
    for (v, e) in [(vec![], InvalidFeatureWidth), (vec![0; 513], InvalidFeatureWidth),
                   (vec![m+1], InvalidFeatureValue), (vec![-m-1], InvalidFeatureValue)] {
        assert_eq!(binding::stem_feature_vector_digest_v1(&v), Err(e));
    }
    assert_eq!((rows, readouts), (132, 53));
    println!("{rows} {readouts}");
}
