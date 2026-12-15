"""Guard rails for the production properties of the GitHub workflows.

These read the workflow files as text so they need no extra dependencies.
"""

import re
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github/workflows"
GENERATION = (WORKFLOWS / "openhands-test-generation.yml").read_text(encoding="utf-8")
REVIEW = (WORKFLOWS / "pr-review.yml").read_text(encoding="utf-8")
SELF_TEST = (WORKFLOWS / "automation-self-test.yml").read_text(encoding="utf-8")
PR_WORKFLOWS = {"generation": GENERATION, "review": REVIEW}


def _uses(text):
    return re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", text, flags=re.MULTILINE)


def test_every_action_is_pinned_to_a_full_commit_sha():
    for name, text in {**PR_WORKFLOWS, "self-test": SELF_TEST}.items():
        refs = _uses(text)
        assert refs, name
        for ref in refs:
            assert re.search(r"@[0-9a-f]{40}$", ref), f"{name}: {ref} is not SHA-pinned"


def test_pull_request_target_workflows_skip_forks():
    for name, text in PR_WORKFLOWS.items():
        assert "pull_request_target" in text
        assert "github.event.pull_request.head.repo.full_name == github.repository" in text, name


def test_workflows_default_to_no_permissions_and_scope_the_job():
    for name, text in PR_WORKFLOWS.items():
        assert re.search(r"^permissions:\s*\{\}\s*$", text, flags=re.MULTILINE), name
        assert "pull-requests: write" in text, name


def test_runs_are_serialized_per_pull_request():
    for name, text in PR_WORKFLOWS.items():
        assert "github.event.pull_request.number }}" in text.split("jobs:")[0], name
        assert "cancel-in-progress: true" in text, name


def test_gateway_token_is_masked_before_it_is_exported():
    mask = GENERATION.index('::add-mask::$gateway_token')
    export = GENERATION.index("OH_LLM_GATEWAY_TOKEN=$gateway_token")
    assert mask < export


def test_sandbox_image_and_sdk_are_pinned():
    assert re.search(r"agent-server@sha256:[0-9a-f]{64}", GENERATION)
    assert "latest" not in re.search(r"OPENHANDS_SERVER_IMAGE:.*", GENERATION).group(0)
    assert re.search(r'OPENHANDS_SDK_VERSION: "\d+\.\d+\.\d+"', GENERATION)
    assert "openhands-sdk==1.66.0" in SELF_TEST
    sdk = re.search(r'OPENHANDS_SDK_VERSION: "([\d.]+)"', GENERATION).group(1)
    assert f"openhands-sdk=={sdk}" in SELF_TEST, "self-test and workflow SDK pins differ"


def test_real_llm_key_is_only_given_to_the_gateway_step():
    key_lines = [i for i, line in enumerate(GENERATION.splitlines()) if "secrets.LLM_API_KEY" in line]
    assert len(key_lines) == 1
    start = GENERATION.index("- name: Start trusted LLM gateway")
    end = GENERATION.index("- name: Verify sandbox network isolation")
    assert start < GENERATION.index("secrets.LLM_API_KEY") < end
