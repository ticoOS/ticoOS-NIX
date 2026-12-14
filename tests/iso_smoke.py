#!/usr/bin/env python3
"""Sobe a ISO do ticoOS e valida a sessão live e o Calamares via QEMU Guest Agent.

Uso:
    tests/iso_smoke.py [--iso CAMINHO] [--timeout SEGUNDOS] [--keep]

Sem --iso, constrói o pacote .#iso do flake.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))

import harness
from qga import QGAError, wait_for_agent

PASSADO = 0
FALHA = 1

HYPRLAND = (
    'for p in /proc/[0-9]*; do { IFS= read -r c < "$p/comm"; } 2>/dev/null || continue; '
    'case "$c" in *yprland*) exit 0;; esac; done; exit 1'
)
CALAMARES = (
    'for p in /proc/[0-9]*; do { IFS= read -r c < "$p/comm"; } 2>/dev/null || continue; '
    'case "$c" in *calamares*) exit 0;; esac; done; exit 1'
)


def sh(agent, script, timeout=60.0):
    return agent.run("/bin/sh", ["-c", script], timeout=timeout)


def tail(path, lines=40):
    try:
        with open(path, "rb") as handle:
            data = handle.read().splitlines()
    except OSError:
        return ""
    return b"\n".join(data[-lines:]).decode(errors="replace")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iso", help="caminho da ISO (sem --iso, constrói .#iso)")
    parser.add_argument("--timeout", type=float, default=420.0)
    parser.add_argument("--memory-mb", type=int, default=6144)
    parser.add_argument("--smp", type=int, default=4)
    parser.add_argument("--keep", action="store_true", help="mantém o diretório temporário com log/captura")
    args = parser.parse_args()

    iso = args.iso
    if iso is None:
        print("construindo .#iso ...")
        iso = harness.nix_build(".#iso")
    iso = harness.resolve_iso(iso)

    tempdir = tempfile.mkdtemp(prefix="ticoos-iso-smoke-")
    qmp_path = os.path.join(tempdir, "qmp.sock")
    qga_path = os.path.join(tempdir, "qga.sock")
    log_path = os.path.join(tempdir, "qemu.log")
    shot_path = os.path.join(tempdir, "tela.ppm")
    log = open(log_path, "wb")

    qemu_args = [
        harness.find_qemu(),
        *harness.accel_args(),
        "-m",
        str(args.memory_mb),
        "-smp",
        str(args.smp),
        "-cdrom",
        iso,
        "-boot",
        "d",
        "-display",
        "none",
        "-vga",
        "std",
        "-no-reboot",
        "-qmp",
        "unix:%s,server=on,wait=off" % qmp_path,
        *harness.qga_args(qga_path),
    ]

    proc = subprocess.Popen(
        qemu_args,
        cwd=tempdir,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
    )

    agent = None
    ok = False
    try:
        print("aguardando o QEMU Guest Agent (sessão live) ...")
        agent = wait_for_agent(qga_path, timeout=min(args.timeout, 300.0))

        code, out, _ = sh(agent, 'test -f /etc/ticoos/distro/home.nix')
        if code != 0:
            print("FALHA: /etc/ticoos/distro/home.nix não existe na ISO")
            return FALHA
        print("ok: bundle de configuração presente")

        code, out, err = sh(
            agent,
            'f=/etc/ticoos/distro/VERSION; if [ -e "$f" ]; then v=$(<"$f"); printf "%s" "$v"; '
            "else exit 3; fi",
        )
        versao = out.decode(errors="replace").strip()
        esperado = harness.read_version()
        if code == 3:
            print("aviso: ISO sem /etc/ticoos/distro/VERSION (artefato antigo); pulando versão")
        elif code != 0 or versao != esperado:
            print("FALHA: /etc/ticoos/distro/VERSION = %r (esperado %r)" % (versao, esperado))
            return FALHA
        else:
            print("ok: versão embutida na ISO = %s" % versao)

        code, out, _ = sh(agent, '/run/current-system/sw/bin/systemctl is-system-running 2>/dev/null || true')
        print("info: systemctl is-system-running = %s" % out.decode(errors="replace").strip())

        deadline = time.monotonic() + args.timeout
        hyprland = False
        calamares = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                print("FALHA: QEMU encerrou antes do fim (exit %s)" % proc.returncode)
                print(tail(log_path))
                return FALHA
            if not hyprland:
                code, _, _ = sh(agent, HYPRLAND)
                if code == 0:
                    hyprland = True
                    print("ok: sessão Hyprland iniciada")
            if not calamares:
                code, _, _ = sh(agent, CALAMARES)
                if code == 0:
                    calamares = True
                    print("ok: Calamares iniciado")
            if hyprland and calamares:
                break
            time.sleep(5)

        try:
            harness.qmp_command(qmp_path, "screendump", {"filename": shot_path})
            print("captura de tela: %s" % shot_path)
        except Exception as exc:  # noqa: BLE001
            print("aviso: screendump falhou: %s" % exc)

        if not hyprland:
            print("FALHA: Hyprland não iniciou dentro de %.0fs" % args.timeout)
            print(tail(log_path))
            return FALHA
        if not calamares:
            print("FALHA: Calamares não iniciou dentro de %.0fs" % args.timeout)
            print(tail(log_path))
            return FALHA

        print("PASSOU: ISO subiu, sessão live e Calamares estão ativos")
        ok = True
        return PASSADO
    except (QGAError, RuntimeError) as exc:
        print("FALHA: %s" % exc)
        print(tail(log_path))
        return FALHA
    finally:
        if agent is not None:
            agent.close()
        harness.stop_process(proc)
        log.close()
        if ok and not args.keep:
            shutil.rmtree(tempdir, ignore_errors=True)
        else:
            print("artefatos: %s" % tempdir)
            print("log: %s" % log_path)


if __name__ == "__main__":
    sys.exit(main())
