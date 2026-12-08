{
  inputs = {
    flake-utils.url = "github:numtide/flake-utils";
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs = { self, nixpkgs, flake-utils }:
    {
      nixosModules.default = ./nix/module.nix;
    }
    // flake-utils.lib.eachDefaultSystem (system:
      let
        pythonEnv = pkgs.python314;
        pkgs = import nixpkgs { inherit system; };
     in
      {
        packages.default = pkgs.callPackage ./nix/package.nix { };

        devShells.default = pkgs.mkShell {
          #LD_LIBRARY_PATH="${pkgs.stdenv.cc.cc.lib}/lib/";
          nativeBuildInputs = with pkgs; [
            pythonEnv
            uv
            ruff
            pre-commit
            nodejs
          ];

          # uv-managed Python builds are generic Linux binaries that do not run on NixOS.
          UV_PYTHON_PREFERENCE = "only-system";
          UV_PYTHON_DOWNLOADS = "never";
        };
      });
}
