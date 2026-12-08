import argparse
import logging
import re
import sys

import yaml
from docker.client import APIClient

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(message)s")


def main():
    args = parse_args()
    setup(args)
    with open(args.config) as fd:
        config = yaml.safe_load(fd.read())
    c = APIClient(args.docker_host)
    failures = sum(execute(c, config, container) for container in c.containers())
    if failures:
        log.error(f"{failures} command(s) failed")
        return 1
    return 0


def setup(args):
    if args.verbose:
        log.setLevel(logging.DEBUG)


def execute(c, config, container):
    """
    Execute via docker exec

    :param c: docker client
    :param config: config dict
    :param container: container dict
    :return: number of failed commands
    """
    cid = container["Id"]
    sid = cid[:12]
    image = container["Image"]
    names = ", ".join([n.replace("/", "") for n in container["Names"]])
    version = None
    commands = []
    if ":" in image:
        image, version = container["Image"].split(":", 1)

    app = config.get("images").get(image)
    if not app:
        log.debug(
            f"{sid}: image: '{image}' version: '{version}' name: '{names}' command: 'None'"
        )
        return 0

    parse_commands(app, version, commands)

    failures = 0
    for command in commands:
        log.debug(f"{sid}: image: '{image}' version: '{version}' names: '{names}'")
        log.debug(f"{sid}: command: '{command}'")
        if not run_command(c, cid, command):
            failures += 1
    return failures


def run_command(c, cid, command):
    """
    Run one command via docker exec, stream its output and check its exit code

    :param c: docker client
    :param cid: container id
    :param command: command string
    :return: True if the command exited with 0
    """
    sid = cid[:12]
    e = c.exec_create(cid, command)
    for o in c.exec_start(e, stream=True):
        for l in o.splitlines():
            log.info("{}: {}".format(sid, l.decode("utf-8")))

    exit_code = c.exec_inspect(e)["ExitCode"]
    if exit_code == 0:
        return True
    log.error(f"{sid}: command '{command}' failed with exit code {exit_code}")
    return False


def parse_commands(container, version, commands):
    """
    Parse commands by pattern and versions

    :param container:
    :param version:
    :param commands:
    :return:
    """
    for k in container:
        p = "^{}$".format(k.replace(".", r"\.").replace("*", ".*"))
        match = re.search(p, version or "latest")
        if match:
            commands += container.get(k)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-c",
        "--config",
        default="./docker-tasks.yml",
        help="Config yaml. Default (docker-tasks.yml)",
    )
    parser.add_argument(
        "--docker-host",
        default="unix://var/run/docker.sock",
        help="Docker host. Default (unix://var/run/docker.sock)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Increase output verbosity"
    )
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
