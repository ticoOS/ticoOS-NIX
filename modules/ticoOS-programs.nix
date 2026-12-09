{ pkgs, ... }:

let
  ticoOShelp = pkgs.writers.writePython3Bin "ticoOShelp" {
    libraries = [ pkgs.python3Packages.tkinter ];
    flakeIgnore = [ "E" "W" ];
  } (builtins.readFile ../programs/ticoOShelp.py);
in
{
  environment.systemPackages = [
    ticoOShelp
  ];
}

