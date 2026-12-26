//! Semantic observation snapshots layered over the physical load identity.

use serde_json::Map;
use serde_json::Value;
use serde_json::json;

use super::DocumentIdentity;
use super::MAX_SAFE_INTEGER;
use super::canonical_json;
use super::sha256_hex;
use super::validate_safe_json;

pub(super) const MIN_SEMANTIC_OBSERVATION_BYTES: usize = 512;
pub(super) const MAX_SEMANTIC_OBSERVATION_BYTES: usize = 262_144;
const SNAPSHOT_SCHEMA: &str = "hepta.browser.observation-snapshot.v1";

#[derive(Clone)]
pub(super) struct AdmittedObservation {
    document: DocumentIdentity,
    document_digest: String,
    action_surface: Value,
    action_surface_digest: String,
    pub(super) budget: usize,
}

impl AdmittedObservation {
    pub(super) fn matches(&self, document: &DocumentIdentity, payload: &Value) -> bool {
        &self.document == document
            && payload.get("pageGeneration").and_then(Value::as_u64)
                == Some(document.page_generation)
            && payload.get("documentDigest").and_then(Value::as_str)
                == Some(self.document_digest.as_str())
    }

    pub(super) fn verify_surface(&self, observation: &Value) -> Result<(), String> {
        if action_surface_digest(observation)? != self.action_surface_digest {
            return Err("worker action surface drifted before dispatch".to_string());
        }
        Ok(())
    }

    // This projection is private to the physical execution methods. The
    // original wire payload and retained operation payload digest stay intact.
    pub(super) fn physical_payload(&self, payload: &Value) -> Result<Value, String> {
        if !self.matches(&self.document, payload) {
            return Err("worker observation snapshot does not match dispatch".to_string());
        }
        let mut projected = payload.clone();
        projected
            .as_object_mut()
            .ok_or_else(|| "dispatch payload must be an object".to_string())?
            .insert("documentDigest".to_string(), json!(self.document.digest));
        Ok(projected)
    }

    pub(super) fn guard_script(&self, script: &str) -> Result<String, String> {
        let expected = serde_json::to_string(&canonical_json(&self.action_surface))
            .map_err(|error| error.to_string())?;
        let snapshot = semantic_snapshot_script(self.budget);
        // Re-check synchronously in the same fixed script that performs the
        // action. A separate asynchronous observation is not a DOM lock.
        Ok(format!(
            "(()=>{{try{{const snapshot=JSON.parse({snapshot});const surface={{links:snapshot.links,controls:snapshot.controls,forms:snapshot.forms}};const canonical=(value)=>Array.isArray(value)?value.map(canonical):value!==null&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(key=>[key,canonical(value[key])])):value;if(JSON.stringify(canonical(surface))!=={expected})return false;}}catch{{return false;}}return {script};}})()"
        ))
    }
}

#[derive(Default)]
pub(super) struct ObservationState {
    revision: u64,
    admitted: Option<AdmittedObservation>,
}

impl ObservationState {
    pub(super) fn invalidate(&mut self) {
        self.admitted = None;
    }

    pub(super) fn admit(
        &mut self,
        document: DocumentIdentity,
        semantic_observation: Value,
        budget: usize,
    ) -> Result<Value, String> {
        if !(MIN_SEMANTIC_OBSERVATION_BYTES..=MAX_SEMANTIC_OBSERVATION_BYTES).contains(&budget) {
            return Err("semantic observation budget is outside the admitted range".to_string());
        }
        validate_safe_json(&semantic_observation, 0)?;
        if semantic_observation.get("schema").and_then(Value::as_str)
            != Some("hepta.browser.semantic-observation.v1")
        {
            return Err("semantic observation schema is unsupported".to_string());
        }
        let semantic_json = canonical_json(&semantic_observation);
        if semantic_json.len() > budget {
            return Err("semantic observation exceeded observationBudget".to_string());
        }
        let surface = action_surface(&semantic_observation)?;
        let surface_digest = sha256_hex(canonical_json(&surface).as_bytes());
        let revision = self
            .revision
            .checked_add(1)
            .filter(|value| *value <= MAX_SAFE_INTEGER)
            .ok_or_else(|| "observation revision exhausted".to_string())?;
        let semantic_digest = sha256_hex(semantic_json.as_bytes());
        let document_digest = sha256_hex(
            canonical_json(&json!({
                "schema": SNAPSHOT_SCHEMA,
                "origin": document.origin,
                "pageGeneration": document.page_generation,
                "physicalDocumentDigest": document.digest,
                "observationRevision": revision,
                "semanticDigest": semantic_digest,
            }))
            .as_bytes(),
        );
        let result = json!({
            "pageGeneration": document.page_generation,
            "physicalDocumentDigest": document.digest,
            "observationRevision": revision,
            "documentDigest": document_digest,
            "semanticDigest": semantic_digest,
            "semanticObservation": semantic_observation,
            "origin": document.origin,
        });
        self.admitted = Some(AdmittedObservation {
            document,
            document_digest,
            action_surface: surface,
            action_surface_digest: surface_digest,
            budget,
        });
        self.revision = revision;
        Ok(result)
    }

