pub(super) const FROZEN_TEST_PROFILE: &str = r#"{
  "profileId": "objective.profile.production.v1",
  "profileRevision": 1,
  "expectedInputSchemaDigest": "1111111111111111111111111111111111111111111111111111111111111111",
  "expectedNormalizationProfileDigest": "2222222222222222222222222222222222222222222222222222222222222222",
  "principalScopeDigest": "3333333333333333333333333333333333333333333333333333333333333333",
  "principalScope": "principal.production",
  "allowedLocales": [
    "en-US"
  ],
  "maximumSourceAgeMicros": 4000000000000000,
  "maximumFutureSkewMicros": 1000000,
  "deadlineRequired": true,
  "allowedTrustedSourceIdentities": [
    "issuer:native-authbus-test"
  ],
  "constraints": [
    {
      "sourceConstraintId": "latency.ceiling",
      "expectedUnit": "micros",
      "class": "task",
      "axis": "latency.micros"
    }
  ],
  "predicates": [
    {
      "sourcePredicateId": "task.success",
      "expectedUnit": "ratio",
      "axis": "task.success.ratio"
    },
    {
      "sourcePredicateId": "task.terminal",
      "expectedUnit": "boolean",
      "axis": "task.terminal"
    }
  ],
  "actions": [
    {
      "sourceActionClass": "read",
      "actionId": "action.read"
    }
  ],
  "softDimensions": [
    {
      "sourceDimensionId": "quality",
      "expectedUnit": "ratio",
      "expectedDirection": "maximize",
      "dimension": "quality.ratio",
      "baselineWeightQ32": 2147483648
    }
  ],
  "evidenceRequirements": [
    {
      "sourceRequirementId": "evidence.quality",
      "axis": "evidence.confidence"
    }
  ],
  "resources": {
    "timeMicros": {
      "constraintId": "resource.time.1",
      "axis": "resource.time",
      "class": "task",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "tokenCount": {
      "constraintId": "resource.tokens.2",
      "axis": "resource.tokens",
      "class": "task",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "computeMicros": {
      "constraintId": "resource.compute.3",
      "axis": "resource.compute",
      "class": "environment",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "memoryBytes": {
      "constraintId": "resource.memory.4",
      "axis": "resource.memory",
      "class": "environment",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "networkBytes": {
      "constraintId": "resource.network.5",
      "axis": "resource.network",
      "class": "principal",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "externalEffectCount": {
      "constraintId": "resource.effects.6",
      "axis": "resource.effects",
      "class": "principal",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    }
  },
  "risk": {
    "evidenceSource": "profile.risk",
    "class": "principal",
    "riskConstraintId": "risk.class",
    "riskAxis": "risk.value",
    "lowValueQ32": 0,
    "mediumValueQ32": 1,
    "highValueQ32": 2,
    "criticalValueQ32": 3,
    "rollbackConstraintId": "risk.rollback",
    "rollbackAxis": "risk.rollback.value",
    "rollbackNoneValueQ32": 0,
    "rollbackReversibleValueQ32": 1,
    "rollbackCompensatableValueQ32": 2,
    "rollbackIrreversibleValueQ32": 3,
    "compensationConstraintId": "risk.compensation",
    "compensationAxis": "risk.compensation.value",
    "compensationFalseValueQ32": 0,
    "compensationTrueValueQ32": 1,
    "abstentionConstraintId": "risk.abstention",
    "abstentionAxis": "risk.abstention.value",
    "abstentionRules": [
      {
        "sourceRule": "ask",
        "valueQ32": 1
      }
    ]
  }
}"#;

pub(super) const FROZEN_TEST_SOURCE: &str = r#"{
  "requestId": "request.frozen",
  "principalScopeDigest": "3333333333333333333333333333333333333333333333333333333333333333",
  "intentDigest": "1111111111111111111111111111111111111111111111111111111111111111",
  "structuredIntent": {
    "successPredicates": [
      {
        "predicateId": "task.success",
        "unit": "ratio",
        "comparator": "gte",
        "boundQ32": 2147483648,
        "evidenceSourceId": "observer.task",
        "terminal": false
      }
    ],
    "terminalConditions": [
      {
        "predicateId": "task.terminal",
        "unit": "boolean",
        "comparator": "eq",
        "boundQ32": 4294967296,
        "evidenceSourceId": "observer.task",
        "terminal": true
      }
    ],
    "legalActionClasses": [
      "read"
    ],
    "forbiddenActionClasses": [],
    "confirmationActionClasses": [],
    "constraints": [
      {
        "constraintId": "latency.ceiling",
        "unit": "micros",
        "comparator": "lte",
        "boundQ32": 5000,
        "evidenceSourceId": "observer.clock",
        "terminal": false
      }
    ],
    "softDimensions": [
      {
        "dimensionId": "quality",
        "unit": "ratio",
        "direction": "maximize",
        "minimumWeightQ32": 0,
        "maximumWeightQ32": 4294967296
      }
    ],
    "evidenceRequirements": [
      {
        "requirementId": "evidence.quality",
        "evidenceSourceId": "observer.evidence",
        "minimumConfidencePpm": 900000,
        "terminal": true
      }
    ],
    "resources": {
      "timeMicros": 10000,
      "tokenCount": 1000,
      "computeMicros": 50000,
      "memoryBytes": 1048576,
      "networkBytes": 0,
      "externalEffectCount": 0
    },
    "risk": {
      "riskClass": "low",
      "abstentionRule": "ask",
      "rollbackClass": "reversible",
      "compensationRequired": false
    },
    "provenance": {
      "sourceDigest": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "normalizationProfileDigest": "2222222222222222222222222222222222222222222222222222222222222222"
    }
  },
  "sourceTrustClass": "authorized_adapter",
  "locale": "en-US",
  "observedAt": "2025-01-01T00:00:00Z",
  "deadline": "2099-01-01T00:00:00Z",
  "inputSchemaDigest": "1111111111111111111111111111111111111111111111111111111111111111"
}"#;
