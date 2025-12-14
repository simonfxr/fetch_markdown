{
  description = "fetch-markdown: Fetch a URL and emit Markdown";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-utils,
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs { inherit system; };

        python = pkgs.python3;
        pyproject = builtins.fromTOML (builtins.readFile ./pyproject.toml);

        fetch-markdown = python.pkgs.buildPythonPackage {
          pname = pyproject.project.name;
          version = pyproject.project.version;

          src = self;
          pyproject = true;

          nativeBuildInputs = with python.pkgs; [
            setuptools
            wheel
          ];

          propagatedBuildInputs = with python.pkgs; [
            markdownify
            readabilipy
          ];

          pythonImportsCheck = [ "fetch_markdown" ];
        };
      in
      {
        packages = {
          default = fetch-markdown;
          fetch-markdown = fetch-markdown;
        };

        apps.default = flake-utils.lib.mkApp {
          drv = fetch-markdown;
          exePath = "/bin/fetch-markdown";
        };

        devShells.default = pkgs.mkShell {
          packages = [
            pkgs.uv
            python
          ];
        };
      }
    );
}
