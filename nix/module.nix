{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.services.docker-tasks;
  settingsFormat = pkgs.formats.yaml { };
  configFile = settingsFormat.generate "docker-tasks.yml" cfg.settings;
in
{
  options.services.docker-tasks = {
    enable = lib.mkEnableOption "periodic docker-tasks runs";

    package = lib.mkOption {
      type = lib.types.package;
      default = pkgs.callPackage ./package.nix { };
      defaultText = lib.literalMD "the `docker-tasks` package of this flake";
      description = "The docker-tasks package to run.";
    };

    settings = lib.mkOption {
      type = settingsFormat.type;
      description = "Contents of `docker-tasks.yml`.";
      example = {
        images.postgres."*" = [
          ''/bin/sh -c "pg_dump -U postgres postgres > /var/lib/postgresql/data/db_backup.sql"''
        ];
      };
    };

    startAt = lib.mkOption {
      type = with lib.types; either str (listOf str);
      default = "daily";
      description = "When to run, in systemd.time(7) `OnCalendar` format.";
    };
  };

  config = lib.mkIf cfg.enable {
    systemd.services.docker-tasks = {
      description = "Run docker-tasks in matching containers";
      requires = [ "docker.service" ];
      after = [ "docker.service" ];
      inherit (cfg) startAt;
      serviceConfig = {
        Type = "oneshot";
        ExecStart = "${lib.getExe cfg.package} --config ${configFile}";
      };
    };
  };
}
