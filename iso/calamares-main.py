#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import gettext
import json
import os
import re
import shutil
import subprocess
import traceback

import libcalamares

_ = gettext.translation(
    "calamares-python",
    localedir=libcalamares.utils.gettext_path(),
    languages=libcalamares.utils.gettext_languages(),
    fallback=True,
).gettext


def pretty_name():
    return _("Installing ticoOS.")


status = pretty_name()


def pretty_status_message():
    return status


def _elevated(command):
    if os.geteuid() == 0:
        return command
    return ["pkexec"] + command


def _proxy_environment():
    values = []
    for name in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
        value = os.environ.get(name)
        if value:
            values.append("{}={}".format(name, value))
    if values:
        values.insert(0, "env")
    return values


class NixProgress:
    def __init__(self):
        self._activities = {}
        self._progress = {}
        self._copy_bytes = {}
        self._done = 0
        self._expected = 0
        self._floor = 0.0
        self._floor_done = 0
        self.fraction = 0.0
        self.messages = []

    def handle(self, line):
        line = line.strip()
        if not line:
            return True
        if not line.startswith("@nix "):
            return False
        try:
            message = json.loads(line[5:])
        except (ValueError, json.JSONDecodeError):
            return False
        try:
            action = message.get("action")
            if action == "start":
                self._activities[message["id"]] = message.get("type", 0)
                text = message.get("text", "")
                if text and message.get("level", 5) <= 3:
                    self.messages.append(text)
            elif action == "stop":
                self._activities.pop(message.get("id"), None)
                self._copy_bytes.pop(message.get("id"), None)
            elif action == "result":
                self._on_result(message)
            elif action == "msg":
                if message.get("level", 0) <= 1 and message.get("msg"):
                    self.messages.append(message["msg"])
            self._update()
        except Exception:
            pass
        return True

    def _on_result(self, message):
        activity_id = message.get("id")
        result_type = message.get("type", 0)
        fields = message.get("fields", [])
        activity_type = self._activities.get(activity_id, 0)

        if activity_type == 100 and len(fields) >= 2:
            self._copy_bytes[activity_id] = (fields[0], max(fields[1], 1))
            return

        if result_type != 105 or len(fields) < 2:
            return
        if activity_type not in (103, 104):
            return

        self._progress[activity_id] = (activity_type, fields[0], fields[1])
        done = 0
        expected = 0
        for _, activity_done, activity_expected in self._progress.values():
            done += activity_done
            expected += activity_expected
        self._done = done
        self._expected = expected

    def _update(self):
        if self._expected <= 0:
            return

        total = max(self._expected, 3)
        fraction = self._done / total

        total_bytes = sum(value[1] for value in self._copy_bytes.values())
        done_bytes = sum(value[0] for value in self._copy_bytes.values())
        if total_bytes > 0:
            fraction += (done_bytes / total_bytes) * (len(self._copy_bytes) / total)

        fraction = max(0.0, min(1.0, fraction))

        if fraction >= self._floor:
            self._floor = fraction
            self._floor_done = self._done
        else:
            new_items = self._done - self._floor_done
            remaining = total - self._floor_done
            if remaining > 0 and new_items >= 0:
                fraction = self._floor + (new_items / remaining) * (1.0 - self._floor)
            else:
                fraction = self._floor

        self.fraction = max(self._floor, min(1.0, fraction))


def _total_memory_gib():
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / (1024 * 1024)
    except Exception:
        pass
    return 0.0


REQUIRED_FREE_GIB = 20.0
REQUIRED_RAM_GIB = 2.0


