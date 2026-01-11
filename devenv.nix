{
  pkgs,
  lib,
  config,
  inputs,
  ...
}: {
  # https://devenv.sh/basics/

  # https://devenv.sh/packages/
  packages = [
    pkgs.watchman
    pkgs.openssl
    pkgs.pkg-config
  ];

  enterShell = ''
    echo "##############################################"
    echo "Welcome to your development shell...";
    echo "##############################################"
  '';

  # https://devenv.sh/tests/
  enterTest = ''
  '';

  # we use .envrc to source that
  dotenv.disableHint = true;

  # https://devenv.sh/services/

  # https://devenv.sh/languages/
  # languages.nix.enable = true;
  languages.python.enable = true;
  languages.python.version = "3.13";
  languages.python.uv.enable = true;
  languages.python.venv.enable = true;
  languages.python.venv.quiet = true;

  process.managers.process-compose = {
    # Uncomment this if you DON'T need the Terminal UI and just
    # want a log stream. Otherwise keep it commented and use
    # "make logs" instead. Both aproaches are more usable for copy pasting
    # logs than the TUI's Ctr+S approach ... especially if we disable json logging.
    # tui.enable = false;
    settings = {
      log_configuration = {
        fields_order = ["process" "level" "message"];
        no_metadata = false;
        no_color = true;
        flush_each_line = true;
        disable_json = true;
      };
    };
  };

  git-hooks.hooks = {
    ruff.enable = true;
    ruff-format.enable = true;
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
  #
  # See full reference at https://devenv.sh/reference/options/
}
