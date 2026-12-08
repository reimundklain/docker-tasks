def test_pattern_check():
    from docker_tasks.cli import parse_commands

    app = {"*": ["a"], "9.*": ["b", "c"], "9.8": ["d"]}
    commands = []
    parse_commands(app, "9.7", commands)
    assert ["a", "b", "c"] == sorted(commands)


class FakeDockerClient:
    def __init__(self, exit_codes):
        self.exit_codes = exit_codes
        self.executed = []

    def containers(self):
        return [{"Id": "a" * 64, "Image": "postgres:16.4", "Names": ["/db"]}]

    def exec_create(self, container, cmd):
        return {"Id": cmd}

    def exec_start(self, exec_id, stream):
        self.executed.append(exec_id["Id"])
        return iter([b"output line\n"])

    def exec_inspect(self, exec_id):
        return {"ExitCode": self.exit_codes[exec_id["Id"]]}


POSTGRES_CONFIG = {"images": {"postgres": {"*": ["first", "second", "third"]}}}


def test_execute_counts_failed_commands_and_runs_the_rest():
    from docker_tasks.cli import execute

    client = FakeDockerClient({"first": 0, "second": 2, "third": 0})
    container = client.containers()[0]

    failures = execute(client, POSTGRES_CONFIG, container)

    assert failures == 1
    assert client.executed == ["first", "second", "third"]


def test_execute_treats_unknown_exit_code_as_failure():
    from docker_tasks.cli import execute

    client = FakeDockerClient({"first": 0, "second": None, "third": 0})
    container = client.containers()[0]

    assert execute(client, POSTGRES_CONFIG, container) == 1


def run_main(monkeypatch, tmp_path, exit_codes):
    import yaml

    from docker_tasks import cli

    config_path = tmp_path / "docker-tasks.yml"
    config_path.write_text(yaml.safe_dump(POSTGRES_CONFIG))
    monkeypatch.setattr("sys.argv", ["docker-tasks", "-c", str(config_path)])
    monkeypatch.setattr(cli, "APIClient", lambda host: FakeDockerClient(exit_codes))
    return cli.main()


def test_main_exits_nonzero_when_a_command_fails(monkeypatch, tmp_path):
    exit_codes = {"first": 0, "second": 1, "third": 0}

    assert run_main(monkeypatch, tmp_path, exit_codes) == 1


def test_main_exits_zero_when_all_commands_succeed(monkeypatch, tmp_path):
    exit_codes = {"first": 0, "second": 0, "third": 0}

    assert run_main(monkeypatch, tmp_path, exit_codes) == 0
