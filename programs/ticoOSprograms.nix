{ pkgs, ... }:

let
  ticoOShelp = pkgs.writers.writePython3Bin "ticoOShelp" {
    libraries = [ pkgs.python3Packages.tkinter ];
  } (builtins.readFile ../programs/ticoOShelp.py);

  ticoOSupdate = pkgs.writers.writePython3Bin "ticoOSupdate" {
    libraries = [ pkgs.python3Packages.tkinter ];
  } (builtins.readFile ../programs/ticoOSupdate.py);
in
{
  environment.systemPackages = [
    ticoOShelp
    ticoOSupdate
  ];
}
