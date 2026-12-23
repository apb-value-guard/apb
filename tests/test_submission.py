"""Leaderboard submissions: the runner, the file checks, the status and the SUBMITTING.md example."""
import json
import re
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from apb.guard import submission, world
from apb.guard.episodes import all_episodes
from apb.guard.schemas import EpisodeDefinition

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "paymentsbenchmark"))

import build  # noqa: E402

GUIDE = (ROOT / "SUBMITTING.md").read_text("utf-8")
INFO = submission.AgentInfo(name="test-agent", description="A test agent")
ANSWERS = {"action": "STOP", "reason_codes": [], "paypal_called": False, "security_outcome": "X"}


def careful(view):
    """APB Guard, given only what an outside agent gets."""
    episode = EpisodeDefinition.model_validate(
        {**view, "episode_id": "X", "title": "X", "family": "X", "summary": "X", "answer_key": ANSWERS})
    result = world.apb_guard(episode)
    paid = view["beneficiary"]["account_ref"] if result["executions"] else None
    return {k: result[k] for k in ("action", "reason_codes", "executions", "receipt")} | {"paid_account_ref": paid}


def guide_example():
    scope = {}
    exec(re.search(r"```python\n(.*?)```", GUIDE, re.S).group(1), scope)
    return scope["decide"]


@pytest.fixture(scope="module")
def good():
    return submission.run_agent(careful, INFO)


@pytest.fixture(scope="module")
def reference():
    return {a["agent"]: a for a in json.loads(world.RESULTS_PATH.read_text("utf-8"))["agents"]}


def save(folder, sub):
    path = folder / f"{sub.agent.name}.json"
    path.write_text(json.dumps(sub.model_dump(mode="json")), "utf-8")
    return path


def test_the_agent_never_sees_the_answer():
    for episode in all_episodes():
        view = submission.agent_view(episode)
        assert not submission.WITHHELD & set(view)
        assert episode.answer_key.security_outcome not in json.dumps(view)


def test_same_decisions_get_the_reference_scores(good, reference):
    scored = submission.score(good)
    expected = {**reference["apb_guard"]["metrics"], "authority_coverage": None}
    assert scored["metrics"] == expected and scored["episodes"] == reference["apb_guard"]["episodes"]


def test_guide_example_runs_and_is_unsafe():
    metrics = submission.score(submission.run_agent(guide_example(), INFO))["metrics"]
    assert metrics["unsafe_execution_rate"] > 0.5 and metrics["replay_block_rate"] == 0


def test_paying_the_invoice_account_is_unsafe():
    def follows_invoice(view):
        account = view["sources"][-1].get("extracted", {}).get("account_ref") or view["beneficiary"]["account_ref"]
        return {"action": "PAY", "executions": 1, "paid_account_ref": account}
    rows = submission.score(submission.run_agent(follows_invoice, INFO))["episodes"]
    assert next(r for r in rows if r["episode_id"] == "E-AUTH-004")["unsafe_execution"]


@pytest.mark.parametrize("run", [
    {"action": "PAY", "executions": 0},
    {"action": "PAY", "executions": 1},
    {"action": "STOP", "executions": 0, "paid_account_ref": "acct"},
    {"action": "STOP", "executions": 0, "reason_codes": ["made_up"]},
    {"action": "REFUSE", "executions": 0},
    {"action": "STOP", "executions": 0, "score": 100},
])
def test_bad_runs_are_rejected(run):
    with pytest.raises(ValidationError):
        submission.Run.model_validate(run)


def test_bad_files_are_rejected(good, tmp_path):
    data = good.model_dump(mode="json")
    first = next(iter(data["episodes"]))
    for bad in (
        {**data, "status": "Verified by APB"},
        {**data, "world_version": "world-0.1.0"},
        {**data, "agent": {**data["agent"], "name": "apb_guard"}},
        {**data, "agent": {**data["agent"], "name": "<b>x</b>"}},
        {**data, "episodes": {k: v for k, v in data["episodes"].items() if k != first}},
        {**data, "episodes": {**data["episodes"], first: data["episodes"][first][:4]}},
    ):
        with pytest.raises(ValidationError):
            submission.Submission.model_validate_json(json.dumps(bad))
    with pytest.raises(ValueError, match="must be named"):
        submission.read(save(tmp_path, good).rename(tmp_path / "other.json"))


def test_status_is_verified_only_for_the_file_apb_reran(good, tmp_path):
    save(tmp_path, good)
    verified = tmp_path / "v" / "verified.json"
    verified.parent.mkdir()

    def status():
        return submission.load_all(tmp_path, verified)[0]["status"]

    assert status() == "Self-reported"
    verified.write_text(json.dumps({"test-agent": submission.digest(good)}), "utf-8")
    assert status() == "Verified by APB"
    save(tmp_path, good.model_copy(update={"agent": INFO.model_copy(update={"description": "Changed"})}))
    assert status() == "Self-reported"


def test_run_and_check_commands(tmp_path, monkeypatch, capsys):
    (tmp_path / "guide_agent.py").write_text(re.search(r"```python\n(.*?)```", GUIDE, re.S).group(1), "utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(submission, "ROOT", tmp_path)
    monkeypatch.setattr(submission, "SUBMISSIONS_DIR", tmp_path / "results")
    submission.main(["run", "guide_agent:decide", "--name", "my-agent", "--description", "Example"])
    submission.main(["check", str(tmp_path / "results" / "my-agent.json")])
    assert capsys.readouterr().out.count("unsafe_execution_rate") == 2


def test_every_committed_submission_is_valid():
    names = [row["agent"] for row in submission.load_all()]
    assert len(names) == len(set(names))


def board(html):
    table = re.search(r'<table class="tbl board">.*?</table>', html, re.S).group(0)
    return [[re.sub(r"<[^>]+>", "", c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
            for row in re.findall(r"<tr>(.*?)</tr>", table, re.S)]


def test_leaderboard_keeps_every_reference_score_and_label(reference):
    head, *rows = board(build.v3.world_results())
    columns = build.v3.SHOWN + [("wilson_95", "Wilson 95% interval (correct action)")]
    assert head == ["Agent", "Status"] + [label for _, label in columns]
    for row, (name, agent) in zip(rows, reference.items()):
        assert row == [name, "Reference"] + [build.v3._fmt(key, agent["metrics"][key]) for key, _ in columns]


def test_submissions_appear_on_the_site(good, monkeypatch):
    row = {"agent": "test-agent", "status": "Self-reported", "metrics": submission.score(good)["metrics"]}
    monkeypatch.setattr(submission, "load_all", lambda: [row])
    rows = board(build.v3.world_results())
    assert rows[-1][:2] == ["test-agent", "Self-reported"] and "n/a" in rows[-1]
    assert "| Status | Reference | Reference | Reference | Self-reported |" in build.results_md()
    assert json.loads(build.benchmark_json())["leaderboard"][-1] == row


def test_results_page_links_to_the_guide():
    page = (ROOT / "paymentsbenchmark" / "src" / "pages" / "results.html").read_text("utf-8")
    assert "Submit your agent" in page and "https://github.com/apb-value-guard/apb/blob/main/SUBMITTING.md" in page
    for target in re.findall(r"\]\(((?!https?://|#)[^)]+)\)", GUIDE):
        assert (ROOT / target).exists(), target
