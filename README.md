# docker-tasks

Run commands in running Docker containers via `docker exec`, selected by image name and tag.

`docker-tasks` lists the running containers, matches each container's image and tag against a
YAML file, and runs the configured commands inside every matching container. It runs once and
exits; schedule it with cron or a systemd timer.

A typical use case is dumping every PostgreSQL database into its own Docker volume, so that a
plain file backup of `/var/lib/docker/volumes/` also contains consistent database dumps.

> [!WARNING]
> Every invocation runs the configured commands in **all** matching running containers.

## Installation

Requires Python 3.11 or newer and access to the Docker socket.

```sh
pipx install git+https://github.com/reimundklain/docker-tasks
# or
uv tool install git+https://github.com/reimundklain/docker-tasks
```

On NixOS, use the [flake](#nixos).

## Configuration

Create a `docker-tasks.yml`:

```yaml
images:
  postgres:
    "*":
      - ps aux
    "16.*":
      - /bin/sh -c "pg_dump -U postgres postgres > /var/lib/postgresql/data/db_backup_$(date +%u).sql"

  ubuntu:
    "24.04":
      - echo "exact tag match"
```

- Keys under `images` are image names without the tag, as shown in the `IMAGE` column of
  `docker ps`.
- Keys below an image are tag patterns. `*` matches any characters and `.` is literal. A
  container without a tag is matched as `latest`.
- Commands of **all** matching patterns run, in file order. There is no most-specific-wins.
- Quote every tag pattern. Unquoted keys such as `24.04` or `16` are parsed as numbers and break
  the run.
- Commands are executed without a shell. Wrap redirects, pipes, or `$(...)` in
  `/bin/sh -c "..."`.

## Usage

```sh
docker-tasks --config /etc/docker-tasks.yml
```

| Option            | Default                      | Description                  |
| ----------------- | ---------------------------- | ---------------------------- |
| `-c`, `--config`  | `./docker-tasks.yml`         | Path to the configuration.   |
| `--docker-host`   | `unix://var/run/docker.sock` | Docker daemon to connect to. |
| `-v`, `--verbose` | off                          | Log every checked container. |

Command output is logged line by line, prefixed with the short container ID.

Every command runs even if an earlier one fails. Afterwards `docker-tasks` exits with status 1
if any command exited nonzero, so cron or systemd can report the failure.

To run it periodically, add a cron entry, for example daily at 03:00:

```cron
0 3 * * * /usr/local/bin/docker-tasks --config /etc/docker-tasks.yml
```

### Known limitations

- Images from a registry with a port, such as `registry:5000/app:1.0`, are not matched, because
  the image is split into name and tag at the first `:`.

## NixOS

The flake exports the package as `packages.<system>.default` and a NixOS module as
`nixosModules.default`.

```nix
# flake.nix of the host
inputs.docker-tasks = {
  url = "github:reimundklain/docker-tasks";
  inputs.nixpkgs.follows = "nixpkgs";
};
```

Import `inputs.docker-tasks.nixosModules.default` and configure the service:

```nix
virtualisation.docker.enable = true;

services.docker-tasks = {
  enable = true;
  startAt = "*-*-* 03:00:00";
  settings.images.postgres."16.*" = [
    ''/bin/sh -c "pg_dump -U postgres postgres > /var/lib/postgresql/data/db_backup_$(date +%u).sql"''
  ];
};
```

| Option     | Default              | Description                                            |
| ---------- | -------------------- | ------------------------------------------------------ |
| `enable`   | `false`              | Run docker-tasks periodically.                         |
| `package`  | this flake's package | The docker-tasks package to run.                       |
| `settings` | none, required       | Contents of `docker-tasks.yml` as a Nix attribute set. |
| `startAt`  | `"daily"`            | Schedule in systemd `OnCalendar` format.               |

The module creates a oneshot `docker-tasks.service` running as root, plus a matching timer. Nix
sorts attribute names, so commands of several matching tag patterns run in alphabetical order of
the patterns.

To try the CLI without installing it:

```sh
nix run github:reimundklain/docker-tasks -- --help
```

## Development

The development shell from `flake.nix` provides Python, uv, ruff, and pre-commit.

```sh
direnv allow            # or: nix develop
uv sync
uv run pytest
pre-commit install
make build              # build sdist and wheel into dist/
make publish            # manual fallback: upload the current version to PyPI
```

### Releasing

Pushing a `v*` tag runs `.github/workflows/release.yml`: it runs CI, checks that the tag matches
the version in `pyproject.toml`, publishes to PyPI via trusted publishing, and creates a GitHub
release with the built files.

```sh
uv version --bump patch
git commit -am "chore: bump version to $(uv version --short)"
git tag -a "v$(uv version --short)" -m "v$(uv version --short)"
git push origin main "v$(uv version --short)"
```

## License

BSD