def _check_requirements(root_mount_point):
    try:
        stats = os.statvfs(root_mount_point)
        free_gib = stats.f_bfree * stats.f_frsize / (1024 ** 3)
    except OSError:
        free_gib = None

    if free_gib is not None and free_gib < REQUIRED_FREE_GIB:
        return (
            _("Espaço em disco insuficiente"),
            _(
                "O ticoOS precisa de pelo menos {required:.0f} GiB livres na "
                "partição raiz, mas o destino tem apenas {free:.1f} GiB.\n\n"
                "Aumente a partição raiz (recomendado: 20 GiB ou mais) e "
                "tente novamente."
            ).format(required=REQUIRED_FREE_GIB, free=free_gib),
        )

    memory_gib = _total_memory_gib()
    if memory_gib and memory_gib < REQUIRED_RAM_GIB:
        return (
            _("Memória insuficiente"),
            _(
                "O ticoOS precisa de pelo menos {required:.0f} GiB de RAM para "
                "instalar e compilar os pacotes do sistema, mas esta máquina "
                "tem {free:.1f} GiB.\n\n"
                "Aumente a memória da máquina virtual ou use um computador com "
                "mais RAM."
            ).format(required=REQUIRED_RAM_GIB, free=memory_gib),
        )

    return None


def _detect_gpu():
    try:
        output = subprocess.check_output(
            ["lspci", "-nn"],
            stderr=subprocess.DEVNULL,
            text=True,
            errors="replace",
        ).lower()
    except Exception:
        return "auto"

    vendors = set()
    for line in output.splitlines():
        if not any(key in line for key in ("vga", "3d controller", "display controller")):
            continue
        match = re.search(r"\[([0-9a-f]{4}):[0-9a-f]{4}\]", line)
        if match:
            vendors.add(match.group(1))

    # Virtual/emulated display adapters: bochs/stdvga (1234), virtio (1af4),
    # qxl (1b36), VMware (15ad), VirtualBox (80ee), Cirrus (1013), Hyper-V (1414).
    if vendors & {"1234", "1af4", "1b36", "15ad", "80ee", "1013", "1414"}:
        return "vm"
    if "10de" in vendors:
        return "nvidia" if libcalamares.globalstorage.value("nixos_allow_unfree") else "nouveau"
    if vendors & {"1002", "1022"}:
        return "amd"
    if "8086" in vendors:
        return "intel"
    return "auto"


def _gpu_module(gpu):
    if gpu == "nvidia":
        return """{ lib, ... }: {
  ticoOS.gpu = "nvidia";
  nixpkgs.config.allowUnfree = true;
  hardware.graphics.enable = true;
  services.xserver.videoDrivers = [ "nvidia" ];
  hardware.nvidia = {
    modesetting.enable = true;
    nvidiaSettings = true;
    open = lib.mkDefault false;
  };
  boot.kernelParams = [ "nvidia-drm.modeset=1" ];
}
"""
    if gpu == "amd":
        return """{ ... }: {
  ticoOS.gpu = "amd";
  hardware.graphics.enable = true;
  services.xserver.videoDrivers = [ "amdgpu" ];
}
"""
    if gpu == "intel":
        return """{ ... }: {
  ticoOS.gpu = "intel";
  hardware.graphics.enable = true;
  services.xserver.videoDrivers = [ "modesetting" ];
}
"""
    if gpu == "vm":
        return """{ ... }: {
  ticoOS.gpu = "vm";
  hardware.graphics.enable = true;
  services.xserver.videoDrivers = [ "modesetting" ];
}
"""
    if gpu == "nouveau":
        return """{ ... }: {
  ticoOS.gpu = "nouveau";
  hardware.graphics.enable = true;
}
"""
    return """{ ... }: {
  ticoOS.gpu = "auto";
  hardware.graphics.enable = true;
}
"""


def _boot_module(firmware_type, boot_device, root_is_btrfs):
    if firmware_type == "efi":
        return """{ ... }: {
  boot.loader.systemd-boot.enable = true;
  boot.loader.efi.canTouchEfiVariables = true;
}
"""

    if boot_device and boot_device != "nodev":
        text = (
            "{ ... }: {\n"
            "  boot.loader.grub.enable = true;\n"
            '  boot.loader.grub.device = "' + boot_device + '";\n'
            "  boot.loader.grub.useOSProber = true;\n"
        )
        if root_is_btrfs:
            text += '  boot.loader.grub.fsIdentifier = "provided";\n'
        return text + "}\n"

    return """{ ... }: {
  boot.loader.grub.enable = false;
}
"""


