{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    flake-parts.url = "github:hercules-ci/flake-parts";
    treefmt-nix.url = "github:numtide/treefmt-nix";
  };

  outputs =
    inputs:
    inputs.flake-parts.lib.mkFlake { inherit inputs; } {
      systems = [
        "x86_64-linux"
        "aarch64-darwin"
      ];

      imports = [
        inputs.treefmt-nix.flakeModule
      ];

      perSystem =
        {
          pkgs,
          ...
        }:
        let
          python = pkgs.python315;
          pype = python.pkgs.buildPythonApplication {
            pname = "pype-bin";
            version = "0.1.2";
            pyproject = true;
            src = ./.;
            build-system = [ python.pkgs.hatchling ];
            dependencies = [ python.pkgs.jinja2 ];
            meta.mainProgram = "pype";
          };
        in
        {
          packages = {
            inherit pype;
            default = pype;
          };

          devShells.default = pkgs.mkShell {
            packages = [
              python
              pkgs.uv
            ];
          };

          treefmt = {
            projectRootFile = "flake.nix";
            programs.nixfmt.enable = true;
            programs.ruff-check.enable = true;
            programs.ruff-format.enable = true;
          };
        };
    };
}
