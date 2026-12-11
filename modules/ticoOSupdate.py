import argparse
import os
import pwd
import shutil
import subprocess
import sys

FLAKE_DIR = "/etc/nixos"
REPO_DIR = "/etc/nixos/ticoos"
VERSION_FILE = "/etc/ticoos/version"


def read_version():
    try:
        with open(VERSION_FILE, encoding="utf-8") as handle:
            return handle.read().strip() or "desconhecida"
    except OSError:
        return "desconhecida"


def nixos_version():
    exe = shutil.which("nixos-version")
    if not exe:
        return None
    result = subprocess.run([exe], capture_output=True, text=True, check=False)
    return result.stdout.strip() or None


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ticoOSupdate",
        description="Atualiza o ticoOS a partir do flake local em /etc/nixos.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="compila a nova configuração sem ativá-la",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="não pedir confirmação",
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="volta para a geração anterior do sistema",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="mostra as versões do ticoOS e do NixOS",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    rebuild = os.environ.get("NIXOS_REBUILD", "nixos-rebuild")

    if args.version:
        print("ticoOS: {}".format(read_version()))
        version = nixos_version()
        if version:
            print(version)
        return 0

    if os.geteuid() != 0:
        sys.exit("Use: sudo ticoOSupdate")

    if args.rollback:
        os.execvp(rebuild, [rebuild, "switch", "--rollback"])

    try:
        os.chdir(FLAKE_DIR)
        with open("flake.nix", encoding="utf-8") as handle:
            configured = "ticoos" in handle.read()
    except OSError:
        configured = False
    if not configured:
        sys.exit("Este sistema não está configurado para atualizações.")

    print("Versão atual: {}".format(read_version()))

    if not args.yes:
        reply = input("Atualizar o ticoOS agora? [s/N] ").strip().lower()
        if reply not in ("s", "sim", "y", "yes"):
            print("Cancelado.")
            return 0

    if os.path.isdir(os.path.join(REPO_DIR, ".git")):
        owner = pwd.getpwuid(os.stat(REPO_DIR).st_uid).pw_name
        print("Buscando atualizações do ticoOS...")
        pulled = subprocess.run(
            ["runuser", "-u", owner, "--", "git", "-C", REPO_DIR, "pull", "--ff-only"]
        )
        if pulled.returncode != 0:
            sys.exit("Falha no git pull. Verifique alterações locais ou conflitos.")

    print("Atualizando os inputs do flake...")
    try:
        subprocess.run(
            [
                "nix",
                "--extra-experimental-features",
                "nix-command flakes",
                "flake",
                "update",
                "ticoos",
            ],
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit("Falha ao atualizar o flake: {}".format(exc))

    if args.dry_run:
        subprocess.run([rebuild, "build", "--flake", ".#ticoOS"], check=True)
        print("Dry-run concluído; nada foi ativado.")
        return 0

    subprocess.run([rebuild, "switch", "--flake", ".#ticoOS"], check=True)
    print("Atualização concluída. Nova versão: {}".format(read_version()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
