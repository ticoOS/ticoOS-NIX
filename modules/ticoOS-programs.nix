{ pkgs, ... }:

let
  ticoOShelp = pkgs.writers.writePython3Bin "ticoOShelp" {
    libraries = [ pkgs.python3Packages.tkinter ];
    flakeIgnore = [ "E" "W" ];
  } (builtins.readFile ./ticoOShelp.py);
in
{
  environment.systemPackages = [
    ticoOShelp
  ];
}

