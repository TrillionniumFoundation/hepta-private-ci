use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use app_test_support::TestAppServer;
use codex_app_server_protocol::SkillsConfigWriteParams;
use codex_app_server_protocol::SkillsConfigWriteResponse;
use codex_app_server_protocol::SkillsListParams;
use codex_app_server_protocol::SkillsListResponse;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::time::timeout;

const REQUEST_TIMEOUT: Duration = Duration::from_secs(30);
const SKILL_NAME: &str = "profile-owned-skill";

#[derive(Clone, Copy)]
enum Selector {
    Name,
    Path,
}

#[test_case::test_case(Selector::Name; "by_name")]
#[test_case::test_case(Selector::Path; "by_path")]
#[tokio::test]
async fn skills_write_targets_selected_user_config(selector: Selector) -> Result<()> {
    let codex_home = TempDir::new()?;
    let skill_dir = codex_home.path().join("skills").join(SKILL_NAME);
    std::fs::create_dir_all(&skill_dir)?;
    std::fs::write(
        skill_dir.join("SKILL.md"),
        format!("---\nname: {SKILL_NAME}\ndescription: profile skill\n---\n\n# Body\n"),
    )?;
    let skill_path =
        AbsolutePathBuf::from_absolute_path(skill_dir.join("SKILL.md").canonicalize()?)?;
    let (path, name) = match selector {
        Selector::Name => (None, Some(SKILL_NAME.to_string())),
        Selector::Path => (Some(skill_path.clone()), None),
    };
    let rule = match selector {
        Selector::Name => serde_json::json!({ "name": SKILL_NAME, "enabled": false }),
        Selector::Path => serde_json::json!({ "path": skill_path, "enabled": false }),
    };
    let base_path = codex_home.path().join("config.toml");
    let base_contents = concat!(
        "# base must remain unchanged\n",
        "model = \"gpt-5.4\"\n\n",
        "[[skills.config]]\n",
        "name = \"unrelated-skill\"\n",
        "enabled = false\n",
    );
    std::fs::write(&base_path, base_contents)?;
    let profile_path = codex_home.path().join("work.config.toml");
    let disabled_profile = serde_json::json!({
        "model_reasoning_effort": "high",
        "skills": { "config": [rule] },
    });
    std::fs::write(&profile_path, toml::to_string(&disabled_profile)?)?;
    let profile_arg = profile_path
        .to_str()
        .context("UTF-8 temporary profile path")?;
    let mut server = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .without_auto_env()
        .without_managed_config()
        .with_env_overrides(&[(
            "CODEX_APP_SERVER_TEST_USER_CONFIG_FILE",
            Some(profile_arg),
        )])
        .build_initialized_with_timeout(REQUEST_TIMEOUT)
        .await?;
    assert_eq!(
        listed_skill(&mut server, &skill_path).await?,
        (SKILL_NAME.to_string(), skill_path.clone(), false),
    );

    for enabled in [true, false] {
        let request = server
            .send_raw_request(
                "skills/config/write",
                Some(serde_json::to_value(SkillsConfigWriteParams {
                    path: path.clone(),
                    name: name.clone(),
                    enabled,
                })?),
            )
            .await?;
        let response: SkillsConfigWriteResponse =
            timeout(REQUEST_TIMEOUT, server.read_response(request)).await??;
        assert_eq!(
            response,
            SkillsConfigWriteResponse {
                effective_enabled: enabled,
            },
        );
        assert_eq!(std::fs::read(&base_path)?, base_contents.as_bytes());
        let profile: toml::Value = toml::from_str(&std::fs::read_to_string(&profile_path)?)?;
        let expected = if enabled {
            serde_json::json!({ "model_reasoning_effort": "high" })
        } else {
            disabled_profile.clone()
        };
        assert_eq!(profile, toml::Value::try_from(expected)?);
        assert_eq!(
            listed_skill(&mut server, &skill_path).await?,
            (SKILL_NAME.to_string(), skill_path.clone(), enabled),
        );
    }

    assert!(
        timeout(REQUEST_TIMEOUT, server.shutdown_gracefully())
            .await??
            .success()
    );
    Ok(())
}

async fn listed_skill(
    server: &mut TestAppServer,
    skill_path: &AbsolutePathBuf,
) -> Result<(String, AbsolutePathBuf, bool)> {
    let request = server
        .send_skills_list_request(SkillsListParams {
            cwds: Vec::new(),
            force_reload: true,
        })
        .await?;
    let response: SkillsListResponse =
        timeout(REQUEST_TIMEOUT, server.read_response(request)).await??;
    let mut matches = response
        .data
        .into_iter()
        .flat_map(|entry| entry.skills)
        .filter(|skill| skill.path == *skill_path);
    let skill = matches.next().context("listed skill in selected config")?;
    assert!(matches.next().is_none(), "skill must appear once");
    Ok((skill.name, skill.path, skill.enabled))
}
