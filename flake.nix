{
  description = "Configuracao centralizada do ticoOS NIX";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    home-manager = {
      url = "github:nix-community/home-manager/master";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    nixvim = {
      url = "github:nix-community/nixvim";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = {
    self,
    nixpkgs,
    home-manager,
    ...
  } @ inputs: let
    lib = nixpkgs.lib;

    mkSystem = {modules ? []}:
      nixpkgs.lib.nixosSystem {
        system = "x86_64-linux";
        specialArgs = {inherit inputs;};
        modules = [self.nixosModules.default] ++ modules;
      };

    dev = mkSystem {modules = [./hosts/ticoOS/local.nix];};
    vm = mkSystem {modules = [./vm.nix];};
    vmHeadless = mkSystem {
      modules = [
        ./vm.nix
        {ticoOS.vm.headless = true;}
      ];
    };

    iso = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      specialArgs = {inherit inputs;};
      modules = [
        ./iso/configuration.nix
        ./system.nix
      ];
    };

    hasIso = builtins.pathExists ./iso/configuration.nix;
    isoPackage = iso.config.system.build.isoImage;
    vmPackage = vm.config.system.build.vm;
    vmHeadlessPackage = vmHeadless.config.system.build.vm;

    pkgs = nixpkgs.legacyPackages.x86_64-linux;
    noCtx = builtins.unsafeDiscardStringContext;
    checks =
      {
        eval-dev = pkgs.runCommand "check-eval-ticoOS-dev" {} ''
          test -n '${noCtx dev.config.system.build.toplevel.drvPath}'
          touch $out
        '';
        eval-vm = pkgs.runCommand "check-eval-ticoOS-vm" {} ''
          test -n '${noCtx vm.config.system.build.vm.drvPath}'
          touch $out
        '';
      }
      // lib.optionalAttrs hasIso {
        eval-iso = pkgs.runCommand "check-eval-ticoOS-iso" {} ''
          test -n '${noCtx isoPackage.drvPath}'
          touch $out
        '';
      };
  in {
    nixosModules.default = ./modules/default.nix;

    lib.mkSystem = mkSystem;

    nixosConfigurations =
      {
        ticoOS-dev = dev;
      }
      // lib.optionalAttrs hasIso {
        ticoOS-iso = iso;
      };

    packages.x86_64-linux =
      {
        vm = vmPackage;
        vm-headless = vmHeadlessPackage;
      }
      // lib.optionalAttrs hasIso {
        default = isoPackage;
        iso = isoPackage;
      };

    checks.x86_64-linux = checks;

    formatter.x86_64-linux = pkgs.alejandra;

    homeConfigurations.tico = home-manager.lib.homeManagerConfiguration {
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      extraSpecialArgs = {inherit inputs;};
      modules = [
        ./home.nix
        inputs.nixvim.homeManagerModules.nixvim
      ];
    };
  };
}
