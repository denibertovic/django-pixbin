{
  pkgs,
  lib,
  config,
  inputs,
  ...
}: {
  # https://devenv.sh/basics/

  # https://devenv.sh/languages/
  languages.python.enable = true;
  languages.python.version = "3.13";
  languages.python.uv.enable = true;
  # `uv sync` installs the runtime deps plus the dev dependency group, which
  # pulls in the dev extra. Running `uv sync` by hand does the same.
  languages.python.uv.sync.enable = true;
  languages.python.venv.enable = true;
  languages.python.venv.quiet = true;

  enterShell = ''
    echo "##############################################"
    echo "Welcome to the django-pixbin development shell"
    echo "  make lint             ruff lint and format check"
    echo "  make format           auto-fix and reformat"
    echo "  make test             run the test suite"
    echo "  make build            build sdist and wheel"
    echo "##############################################"
  '';

  # https://devenv.sh/tests/
  # Same gates as the pr-checks workflow.
  enterTest = ''
    ruff check .
    ruff format --check .
    pytest
  '';

  # we use .envrc to source that
  dotenv.disableHint = true;

  git-hooks.hooks = {
    ruff = {
      enable = true;
      entry = "ruff check --fix";
    };
    ruff-format = {
      enable = true;
      entry = "ruff format";
    };
    prettier.enable = true;
    djlint = {
      enable = true;
      name = "djlint";
      entry = "djlint . --reformat";
      types = ["html"];
      language = "system";
      pass_filenames = false;
    };
  };

  # See full reference at https://devenv.sh/reference/options/
}
