pub fn check_restore(restore:bool,scheduled:&serde_json::Value,
                   observed:&serde_json::Value)->TestResult<()>{
    let data:serde_json::Value=serde_json::from_str(&std::env::var("INT02_FROZEN")?)?;
    let mut prompts=vec![];
    let mut actual=vec![];
    for i in 0..2{
        let text=data["rows"][i]["prompt"].as_str().ok_or("prompt")?;
        prompts.push(serde_json::from_str::<serde_json::Value>(&text[5..])?);
        actual.push(serde_json::from_str::<serde_json::Value>(data["rows"][i]["record"].as_str().ok_or("response")?)?);
    }
    for key in ["weights","heads"] {
        let options=[&prompts[0][key],&prompts[1][key]];
        let digest=Digest32::of_bytes(&serde_json::to_vec(&options)?);
        assert_eq!(scheduled[key].as_str(),Some(digest.to_string().as_str()));
        assert_eq!(observed[key],actual[usize::from(!restore)][key]);
    }
    assert_eq!(observed["before"],actual[1]["after"]);
    Ok(())
}
