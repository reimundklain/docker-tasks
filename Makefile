.PHONY : build tests publish
.DEFAULT_GOAL := build

DIST_NAME := docker_tasks

build:
	uv build

tests:
	uv run pytest

publish:
	uv publish "dist/$(DIST_NAME)-$$(uv version --short)"*



