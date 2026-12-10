#!/usr/bin/env python3
"""Detection-quality evaluation harness.

Runs the labeled corpus through the analyzer (directly, or through the
gateway) and reports per-entity and overall precision / recall / F1.

Gold labels are produced by locating each entry's "text" surface form in the
sample text, so corpus entries only need {type, text} pairs.

Usage:
    python evaluate.py                          # against local analyzer :3001
    python evaluate.py --url http://localhost:8080 --api-key dev-...  # gateway
    python evaluate.py --threshold 0.5 --policy-file ../config/policies.yaml

Exit code is 0 always; gate on metrics in CI by parsing the JSON output
(--json flag) or the printed table.
"""

import argparse
import json
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import yaml

CORPUS = Path(__file__).parent / "corpus.jsonl"


def load_corpus():
    for line in CORPUS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            yield json.loads(line)


def gold_spans(sample):
    spans = []
    cursor = 0
    for e in sample["entities"]:
        idx = sample["text"].find(e["text"], cursor)
        if idx < 0:
            idx = sample["text"].find(e["text"])
        if idx < 0:
            print(f"WARNING: gold text not found in {sample['id']}: {e['text']!r}",
                  file=sys.stderr)
            continue
        spans.append({"entity_type": e["type"], "start": idx,
                      "end": idx + len(e["text"]), "text": e["text"]})
        cursor = idx + len(e["text"])
    return spans


def analyze(url, api_key, text, entities, threshold):
    body = json.dumps({
        "text": text,
        "language": "en",
        "entities": entities,
        "score_threshold": threshold,
    }).encode()
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
        path = "/v1/analyze"
    else:
        path = "/analyze"
    req = urllib.request.Request(url + path, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def overlaps(a, b):
    return a["start"] < b["end"] and b["start"] < a["end"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:3001")
    ap.add_argument("--api-key", default=None,
                    help="set to evaluate via the gateway instead of analyzer directly")
    ap.add_argument("--threshold", type=float, default=None,
                    help="override score threshold (default: from 'default' policy)")
    ap.add_argument("--policy-file", default=str(Path(__file__).parent.parent / "config" / "policies.yaml"))
    ap.add_argument("--entities", nargs="*", default=None,
                    help="override entity set (default: union of 'default' policy)")
    ap.add_argument("--json", action="store_true", help="emit machine-readable metrics")
    args = ap.parse_args()

    policies = yaml.safe_load(Path(args.policy_file).read_text())["policies"]
    entities = args.entities or policies["default"]["entities"]
    threshold = (args.threshold if args.threshold is not None
                 else policies["default"]["score_threshold"])

    tp = defaultdict(int)
    fp = defaultdict(int)
    fn = defaultdict(int)

    for sample in load_corpus():
        gold = gold_spans(sample)
        try:
            pred = analyze(args.url, args.api_key, sample["text"],
                           entities, threshold)
        except Exception as exc:
            print(f"ERROR analyzing {sample['id']}: {exc}", file=sys.stderr)
            continue

        pred = [{"entity_type": p["entity_type"], "start": p["start"],
                 "end": p["end"]} for p in pred]

        matched_gold = set()
        for p in pred:
            hit = next(
                (i for i, g in enumerate(gold)
                 if i not in matched_gold and overlaps(p, g)
                 and p["entity_type"] == g["entity_type"]),
                None,
            )
            if hit is not None:
                tp[p["entity_type"]] += 1
                matched_gold.add(hit)
            else:
                fp[p["entity_type"]] += 1
        for i, g in enumerate(gold):
            if i not in matched_gold:
                fn[g["entity_type"]] += 1

    all_types = sorted(set(tp) | set(fp) | set(fn))
    rows = []
    for t in all_types:
        p = tp[t] / (tp[t] + fp[t]) if tp[t] + fp[t] else 0.0
        r = tp[t] / (tp[t] + fn[t]) if tp[t] + fn[t] else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        rows.append({"entity": t, "tp": tp[t], "fp": fp[t], "fn": fn[t],
                     "precision": round(p, 3), "recall": round(r, 3),
                     "f1": round(f1, 3)})

    tot_tp, tot_fp, tot_fn = sum(tp.values()), sum(fp.values()), sum(fn.values())
    p = tot_tp / (tot_tp + tot_fp) if tot_tp + tot_fp else 0.0
    r = tot_tp / (tot_tp + tot_fn) if tot_tp + tot_fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    overall = {"tp": tot_tp, "fp": tot_fp, "fn": tot_fn,
               "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}

    if args.json:
        print(json.dumps({"overall": overall, "per_entity": rows}, indent=2))
        return

    print(f"{'ENTITY':<22}{'TP':>4}{'FP':>4}{'FN':>4}{'P':>8}{'R':>8}{'F1':>8}")
    print("-" * 58)
    for row in rows:
        print(f"{row['entity']:<22}{row['tp']:>4}{row['fp']:>4}{row['fn']:>4}"
              f"{row['precision']:>8}{row['recall']:>8}{row['f1']:>8}")
    print("-" * 58)
    print(f"{'OVERALL':<22}{tot_tp:>4}{tot_fp:>4}{tot_fn:>4}"
          f"{overall['precision']:>8}{overall['recall']:>8}{overall['f1']:>8}")


if __name__ == "__main__":
    main()
