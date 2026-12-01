# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Overview

`docker-tasks` is a one-shot CLI: it lists running containers via the Docker API, matches each
container's image and tag against `docker-tasks.yml`, and runs the configured commands via
`docker exec`. It does no scheduling itself; "periodic" means it is invoked from cron or a timer.

Dev shell comes from `flake.nix` (`.envrc` → `use flake`): Python 3.14, uv, ruff, pre-commit,
Node (for the prettier hook). uv may only use the shell's Python (`UV_PYTHON_PREFERENCE=only-system`,
`UV_PYTHON_DOWNLOADS=never`), because uv-managed Python builds do not run on NixOS.

## Commands

```sh
uv sync                                         # set up .venv from uv.lock
uv run pytest                                   # all tests (`make tests`; `make test` is a no-op)
uv run pytest tests.py::test_pattern_check      # single test
uv lock --upgrade                               # update locked deps within pyproject bounds
pre-commit run --all-files                      # ruff check --fix, ruff format, prettier
make build                                      # uv build → dist/
make publish                                    # uv publish, current version's files only
uv run docker-tasks -c docker-tasks.yml -v      # run against the local Docker socket
```

Running the CLI executes real commands in **every matching running container** on the host
(the sample `docker-tasks.yml` includes a `pg_dump`). Don't run it to "try things out".

## Architecture

All logic is in `docker_tasks/cli.py`; the script entry point is `docker_tasks.cli:main`.

- `main` loads the YAML and uses the low-level `docker.client.APIClient` (`--docker-host`,
  default `unix://var/run/docker.sock`), calling `execute()` for each running container.
  No `version=` is passed, so docker-py negotiates the daemon's API version.
- `execute` splits `container["Image"]` on the **first** `:` into name and tag, then looks up
  `config["images"][name]`. Registry hosts with a port (`host:5000/img:tag`) split wrongly.
- `parse_commands` turns each version key into an anchored regex (`.` literal, `*` → `.*`) and
  matches it against the tag (`latest` if none). Commands from **all** matching keys are
  accumulated in YAML key order; there is no most-specific-wins.
- Commands go to `exec_create` as plain strings without a shell, so redirects or `$(...)`
  need wrapping in `/bin/sh -c "..."`. Output is logged per line, prefixed with the short id.

## Gotchas

- ruff runs as a `local`/`system` pre-commit hook using the flake's ruff, because the PyPI ruff
  binary does not run on NixOS. ruff 0.17's broad default rule set applies, plus `I` (isort).
- pytest config lives in `pyproject.toml` with `python_files = ["tests.py"]`: only files named
  `tests.py` are collected.
- Packaging uses the `uv_build` backend with a flat layout (`module-root = ""`). Version
  strings have drifted: `pyproject.toml` 0.1.1, `cli.py` 0.1.0, `__init__.py` 0.0.8.
- `dist/` keeps older builds, so `make publish` uploads only `dist/docker_tasks-<version>*`.
