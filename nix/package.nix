{ lib, python3Packages }:

let
  pyprojectToml = lib.importTOML ../pyproject.toml;
in
python3Packages.buildPythonApplication {
  pname = pyprojectToml.project.name;
  version = pyprojectToml.project.version;
  pyproject = true;

  src = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions [
      ../pyproject.toml
      ../README.rst
      ../docker_tasks
      ../tests.py
    ];
  };

  # The pinned uv_build range rarely matches the nixpkgs version,
  # especially when a consumer sets `inputs.nixpkgs.follows`.
  postPatch = ''
    substituteInPlace pyproject.toml \
      --replace-fail 'uv_build>=0.13.9,<0.14.0' 'uv_build'
  '';

  build-system = [ python3Packages.uv-build ];

  dependencies = with python3Packages; [
    docker
    pyyaml
  ];

  nativeCheckInputs = [ python3Packages.pytestCheckHook ];

  pythonImportsCheck = [ "docker_tasks" ];

  meta = {
    description = pyprojectToml.project.description;
    homepage = "https://github.com/reimundklain/docker_tasks";
    mainProgram = "docker-tasks";
  };
}
