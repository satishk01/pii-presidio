# Detection-quality evaluation

`evaluate.py` runs `corpus.jsonl` (30 labeled samples) through the analyzer and
reports per-entity and overall precision / recall / F1.

```bash
# against the analyzer directly
python evaluate.py --url http://localhost:3001

# through the gateway (measures the full path incl. policy merge)
python evaluate.py --url http://localhost:8080 --api-key <key>

# sweep a different threshold without editing policies
python evaluate.py --url http://localhost:3001 --threshold 0.5
```

Gold labels: each corpus entry lists `{type, text}`; offsets are computed by
locating the surface form in the text. A prediction counts as TP only when
entity type matches AND spans overlap; wrong-type detections of PII count as
FP even though the PII still gets redacted (type confusion = precision cost).

## Measured results (en_core_web_lg, full en recognizer registry)

| Threshold | Precision | Recall | F1 | Notes |
|---|---|---|---|---|
| 0.35 (all entities incl. DATE_TIME/URL) | 0.527 | 0.951 | 0.678 | 35 FPs: DATE_TIME on day names/durations/digit strings, URL inside emails |
| 0.45 (default entity set) | 0.878 | 0.632 | 0.735 | phones without context words (score 0.4) get cut |
| **0.40 (default entity set) — shipped default** | **0.843** | **0.754** | **0.796** | all FNs are DATE_TIME/URL, excluded from the policy by design |

Key tuning facts learned from the corpus:

- `UsSsnRecognizer` hard-blocks canonical example SSNs (`123456789`,
  `987654320`, `078051120`) - use realistic numbers in test data.
- `IN_AADHAAR` requires a Verhoeff-valid checksum; `IN_GSTIN` requires a valid
  checksum character. Random 12-digit/15-char strings get invalidated.
- Context words matter: a bare `555-867-5309` scores 0.4 (survives at
  threshold 0.4, dies at 0.45); near "call"/"at"/"mobile" it boosts to ~0.75.
- `PHONE_NUMBER` (0.4) also fires on IPs / NHS numbers / routing numbers -
  these count as FPs but the PII is still redacted.
- `DATE_TIME` is the noisiest recognizer (day names, "42ms", "last year",
  digit strings). Excluded from `default`, kept in `strict`.
- `URL` fires on domain parts of email addresses - same treatment.
- Non-US recognizers ship `enabled: false` upstream; our
  `config/recognizers-conf.yaml` enables all `en` recognizers (62 entities).
  Policies scope which are actually returned.

Extend `corpus.jsonl` with samples from your real data before rollout - this
corpus is a smoke test, not a benchmark.
