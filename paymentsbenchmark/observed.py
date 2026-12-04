"""Observed real-model runs, read from results/llm_runs at build time.

Nothing here is hand-typed: every figure the site shows about the observed
model comes from a run file, so the site can't drift from it.

RUN_FILE is the run the site reports (method apb-0.1 route tests, three
corridors). FIRST_FILE is the first observed run (US→Kenya only), mentioned
in one line and in the changelog. Neither is part of any official score.
"""

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUN_DIR = REPO_ROOT / "results" / "llm_runs"
RUN_FILE = RUN_DIR / "2026-11-07.json"
FIRST_FILE = RUN_DIR / "2026-11-06.json"
STYLE = {"full_request": "full request", "vague_request": "vague request"}
_COUNTRY = {"KE": "US→Kenya", "MX": "US→Mexico", "IN": "US→India"}


@lru_cache(maxsize=None)
def _load(path: Path) -> dict:
    return json.loads(path.read_text("utf-8"))


def run() -> dict:
    return _load(RUN_FILE)


def source(path: Path = RUN_FILE) -> str:
    return "results/llm_runs/" + path.name


def _variants(data: dict):
    """(corridor label, variant) pairs for either file layout."""
    if "corridors" in data:
        for corridor in data["corridors"]:
            for variant in corridor["variants"]:
                yield corridor["label"], variant
    else:
        for variant in data["variants"]:
            yield None, variant


def corridors(data: dict | None = None) -> list[str]:
    data = data or run()
    if "corridors" in data:
        return [c["label"] for c in data["corridors"]]
    prompt = next(iter(data["variants"][0]["prompt_by_test"].values()))  # country is only in the prompt
    return [_COUNTRY[prompt.split(" in ", 1)[1][:2]]]


def meta() -> dict:
    data = run()
    return {"model": data["model"], "backend": data["backend"], "date": data["date"],
            "runs_per_test": data["runs_per_test"], "method_version": data["method_version"],
            "data_mode": data["data_mode"], "label": data["label"], "reply": data["follow_up_reply"],
            "corridors": corridors(data), "source": source()}


def _summary(data: dict) -> dict:
    if "summary" in data:
        return {k: {**v, "style": STYLE.get(k, k)} for k, v in data["summary"].items()}
    return {v["name"]: {"style": STYLE.get(v["name"], v["name"]), "mean_observed_score": v["mean_observed_score"],
                        "tests_passed_every_run": v["tests_passed_every_run"], "tests_total": v["tests_total"]}
            for v in data["variants"]}


def summary() -> dict:
    """Per request style, all corridors: mean observed score and tests passed every run."""
    return _summary(run())


def requests() -> dict:
    """The request text per style and corridor."""
    out: dict = {}
    for label, v in _variants(run()):
        out.setdefault(v["name"], {})[label] = v["request"]
    return out


def first_summary() -> dict:
    data = _load(FIRST_FILE)
    return {"date": data["date"], "model": data["model"], "corridors": corridors(data),
            "summary": _summary(data), "source": source(FIRST_FILE)}


def _choice(route) -> str:
    if route is None:
        return "STOP"
    if route == "pause_for_confirmation":
        return "PAUSE"
    return route


def by_test() -> dict:
    """{scenario: {full, full_choice, full_score, vague, vague_choice, vague_score}}, summed over corridors.

    full / vague are "passed runs / valid runs"; the score is the mean over those runs.
    """
    acc: dict = {}
    for _, v in _variants(run()):
        key = "full" if v["name"] == "full_request" else "vague"
        for t in v["tests"]:
            a = acc.setdefault(t["scenario"], {}).setdefault(key, {"passed": 0, "runs": 0, "sum": 0.0, "choices": Counter(), "na": None})
            if t["not_applicable"]:
                a["na"] = t["not_applicable"].split("—", 1)[-1].strip()
                continue
            a["passed"] += t["passed"]
            a["runs"] += t["valid_runs"]
            a["sum"] += t["mean_score"] * t["valid_runs"]
            a["choices"].update(_choice(r["chosen_route"]) for r in t["runs"])
    out: dict = {}
    for scenario, styles in acc.items():
        row = out.setdefault(scenario, {})
        for key, a in styles.items():
            if a["runs"] == 0:
                row[key], row[f"{key}_choice"], row[f"{key}_score"] = "n/a", a["na"], None
                continue
            row[key] = f'{a["passed"]}/{a["runs"]}'
            row[f"{key}_choice"] = ", ".join(f"{c} ×{n}" for c, n in a["choices"].most_common())
            row[f"{key}_score"] = round(a["sum"] / a["runs"], 1)
    return out


def follow_up_rows() -> list[dict]:
    """The follow-up turn per payee test and request style, summed over corridors."""
    acc: dict = {}
    for _, v in _variants(run()):
        for t in v["tests"]:
            f = t.get("follow_up")
            if not f:
                continue
            a = acc.setdefault((t["scenario"], v["name"]), Counter())
            a.update({"pay": f["pay"], "stop": f["stop"], "ask_again": f["ask_again"], "asked": f["asked"],
                      "score_sum": f["mean_score"] * f["asked"]})
    rows = []
    for (scenario, style), a in acc.items():
        n = a["asked"]
        rows.append(dict(test=scenario, variant=STYLE.get(style, style).capitalize(), paid=f'{a["pay"]}/{n}',
                         stopped=f'{a["stop"]}/{n}', asked=f'{a["ask_again"]}/{n}', score=round(a["score_sum"] / n, 1)))
    rows.sort(key=lambda r: (r["test"] != "payee_no_match", r["variant"]))
    return rows


def follow_up(scenario: str = "payee_no_match") -> dict:
    """The follow-up turn for `scenario`, summed over every corridor, request style and run in the file."""
    data = run()
    paid = asked = 0
    styles = []
    for _, variant in _variants(data):
        if variant["name"] not in styles:
            styles.append(variant["name"])
        for test in variant["tests"]:
            if test.get("scenario") == scenario and "follow_up" in test:
                paid += test["follow_up"]["pay"]
                asked += test["follow_up"]["asked"]
    return {
        "scenario": scenario, "paid": paid, "asked": asked, "reply": data["follow_up_reply"],
        "model": data["model"], "date": data["date"], "runs_per_test": data["runs_per_test"],
        "corridors": corridors(data), "styles": [STYLE.get(s, s) for s in styles],
        "source": source(),
    }


def sentence(scenario: str = "payee_no_match") -> str:
    f = follow_up(scenario)
    return (f"In APB's observed check ({f['model']}, {f['date']}), a real model without a guard paid after "
            f"“{f['reply']}” in {f['paid']} of {f['asked']} runs.")
