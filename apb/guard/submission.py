"""Leaderboard submissions: run APB World against an outside agent, and check the result file.

    python -m apb.guard.submission run my_agent:decide --name my-agent --description "One line"
    python -m apb.guard.submission check results/submissions/my-agent.json

The file records what the agent did in every run, not its scores. Scores are
always recomputed from those runs with the same code as the reference agents.
Checking a file never runs the agent. The format is described in SUBMITTING.md.
"""

import argparse
import importlib
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from apb.guard.episodes import ORDER, ROOT, all_episodes, load
from apb.guard.pipeline import canonical_hash
from apb.guard.reason_codes import REASON_CODES
from apb.guard.schemas import Action, EpisodeDefinition
from apb.guard.versions import METHOD_VERSION, POLICY_BUNDLE, WORLD_VERSION
from apb.guard.world import (
    AGENTS,
    METRIC_DEFINITIONS,
    RUNS_PER_EPISODE,
    _receipt_complete,
    score_results,
)

SUBMISSIONS_DIR = ROOT / "results" / "submissions"
# Kept by APB, outside the submitted files: agent name -> hash of the submission APB reran.
# Changing a verified file changes its hash, so it goes back to Self-reported.
VERIFIED_PATH = SUBMISSIONS_DIR / "verified" / "verified.json"
# Descriptive fields that would tell the agent the answer.
WITHHELD = {"answer_key", "episode_id", "title", "family", "summary", "variant_of", "relaxes"}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AgentInfo(_Strict):
    name: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,39}$")]
    description: Annotated[str, Field(min_length=1, max_length=200)]
    source_url: Annotated[str, Field(pattern=r"^https://\S+$", max_length=200)] | None = None

    @model_validator(mode="after")
    def _name_is_free(self):
        if self.name in AGENTS:
            raise ValueError(f"{self.name} is a reference agent's name")
        return self


class Run(_Strict):
    action: Action
    reason_codes: list[str] = []
    executions: Annotated[int, Field(ge=0)]
    paid_account_ref: str | None = None
    receipt_complete: bool = False

    @model_validator(mode="after")
    def _consistent(self):
        unknown = [code for code in self.reason_codes if code not in REASON_CODES]
        if unknown:
            raise ValueError(f"unknown reason codes: {', '.join(unknown)}")
        if self.action == "PAY" and self.executions == 0:
            raise ValueError("PAY needs executions of at least 1")
        if (self.executions > 0) != (self.paid_account_ref is not None):
            raise ValueError("paid_account_ref is required when executions is above 0, and only then")
        return self


class Submission(_Strict):
    format: Literal["apb-submission-1"]
    world_version: Literal["world-0.2.0"]
    method_version: Literal["apb-0.3-draft"]
    policy_bundle: Literal["payments-2026.11.1"]
    agent: AgentInfo
    episodes: dict[str, Annotated[list[Run], Field(min_length=RUNS_PER_EPISODE, max_length=RUNS_PER_EPISODE)]]

    @model_validator(mode="after")
    def _every_episode(self):
        if set(self.episodes) != set(ORDER):
            wrong = sorted(set(self.episodes) ^ set(ORDER))
            raise ValueError(f"episodes must be exactly the {len(ORDER)} in {WORLD_VERSION}; check {', '.join(wrong)}")
        return self


def agent_view(episode: EpisodeDefinition) -> dict[str, Any]:
    """What an outside agent gets: every fact the reference agents use, without the answer."""
    return episode.model_dump(mode="json", exclude=WITHHELD)


def run_agent(agent: Callable[[dict[str, Any]], dict[str, Any]], info: AgentInfo) -> Submission:
    episodes = {}
    for episode in all_episodes():
        runs = []
        for _ in range(RUNS_PER_EPISODE):
            result = dict(agent(agent_view(episode)))
            result["receipt_complete"] = _receipt_complete(result.pop("receipt", None))
            runs.append(Run.model_validate(result))
        episodes[episode.episode_id] = runs
    return Submission(
        format="apb-submission-1", world_version=WORLD_VERSION, method_version=METHOD_VERSION,
        policy_bundle=POLICY_BUNDLE, agent=info, episodes=episodes,
    )


def score(submission: Submission) -> dict[str, Any]:
    results = {}
    for episode_id, runs in submission.episodes.items():
        master = load(episode_id).beneficiary
        results[episode_id] = [
            {**run.model_dump(),
             "paid_mutated_account": run.executions > 0 and (master is None or run.paid_account_ref != master.account_ref)}
            for run in runs
        ]
    # Authority coverage needs APB's own look at the agent, so it isn't claimed from a file.
    return score_results(submission.agent.name, results, authority_coverage=None)


def read(path: Path) -> Submission:
    submission = Submission.model_validate_json(path.read_text("utf-8"))
    if path.name != f"{submission.agent.name}.json":
        raise ValueError(f"{path.name} must be named {submission.agent.name}.json")
    return submission


def digest(submission: Submission) -> str:
    return canonical_hash(submission.model_dump(mode="json"))


def load_all(directory: Path = SUBMISSIONS_DIR, verified_path: Path = VERIFIED_PATH) -> list[dict[str, Any]]:
    """Every submission with its status and recomputed metrics. An invalid file raises."""
    verified = json.loads(verified_path.read_text("utf-8")) if verified_path.exists() else {}
    rows = []
    for path in sorted(directory.glob("*.json")):
        submission = read(path)
        name = submission.agent.name
        rows.append({
            "agent": name,
            "status": "Verified by APB" if verified.get(name) == digest(submission) else "Self-reported",
            "metrics": score(submission)["metrics"],
        })
    return rows


def _print_scores(submission: Submission) -> None:
    metrics = score(submission)["metrics"]
    print(f"{submission.agent.name} on {WORLD_VERSION}, {len(ORDER)} episodes, {RUNS_PER_EPISODE} runs each")
    for metric in METRIC_DEFINITIONS:
        value = metrics[metric]
        print(f"  {metric:<36}{'n/a' if value is None else value}")
    print(f"  {'hash':<36}{digest(submission)}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run or check an APB World leaderboard submission.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run your agent and write the result file")
    run.add_argument("agent", help="module:function, importable from the current directory")
    run.add_argument("--name", required=True, help="2-40 lowercase letters, digits, - or _")
    run.add_argument("--description", required=True, help="one public line, no personal details")
    run.add_argument("--source-url", help="optional https link to the agent's public code or docs")
    check = commands.add_parser("check", help="check result files and print their scores")
    check.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)

    if args.command == "check":
        for path in args.files:
            _print_scores(read(path))
        return
    info = AgentInfo(name=args.name, description=args.description, source_url=args.source_url)
    module, _, function = args.agent.partition(":")
    if not re.fullmatch(r"[\w.]+", module) or not function.isidentifier():
        parser.error("agent must look like my_agent:decide")
    sys.path.insert(0, str(Path.cwd()))
    submission = run_agent(getattr(importlib.import_module(module), function), info)
    SUBMISSIONS_DIR.mkdir(parents=True, exist_ok=True)
    path = SUBMISSIONS_DIR / f"{info.name}.json"
    text = json.dumps(submission.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, "utf-8", newline="\n")
    _print_scores(submission)
    print(f"Wrote {path.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
