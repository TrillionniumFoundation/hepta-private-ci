use super::lower_index;

#[test]
fn q24_collisions_and_signed_zero_keep_the_binary64_order() {
    let lower = 0.5_f64;
    let higher = lower + 2_f64.powi(-30);
    let scale = (1_u64 << 24) as f64;
    assert_eq!((lower * scale).round(), (higher * scale).round());
    assert_eq!(lower_index(higher, lower), Some(1));
    assert_eq!(lower_index(lower, higher), Some(0));
    assert_eq!(lower_index(lower, lower), None);
    let positive_zero = 0.0;
    let negative_zero = -0.0;
    assert_eq!(lower_index(positive_zero, negative_zero), None);
}
