#!/usr/bin/env python3
"""Sobe a VM headless do ticoOS e valida o boot via QEMU Guest Agent.

Uso:
    tests/vm_smoke.py [--vm CAMINHO] [--timeout SEGUNDOS] [--keep]

Sem --vm, constrói o pacote .#vm-headless do flake.
"""

import argparse
import glob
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


def sh(agent, script, timeout=60.0):
    return agent.run("/bin/sh", ["-c", script], timeout=timeout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vm", help="caminho do pacote nixos-vm (sem --vm, constrói .#vm-headless)")
    parser.add_argument("--timeout", type=float, default=360.0)
    parser.add_argument("--keep", action="store_true", help="mantém o diretório temporário com o log")
    args = parser.parse_args()

    vm = args.vm
    if vm is None:
        print("construindo .#vm-headless ...")
        vm = harness.nix_build(".#vm-headless")

    run_scripts = glob.glob(os.path.join(vm, "bin", "run-*-vm"))
    if not run_scripts:
        print("erro: %s não contém bin/run-*-vm" % vm)
        return FALHA
    run_script = run_scripts[0]

    tempdir = tempfile.mkdtemp(prefix="ticoos-vm-smoke-")
    qga_path = os.path.join(tempdir, "qga.sock")
    log_path = os.path.join(tempdir, "qemu.log")
    log = open(log_path, "wb")

    env = dict(os.environ)
    env["NIX_DISK_IMAGE"] = os.path.join(tempdir, "disk.qcow2")
    env["TMPDIR"] = tempdir
    env["USE_TMPDIR"] = "1"

    proc = subprocess.Popen(
        [run_script] + harness.qga_args(qga_path),
        cwd=tempdir,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
    )

    agent = None
    ok = False
    try:
        print("aguardando o QEMU Guest Agent ...")
        agent = wait_for_agent(qga_path, timeout=args.timeout)

        code, out, err = sh(agent, 'v=$(< /etc/ticoos/version); printf "%s" "$v"')
        versao = out.decode(errors="replace").strip()
        esperado = harness.read_version()
        if code != 0 or versao != esperado:
            print("FALHA: versão em /etc/ticoos/version = %r (esperado %r)" % (versao, esperado))
            print("stderr: %s" % err.decode(errors="replace"))
            return FALHA
        print("ok: versão do sistema = %s" % versao)

        code, out, err = sh(
            agent,
            'while IFS=: read -r u _; do [ "$u" = tico ] && exit 0; done < /etc/passwd; exit 1',
        )
        if code != 0:
            print("FALHA: usuário tico não encontrado em /etc/passwd")
            return FALHA
        print("ok: usuário tico existe")

        deadline = time.monotonic() + min(args.timeout, 180.0)
        estado = "desconhecido"
        while time.monotonic() < deadline:
            code, out, _ = sh(
                agent,
                '/run/current-system/sw/bin/systemctl is-active multi-user.target',
            )
            estado = out.decode(errors="replace").strip()
            if estado == "active":
                break
            time.sleep(3)
        if estado != "active":
            print("FALHA: multi-user.target = %r" % estado)
            return FALHA
        print("ok: multi-user.target active")

        code, out, _ = sh(
            agent, '/run/current-system/sw/bin/systemctl is-system-running 2>/dev/null || true'
        )
        print("info: systemctl is-system-running = %s" % out.decode(errors="replace").strip())

        code, _, _ = sh(
            agent,
            'for p in /proc/[0-9]*; do { IFS= read -r c < "$p/comm"; } 2>/dev/null || continue; '
            'case "$c" in *yprland*) exit 0;; esac; done; exit 1',
        )
        print("info: sessão Hyprland %s (headless pode não iniciar)" % ("presente" if code == 0 else "ausente"))

        print("PASSOU: VM headless subiu e respondeu ao guest agent")
        ok = True
        return PASSADO
    except (QGAError, RuntimeError) as exc:
        print("FALHA: %s" % exc)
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
