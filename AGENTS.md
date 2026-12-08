# AGENTS.md

This file provides guidance to AI coding agents when working with code in this repository.

## Overview

`docker-tasks` is a one-shot CLI: it lists running containers via the Docker API, matches each
container's image and tag against `docker-tasks.yml`, and runs the configured commands via
`docker exec`. It does no scheduling itself; "periodic" means it is invoked from cron or a timer.

Dev shell comes from `flake.nix` (`.envrc` → `use flake`): Python 3.14, uv, ruff, pre-commit.
uv may only use the shell's Python (`UV_PYTHON_PREFERENCE=only-system`,
`UV_PYTHON_DOWNLOADS=never`), because uv-managed Python builds do not run on NixOS.
The flake also exports `packages.<system>.default` and `nixosModules.default` (see [Nix](#nix)).

## Commands

```sh
uv sync                                         # set up .venv from uv.lock
uv run pytest                                   # all tests (`make tests`)
uv run pytest tests.py::test_pattern_check      # single test
uv lock --upgrade                               # update locked deps within pyproject bounds
pre-commit run --all-files                      # ruff check --fix, ruff format
make build                                      # uv build → dist/
make publish                                    # uv publish, current version's files only
nix build                                       # Nix package, runs tests.py in checkPhase
nix flake check                                 # evaluate all flake outputs
uv run docker-tasks -c docker-tasks.yml -v      # run against the local Docker socket
```

CI (`.github/workflows/ci.yml`) runs `nix flake check`, `nix build` (`flake check` only evaluates
the package, it does not build or test it) and all pre-commit hooks in the dev shell.
Pushing a `v*` tag runs `release.yml`: CI, tag == `pyproject.toml` version check, `uv publish`
via PyPI trusted publishing (environment `pypi`), then a GitHub release with `dist/*`.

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
  accumulated in YAML key order; there is no most-specific-wins. Keys must be strings:
  unquoted `14.04` or `16` load as numbers and crash on `k.replace`.
- Commands go to `exec_create` as plain strings without a shell, so redirects or `$(...)`
  need wrapping in `/bin/sh -c "..."`. Output is logged per line, prefixed with the short id.
- `run_command` checks each exec's `ExitCode` via `exec_inspect` (`None` counts as failure).
  All commands still run; `main` returns 1 if any failed, so cron/systemd see the failure.

## Nix

- `nix/package.nix` builds with nixpkgs' `python3Packages`, not `uv.lock`, so pyproject lower
  bounds must be satisfiable by nixpkgs. Name and version are read from `pyproject.toml`.
  `postPatch` strips the literal `uv_build` range with `--replace-fail`; keep both in sync.
  The source is a `lib.fileset` allowlist: add new build-relevant files there.
- `nix/module.nix` provides `services.docker-tasks.{enable,package,settings,startAt}`. `settings`
  becomes YAML via `pkgs.formats.yaml` (attribute names sorted, so command order is
  alphabetical); a oneshot root service requires `docker.service`, `startAt` adds the timer.
- Flakes only see git-tracked files: `git add -N` new files before `nix build`.

## Gotchas

- ruff runs as a `local`/`system` pre-commit hook using the flake's ruff, because the PyPI ruff
  binary does not run on NixOS. ruff 0.17's broad default rule set applies, plus `I` (isort).
- pytest config lives in `pyproject.toml` with `python_files = ["tests.py"]`: only files named
  `tests.py` are collected.
- Packaging uses the `uv_build` backend with a flat layout (`module-root = ""`). The version
  lives only in `pyproject.toml`; bump it with `uv version --bump <part>`. PyPI already has 0.1.1.
- `dist/` keeps older builds, so `make publish` uploads only `dist/docker_tasks-<version>*`.
