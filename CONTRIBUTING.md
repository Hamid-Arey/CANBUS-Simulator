# Contributing

Create a branch from the team's current default branch, for example `git switch -c feature/telemetry-improvement`. Keep changes focused. Treat config values, DBC layouts, receiver examples and generated protocol documentation as part of the same interface.

```sh
python -m pip install -r requirements-dev.txt
python -m ruff format .
python -m ruff check .
python -m scripts.generate_protocol --check
python -m pytest
```

Use deterministic tests for model and timing changes. When changing the DBC or default rates, run `python -m scripts.generate_protocol` and include the regenerated document. Document changes to CLI flags, simulated warning behavior and dashboard integration.

Open a pull request with the behavior change, verification results and any wire incompatibilities. Reviewers should check units, signedness, fault and stale-message behavior, and platform assumptions. Hardware verification belongs on an isolated bench. Licensing is pending a team decision.
