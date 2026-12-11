{ config, lib, pkgs, ... }:
let
  ticoOSupdate = pkgs.writers.writePython3Bin "ticoOSupdate" {
    flakeIgnore = [ "E" "W" ];
    makeWrapperArgs = [
      "--prefix"
      "PATH"
      ":"
      (lib.makeBinPath [
        pkgs.nix
        pkgs.git
        pkgs.util-linux
        pkgs.coreutils
      ])
      "--set"
      "NIXOS_REBUILD"
      "${config.system.build.nixos-rebuild}/bin/nixos-rebuild"
    ];
  } (builtins.readFile ./ticoOSupdate.py);
in
{
  environment.systemPackages = [ ticoOSupdate ];

  systemd.services.ticoos-update = lib.mkIf config.ticoOS.autoUpdate.enable {
    description = "ticoOS automatic update";
    after = [ "network-online.target" ];
    wants = [ "network-online.target" ];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${ticoOSupdate}/bin/ticoOSupdate --yes";
      StandardOutput = "journal";
      StandardError = "journal";
    };
  };

  systemd.timers.ticoos-update = lib.mkIf config.ticoOS.autoUpdate.enable {
    wantedBy = [ "timers.target" ];
    timerConfig = {
      OnCalendar = "weekly";
      RandomizedDelaySec = "1h";
      Persistent = true;
      Unit = "ticoos-update.service";
    };
  };
}
