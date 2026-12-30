use super::*;
use pretty_assertions::assert_eq;

#[test]
fn compare_and_remove_never_removes_a_replacement_attachment() {
    let data = ExtensionData::new("actual-host-scope");
    data.insert(String::from("first"));
    let first = data.get::<String>().unwrap();
    data.insert(String::from("replacement"));
    let replacement = data.get::<String>().unwrap();
    assert!(data.remove_if_same(&first).is_none());
    assert!(Arc::ptr_eq(&data.get::<String>().unwrap(), &replacement));
    assert!(Arc::ptr_eq(
        &data.remove_if_same(&replacement).unwrap(),
        &replacement
    ));
    assert!(data.remove_if_same(&replacement).is_none());
    assert_eq!(first.as_str(), "first");
}

#[test]
fn concurrent_identity_removal_has_only_one_winner() {
    let data = Arc::new(ExtensionData::new("actual-host-scope"));
    data.insert(String::from("shared"));
    let value = data.get::<String>().unwrap();
    let barrier = Arc::new(std::sync::Barrier::new(/*n*/ 2));
    let handles = (0..2)
        .map(|_| {
            let data = Arc::clone(&data);
            let value = Arc::clone(&value);
            let barrier = Arc::clone(&barrier);
            std::thread::spawn(move || {
                barrier.wait();
                data.remove_if_same(&value).is_some()
            })
        })
        .collect::<Vec<_>>();
    let winners = handles
        .into_iter()
        .map(|handle| usize::from(handle.join().unwrap()))
        .sum::<usize>();
    assert_eq!(winners, 1);
    assert!(data.get::<String>().is_none());
    assert_eq!(value.as_str(), "shared");
}