def _write(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _nix_string(value):
    return json.dumps(value, ensure_ascii=False)


def _read_lines(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return [line.strip() for line in handle if line.strip()]
    except OSError:
        return []


def _read_inputs():
    pairs = []
    for line in _read_lines("/etc/ticoos/inputs"):
        parts = line.split(None, 1)
        if len(parts) == 2:
            pairs.append((parts[0], parts[1]))
    return pairs


def _seed_target_store(root_mount_point):
    """Copia o closure pré-buildado da ISO para o store de destino.

    Assim o nixos-install apenas copia disco->disco (sem compilar nem baixar),
    reduzindo drasticamente o uso de RAM e permitindo instalação offline.
    """
    global status

    paths = _read_lines("/etc/ticoos/reference")
    paths += _read_lines("/etc/ticoos/build-deps")
    paths += [path for _, path in _read_inputs()]
    if not paths:
        libcalamares.utils.debug("ticoOS: nenhum closure pré-instalado na ISO")
        return

    status = _("Pré-instalando pacotes do sistema")
    libcalamares.utils.debug(
        "ticoOS: pré-carregando {} caminhos no store de destino".format(len(paths))
    )
    command = _elevated(
        _proxy_environment()
        + [
            "nix",
            "--extra-experimental-features",
            "nix-command flakes",
            "copy",
            "--no-check-sigs",
            "--to",
            "local?root=" + root_mount_point,
        ]
        + paths
    )
    try:
        subprocess.run(
            command,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        output = getattr(exc, "output", b"") or b""
        libcalamares.utils.debug(
            "ticoOS: pré-carga ignorada: {}".format(
                output.decode("utf-8", errors="replace")
            )
        )


def _install(root_mount_point):
    global status

    nixos_directory = os.path.join(root_mount_point, "etc", "nixos")

    status = _("Generating hardware configuration")
    libcalamares.job.setprogress(0.03)
    subprocess.check_output(
        _elevated(["nixos-generate-config", "--root", root_mount_point]),
        stderr=subprocess.STDOUT,
    )

    status = _("Writing ticoOS local configuration")
    libcalamares.job.setprogress(0.06)
    os.makedirs(nixos_directory, exist_ok=True)

    gs = libcalamares.globalstorage
    username = gs.value("username") or "tico"
    fullname = gs.value("fullname") or username
    hostname = gs.value("hostname") or "ticoOS"
    firmware_type = gs.value("firmwareType") or "bios"
    boot_loader = gs.value("bootLoader") or {}
    boot_device = boot_loader.get("installPath") if isinstance(boot_loader, dict) else None
    partitions = gs.value("partitions") or []
    root_is_btrfs = any(
        partition.get("mountPoint") == "/" and partition.get("fs") == "btrfs"
        for partition in partitions
    )
    gpu = _detect_gpu()

    bundle_directory = "/etc/ticoos/distro"
    if not os.path.isdir(bundle_directory):
        return (
            _("Configuração do ticoOS não encontrada"),
            _(
                "O instalador não encontrou {path}. A ISO pode estar incompleta."
            ).format(path=bundle_directory),
        )

    status = _("Copying ticoOS configuration")
    libcalamares.job.setprogress(0.07)
    for name in ("home.nix", "system.nix", "splash.nix", "flake.lock", "VERSION"):
        target = os.path.join(nixos_directory, name)
        shutil.copyfile(os.path.join(bundle_directory, name), target)
        os.chmod(target, 0o644)
    modules_target = os.path.join(nixos_directory, "modules")
    shutil.copytree(
        os.path.join(bundle_directory, "modules"),
        modules_target,
        copy_function=shutil.copyfile,
        dirs_exist_ok=True,
    )
    for current, directories, files in os.walk(modules_target):
        for directory in directories:
            os.chmod(os.path.join(current, directory), 0o755)
        for filename in files:
            os.chmod(os.path.join(current, filename), 0o644)

    _write(
        os.path.join(nixos_directory, "flake.nix"),
        '''{
  description = "ticoOS - configuracao local";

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

  outputs = { self, nixpkgs, home-manager, ... }@inputs:
    let
      mkSystem = { modules ? [ ] }: nixpkgs.lib.nixosSystem {
        system = "x86_64-linux";
        specialArgs = { inherit inputs; };
        modules = [ self.nixosModules.default ] ++ modules;
      };
    in
    {
      nixosModules.default = ./modules/default.nix;
      lib.mkSystem = mkSystem;
      nixosConfigurations.ticoOS = mkSystem { modules = [ ./configuration.nix ]; };
      homeConfigurations.tico = home-manager.lib.homeManagerConfiguration {
        pkgs = nixpkgs.legacyPackages.x86_64-linux;
        extraSpecialArgs = { inherit inputs; };
        modules = [
          ./home.nix
          inputs.nixvim.homeManagerModules.nixvim
        ];
      };
    };
}
''',
    )

    _write(
        os.path.join(nixos_directory, "configuration.nix"),
        '''{{ ... }}: {{
  imports = [
    ./hardware-configuration.nix
    ./boot.nix
    ./hostname.nix
    ./gpu.nix
  ];
  ticoOS.username = {};
  ticoOS.fullname = {};
  ticoOS.autoUpdate.enable = false;
}}
'''.format(_nix_string(username), _nix_string(fullname)),
    )
    _write(
        os.path.join(nixos_directory, "hostname.nix"),
        '{{ ... }}: {{\n  networking.hostName = {};\n}}\n'.format(
            _nix_string(hostname)
        ),
    )
    _write(
        os.path.join(nixos_directory, "boot.nix"),
        _boot_module(firmware_type, boot_device, root_is_btrfs),
    )
    _write(
        os.path.join(nixos_directory, "gpu.nix"),
        _gpu_module(gpu),
    )

    libcalamares.utils.debug(
        "ticoOS: firmware={} boot_device={} gpu={} user={}".format(
            firmware_type, boot_device, gpu, username
        )
    )

    requirement_error = _check_requirements(root_mount_point)
    if requirement_error:
        return requirement_error

    _seed_target_store(root_mount_point)

    status = _("Installing ticoOS")
    libcalamares.job.setprogress(0.1)

    install_options = [
        "--option",
        "build-dir",
        "/nix/var/nix/builds",
        "--option",
        "fallback",
        "true",
    ]
    memory_gib = _total_memory_gib()
    if memory_gib < 7.5:
        install_options.extend(
            [
                "--option",
                "max-jobs",
                "1",
                "--option",
                "cores",
                "1",
            ]
        )
    libcalamares.utils.debug(
        "ticoOS: memory={:.1f} GiB low_memory={}".format(memory_gib, memory_gib < 7.5)
    )

    # Resolve every flake input from the closure embutido na ISO, sem rede.
    input_overrides = []
    for name, path in _read_inputs():
        input_overrides.extend(["--override-input", name, "path:" + path])
    libcalamares.utils.debug(
        "ticoOS: override de inputs: {}".format(
            ", ".join(name for name, _ in _read_inputs())
        )
    )

    command = _elevated(
        _proxy_environment()
        + [
            "nixos-install",
            "--flake",
            nixos_directory + "#ticoOS",
            "--root",
            root_mount_point,
            "--no-root-passwd",
            "--log-format",
            "internal-json",
        ]
        + install_options
        + input_overrides
    )

    progress = NixProgress()
    output = []
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    for raw_line in iter(process.stdout.readline, b""):
        line = raw_line.decode("utf-8", errors="replace")
        if progress.handle(line):
            for message in progress.messages:
                output.append(message + "\n")
                libcalamares.utils.debug("nixos-install: {}".format(message))
            progress.messages.clear()
        else:
            output.append(line)
            libcalamares.utils.debug("nixos-install: {}".format(line.rstrip()))
        libcalamares.job.setprogress(0.1 + progress.fraction * 0.9)

    exit_code = process.wait()
    if exit_code != 0:
        return (_("nixos-install failed"), "".join(output))

    libcalamares.job.setprogress(1.0)
    return None


def run():
    try:
        root_mount_point = libcalamares.globalstorage.value("rootMountPoint")
        if not root_mount_point:
            raise RuntimeError("rootMountPoint was not provided by Calamares")
        return _install(root_mount_point)
    except Exception:
        details = traceback.format_exc()
        libcalamares.utils.error(details)
        return (_("ticoOS installation failed"), details)
