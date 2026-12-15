# OpenHands PR automation runbook

Two workflows run on pull requests into `main`:

| Workflow | File | What it does |
| --- | --- | --- |
| PR Review by OpenHands | `.github/workflows/pr-review.yml` | Posts an AI code review. Runs when a ready PR is opened, leaves draft, gets the `review-this` label, or requests reviewer `openhands-agent`. |
| OpenHands Test Generation | `.github/workflows/openhands-test-generation.yml` | Generates tests for the PR diff, runs the full test suite inside an isolated Docker sandbox, uploads the generated tests and comments the result on the PR. |
| Automation Self Test | `.github/workflows/automation-self-test.yml` | Runs this repo.s own automation tests (`.github/tests/`) on feature/fix branches and PRs. |

Both PR workflows use `pull_request_target`, so they always execute the workflow
and scripts from the **base branch**. Changes to automation only take effect
after they are merged to `main`; test them with the Automation Self Test first.

## One-time setup

1. Settings > Secrets and variables > Actions > **Secrets**: add `LLM_API_KEY` (OpenAI key).
   Use a dedicated key with a provider-side spending limit.
2. Optional **Variables** (defaults in parentheses):
   `OPENHANDS_LLM_MODEL` (`gpt-5.4-mini`), `OPENHANDS_MAX_INPUT_TOKENS` (`500000`),
   `OPENHANDS_MAX_OUTPUT_TOKENS` (`60000`), `OPENHANDS_MAX_TOTAL_TOKENS` (`560000`),
   `OPENHANDS_MAX_REQUESTS` (`200`), `OPENHANDS_RATE_PER_MINUTE` (`60`),
   `OPENHANDS_SERVER_IMAGE` (pinned digest, see below).
   The token and request limits are enforced per run by the trusted gateway.
3. Create the label `review-this`.

## Security model

- The LLM key is only given to the trusted gateway process on the runner. The
  sandbox gets a short-lived per-run token (masked in logs) and no real credentials.
- PR code is checked out without credentials and only ever executed inside the
  sandbox container as an unprivileged user, on a network that can reach only
  the package proxy allowlist and the gateway.
- Only same-repository, non-draft PRs run. Fork PRs are skipped on purpose,
  because `pull_request_target` exposes secrets.
- Third-party actions are pinned to commit SHAs. The `pr-review` plugin receives
  the LLM key and a write token: review its code before moving its pin.

## Pinned versions (update deliberately)

- OpenHands SDK packages: `OPENHANDS_SDK_VERSION` in the test-generation workflow
  and the pins in `automation-self-test.yml` (keep them equal).
- Sandbox image: pinned by digest. The unpinned `latest-python` tag changed
  between consecutive runs and broke the harness, so do not use it.
  To update: pull the new image, run the Automation Self Test and one real PR,
  then change the digest.
- Actions: resolve a new SHA with
  `git ls-remote https://github.com/actions/checkout refs/tags/v4`.

## Troubleshooting: find the first red step

| Failing step | Usual cause |
| --- | --- |
| Install OpenHands SDK | Version pin does not exist or PyPI outage. |
| Pre-pull pinned sandbox image | Digest removed or ghcr.io unavailable. |
| Configure isolated sandbox network / Verify isolation | Runner is not a GitHub-hosted Ubuntu runner (needs `sudo iptables`). |
| Start trusted LLM gateway | Missing `LLM_API_KEY`, or port in use. |
| Generate and execute tests | Read the log: `sandbox-debug` lines (container setup), `unsupported request field` / `gateway limit exceeded` (gateway), `Environment verification failures` (test environment). |
| Publish test-generation results | Token lacks `pull-requests: write`. |

## Known limits

- A full run uses real LLM tokens (typically a few hundred thousand input tokens).
- The harness runs the repository's **complete** test suite; the repository must
  be able to run its tests headless in the sandbox (no GUI libraries at import time).
- Only GitHub-hosted runners are supported by the network isolation scripts.
