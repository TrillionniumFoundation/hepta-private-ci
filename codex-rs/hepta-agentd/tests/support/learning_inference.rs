//! A test-only Responses endpoint backed by a real pinned tabular head.
//! Its only model input is the public terminal sensor from the inbound user turn.
//! The task label and the driver's action commitment stay outside this endpoint.
use super::*;
use std::path::PathBuf;
use std::sync::Mutex;
use wiremock::Mock;
use wiremock::ResponseTemplate;
use wiremock::matchers::method;
use wiremock::matchers::path_regex;

#[derive(Clone)]
pub(super) struct Head {
    image: Option<(PathBuf, TabularPayloadPinV1)>,
    bundle: Digest32,
    selection: Option<PathBuf>,
}

impl Head {
    pub(super) fn pair(ports: &Fit, binding: &Binding) -> TestResult<(Self, Self)> {
        let fit = ports.fitted.as_ref().ok_or("no trained head")?;
        let Obs::Training { candidate, .. } = &fit.observation else {
            return Err("not a training observation".into());
        };
        let artifact = fit.trained.artifact();
        let pin = TabularPayloadPinV1 {
            payload_digest: candidate.components.heads,
            artifact_digest: artifact.artifact_digest,
            objective_digest: artifact.objective_digest,
            dataset_digest: artifact.dataset_digest,
            sensor_core_digest: artifact.sensor_core_digest,
            training_profile_digest: artifact.training_profile_digest,
            generation: artifact.generation,
        };
        let proposed = Self {
            image: Some((ports.storage.path().join("candidate"), pin)),
            bundle: candidate.digest()?,
            selection: None,
        };
        let parent = &binding.request.selected_bundle;
        if parent.components.heads != fixture::digest("constant-abstain") {
            return Err("unsupported baseline".into());
        }
        Ok((
            proposed,
            Self {
                image: None,
                bundle: parent.digest()?,
                selection: None,
            },
        ))
    }

    pub(super) fn selected(mut self, directory: &Path) -> Self {
        self.selection = Some(directory.join("selection"));
        self
    }

    fn predict(&self, sensor: &str) -> TestResult<&'static str> {
        if sensor != "terminal" {
            return Err("unexpected sensor".into());
        }
        if let Some(file) = &self.selection
            && std::fs::read(file)? != self.bundle.as_array().as_slice()
        {
            return Err("different deployment".into());
        }
        let Some((path, pin)) = &self.image else {
            return Ok("abstain");
        };
        let model = LoadedTabularOperatorV1::from_pinned_payload(&std::fs::read(path)?, pin)?;
        let input = fixture::id(sensor);
        let read = model.predict(&input, &fixture::id("read"))?;
        let hold = model.predict(&input, &fixture::id("abstain"))?;
        Ok(if read.value > hold.value {
            "read"
        } else {
            "abstain"
        })
    }

    pub(super) fn negative_controls(&self) -> TestResult<()> {
        let (path, pin) = self.image.as_ref().ok_or("expected model")?;
        let root = tempfile::tempdir()?;
        persist(&root.path().join("selection"), Digest32::ZERO.as_array())?;
        assert!(
            self.clone()
                .selected(root.path())
                .predict("terminal")
                .is_err()
        );
        assert!(self.predict("read").is_err());
        let mut altered = pin.clone();
        altered.payload_digest = Digest32::ZERO;
        let mut other = self.clone();
        other.image = Some((path.clone(), altered));
        assert!(other.predict("terminal").is_err());
        Ok(())
    }
}

struct Endpoint {
    name: String,
    head: Head,
    answered: Arc<Mutex<Vec<&'static str>>>,
}

fn prompt(name: &str) -> String {
    format!("HEPTA_SENSOR_V1 {name} terminal")
}

fn input<'a>(request: &'a serde_json::Value, name: &str) -> Option<&'a str> {
    let turn = request["input"]
        .as_array()?
        .iter()
        .rev()
        .find(|v| v["role"] == "user")?;
    let text = turn["content"].as_array()?.last()?.get("text")?.as_str()?;
    if text != prompt(name) {
        return None;
    }
    text.split_ascii_whitespace().last()
}

impl wiremock::Respond for Endpoint {
    fn respond(&self, req: &wiremock::Request) -> ResponseTemplate {
        let Ok(body) = serde_json::from_slice::<serde_json::Value>(&req.body) else {
            return ResponseTemplate::new(400);
        };
        let Some(sensor) = input(&body, &self.name) else {
            return ResponseTemplate::new(422);
        };
        let Ok(action) = self.head.predict(sensor) else {
            return ResponseTemplate::new(409);
        };
        let Ok(mut answers) = self.answered.lock() else {
            return ResponseTemplate::new(500);
        };
        answers.push(action);
        let name = &self.name;
        responses::sse_response(responses::sse(vec![
            responses::ev_response_created(name),
            responses::ev_message_item_added(name, ""),
            responses::ev_output_text_delta(action),
            responses::ev_assistant_message(name, action),
            responses::ev_completed(name),
        ]))
    }
}

pub(super) async fn invoke(
    host: &mut host::DriverHost,
    control: &mut DurableInferenceControl,
    server: &wiremock::MockServer,
    name: &str,
    commitment: &'static str,
    mode: observer::ObserverMode,
    head: Head,
) -> TestResult<Capture> {
    host.admit_action(name, commitment).await?;
    let answered = Arc::new(Mutex::new(Vec::new()));
    Mock::given(method("POST"))
        .and(path_regex(".*/responses$"))
        .respond_with(Endpoint {
            name: name.to_owned(),
            head,
            answered: Arc::clone(&answered),
        })
        .up_to_n_times(1)
        .mount(server)
        .await;
    let censored = matches!(&mode, observer::ObserverMode::Censored);
    let expected = match &mode {
        observer::ObserverMode::ExactMatch(truth) => Some(*truth == commitment),
        observer::ObserverMode::DeferredMatch { expected, .. } if *expected == commitment => None,
        observer::ObserverMode::Censored if name.starts_with("observe-") => None,
        _ => return Err("inconsistent observation".into()),
    };
    let observer = observer::Observer::new(Arc::clone(&host.signing), mode);
    let monitor = host.learning(observer, Duration::from_secs(5))?;
    let mut request = host.request();
    request.prompt = prompt(name);
    let result = host
        .driver
        .run_intelligence_with_learning(control, request, Some(&monitor), &CancellationToken::new())
        .await?;
    let NativeLearningCaptureV1::Acknowledged(capture) = result.capture else {
        return Err("missing computed terminal response".into());
    };
    let actual = answered.lock().map_err(|_| "response lock")?;
    assert_eq!(actual.as_slice(), [commitment]);
    if censored {
        let observation = &capture.binding.observation;
        assert_eq!(observation.run_id, fixture::id(&format!("{name}.episode")));
        assert_eq!(
            observation.output_digest,
            Digest32::of_bytes(commitment.as_bytes())
        );
        let outcome = &capture.intent.outcome;
        assert_eq!(outcome.value, None);
        assert_eq!(outcome.observed_at, None);
        assert_eq!(
            outcome.watermark.terminality,
            codex_hepta_learning_ledger::OutcomeTerminalityV1::Censored
        );
        return Ok(*capture);
    }
    let value = capture
        .intent
        .outcome
        .value
        .ok_or("missing binary result")?;
    assert!(value == FixedQ32::ZERO || value == FixedQ32::ONE);
    if let Some(hit) = expected {
        assert_eq!(value == FixedQ32::ONE, hit);
    }
    Ok(*capture)
}
