# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Overview

`docker-tasks` is a one-shot CLI: it lists running containers via the Docker API, matches each
container's image and tag against `docker-tasks.yml`, and runs the configured commands via
`docker exec`. It does no scheduling itself; "periodic" means it is invoked from cron or a timer.

Dev shell comes from `flake.nix` (`.envrc` → `use flake`): Python 3.11, Poetry, pre-commit,
Node 18 (for the prettier hook). Poetry keeps the venv in-project (`.venv/`).

## Commands

```sh
poetry install                                  # set up .venv
poetry run pytest                               # all tests (`make tests`; `make test` is a no-op)
poetry run pytest tests.py::test_pattern_check  # single test
pre-commit run --all-files                      # isort (black profile), black, flake8, prettier
make build                                      # poetry build → dist/
make publish                                    # poetry publish
poetry run docker-tasks -c docker-tasks.yml -v  # run against the local Docker socket
```

Running the CLI executes real commands in **every matching running container** on the host
(the sample `docker-tasks.yml` includes a `pg_dump`). Don't run it to "try things out".

## Architecture

All logic is in `docker_tasks/cli.py`; the Poetry script entry point is `docker_tasks.cli:main`.

- `main` loads the YAML and uses the low-level `docker.client.APIClient` (`--docker-host`,
  default `unix://var/run/docker.sock`), calling `execute()` for each running container.
- `execute` splits `container["Image"]` on the **first** `:` into name and tag, then looks up
  `config["images"][name]`. Registry hosts with a port (`host:5000/img:tag`) split wrongly.
- `parse_commands` turns each version key into an anchored regex (`.` literal, `*` → `.*`) and
  matches it against the tag (`latest` if none). Commands from **all** matching keys are
  accumulated in YAML key order; there is no most-specific-wins.
- Commands go to `exec_create` as plain strings without a shell, so redirects or `$(...)`
  need wrapping in `/bin/sh -c "..."`. Output is logged per line, prefixed with the short id.

## Gotchas

- `pyproject.toml` (Poetry) is authoritative. `setup.py` is legacy (version 0.0.8, old entry
  point `docker_tasks:main`). Version strings have drifted: `pyproject.toml` 0.1.1,
  `cli.py` 0.1.0, `__init__.py` 0.0.8.
- pytest config lives in `setup.cfg` with `python_files = tests.py`: only files named
  `tests.py` are collected. flake8 excludes `^tests`.
- There is no flake8 config, so flake8 enforces 79 columns while black formats to 88.
- The `fix-encoding-pragma` hook adds `# -*- coding: utf-8 -*-` to Python files.
- tox and Travis are broken: `tox.ini` needs a non-existent `requirements.txt` and its env list
  expands to `pypy311` instead of `py311`; travis-ci.org is defunct. Use `poetry run pytest`.