    pub(super) fn prepare(
        &self,
        document: &DocumentIdentity,
        payload: &Value,
    ) -> Result<AdmittedObservation, String> {
        self.admitted
            .as_ref()
            .filter(|snapshot| snapshot.matches(document, payload))
            .cloned()
            .ok_or_else(|| "worker observation snapshot drifted before dispatch".to_string())
    }
}

fn action_surface(observation: &Value) -> Result<Value, String> {
    let object = observation
        .as_object()
        .ok_or_else(|| "semantic observation must be an object".to_string())?;
    let mut surface = Map::new();
    for name in ["links", "controls", "forms"] {
        let values = object
            .get(name)
            .and_then(Value::as_array)
            .ok_or_else(|| format!("semantic observation lacks {name} array"))?;
        surface.insert(name.to_string(), json!(values));
    }
    let surface = Value::Object(surface);
    validate_safe_json(&surface, 0)?;
    Ok(surface)
}

fn action_surface_digest(observation: &Value) -> Result<String, String> {
    Ok(sha256_hex(
        canonical_json(&action_surface(observation)?).as_bytes(),
    ))
}

pub(super) fn semantic_snapshot_script(budget: usize) -> String {
    let script = r#"(()=>{
const budget=__BUDGET__;
const enc=new TextEncoder();
const clean=(value,max)=>String(value??"").replace(/\s+/g," ").trim().slice(0,max);
const selectorFor=(el)=>{
  const parts=[];
  let node=el;
  for(let depth=0;node&&node.nodeType===1&&depth<64;depth+=1,node=node.parentElement){
    const tag=node.tagName.toLowerCase();
    let index=1;
    for(let sibling=node.previousElementSibling;sibling;sibling=sibling.previousElementSibling){
      if(sibling.tagName===node.tagName) index+=1;
    }
    parts.push(`${tag}:nth-of-type(${index})`);
  }
  const selector=parts.reverse().join(">");
  if(!selector||selector.length>2048) return "";
  try{return document.querySelector(selector)===el?selector:"";}catch{return "";}
};
const visible=(el)=>{
  if(!el||typeof el.getClientRects!=="function"||el.getClientRects().length===0) return false;
  const style=getComputedStyle(el);
  return style.display!=="none"&&style.visibility!=="hidden"&&style.visibility!=="collapse";
};
const links=[];
for(const a of Array.from(document.querySelectorAll("a[href]")).slice(0,128)){
  if(!visible(a)) continue;
  const selector=selectorFor(a);
  if(!selector) continue;
  try{
    const u=new URL(a.href,document.baseURI);
    if(u.protocol!=="http:"&&u.protocol!=="https:") continue;
    links.push({text:clean(a.innerText||a.textContent,512),href:u.href.slice(0,4096),selector});
  }catch{}
}
const controls=[];
const nodes=document.querySelectorAll("a[href],button,input:not([type=password]),textarea,select,[role=button],[tabindex]");
for(const el of Array.from(nodes).slice(0,256)){
  if(!visible(el)) continue;
  const selector=selectorFor(el);
  if(!selector) continue;
  const type=clean(el.getAttribute("type"),64).toLowerCase();
  if(type==="password") continue;
  controls.push({
    selector,
    tag:clean(el.tagName,32).toLowerCase(),
    role:clean(el.getAttribute("role"),64),
    type,
    name:clean(el.getAttribute("name"),128),
    ariaLabel:clean(el.getAttribute("aria-label"),512),
    placeholder:clean(el.getAttribute("placeholder"),512),
    disabled:Boolean(el.disabled),
    checked:Boolean(el.checked)
  });
}
const forms=[];
for(const form of Array.from(document.forms).slice(0,64)){
  if(!visible(form)) continue;
  const selector=selectorFor(form);
  if(!selector) continue;
  let action="";
  try{const u=new URL(form.action||document.URL,document.baseURI);if(u.protocol==="http:"||u.protocol==="https:") action=u.href.slice(0,4096);}catch{}
  forms.push({method:clean(form.method||"get",16).toLowerCase(),action,controlCount:Math.min(form.elements?.length||0,4096),selector});
}
const out={
  schema:"hepta.browser.semantic-observation.v1",
  title:clean(document.title,1024),
  visibleText:clean(document.body?.innerText||"",Math.min(65536,Math.max(0,Math.floor(budget/2)))),
  links,
  controls,
  forms,
  viewport:{width:Math.max(0,Math.floor(innerWidth||0)),height:Math.max(0,Math.floor(innerHeight||0))},
  truncated:false
};
const bytes=()=>enc.encode(JSON.stringify(out)).byteLength;
if(bytes()>budget){out.forms=[];out.truncated=true;}
if(bytes()>budget){out.links=out.links.slice(0,32);out.controls=out.controls.slice(0,64);out.truncated=true;}
while(bytes()>budget&&out.visibleText.length>0){out.visibleText=out.visibleText.slice(0,Math.floor(out.visibleText.length/2));out.truncated=true;}
if(bytes()>budget){out.links=[];out.controls=[];out.forms=[];out.title="";out.visibleText="";out.truncated=true;}
return JSON.stringify(out);
})()"#;
    script.replace("__BUDGET__", &budget.to_string())
}

fn observed_control<'a>(
    observation: &'a Value,
    selector: &str,
) -> Result<Option<&'a Map<String, Value>>, String> {
    let controls = observation
        .get("controls")
        .and_then(Value::as_array)
        .ok_or_else(|| "semantic observation lacks controls".to_string())?;
    for value in controls {
        let control = value
            .as_object()
            .ok_or_else(|| "semantic observation control must be an object".to_string())?;
        if control.get("selector").and_then(Value::as_str) == Some(selector) {
            return Ok(Some(control));
        }
    }
    Ok(None)
}

pub(super) fn validate_action_target(
    action: &Map<String, Value>,
    observation: &Value,
) -> Result<(), String> {
    let kind = action
        .get("kind")
        .and_then(Value::as_str)
        .ok_or_else(|| "typedAction.kind must be a string".to_string())?;
    if !matches!(kind, "click" | "type" | "focus") {
        return Ok(());
    }
    let selector = action
        .get("selector")
        .and_then(Value::as_str)
        .ok_or_else(|| format!("{kind}.selector must be a string"))?;
    let control = observed_control(observation, selector)?
        .ok_or_else(|| "typed action selector is not in the admitted action surface".to_string())?;
    let disabled = control
        .get("disabled")
        .and_then(Value::as_bool)
        .ok_or_else(|| "semantic observation control.disabled must be boolean".to_string())?;
    if disabled {
        return Err("typed action selector is disabled in the admitted action surface".to_string());
    }
    if kind == "type" {
        let tag = control
            .get("tag")
            .and_then(Value::as_str)
            .ok_or_else(|| "semantic observation control.tag must be a string".to_string())?;
        let input_type = control
            .get("type")
            .and_then(Value::as_str)
            .ok_or_else(|| "semantic observation control.type must be a string".to_string())?;
        if !matches!(tag, "input" | "textarea") {
            return Err("type action target is not a text-entry control".to_string());
        }
        if input_type.eq_ignore_ascii_case("password") {
            return Err("generic type action cannot target a password control".to_string());
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "semantic_observation_tests.rs"]
mod tests;
