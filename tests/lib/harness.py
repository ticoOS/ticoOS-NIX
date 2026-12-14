"""Utilitários comuns aos testes locais de boot."""

import glob
import json
import os
import shutil
import socket
import subprocess
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def resolve_iso(path):
    if os.path.isdir(path):
        matches = sorted(glob.glob(os.path.join(path, "iso", "*.iso")))
        if not matches:
            raise RuntimeError("nenhuma ISO encontrada em %s/iso" % path)
        return matches[0]
    if not os.path.isfile(path):
        raise RuntimeError("ISO não encontrada: %s" % path)
    return path


def read_version():
    with open(os.path.join(REPO, "VERSION"), "r", encoding="utf-8") as handle:
        return handle.read().strip()


def find_qemu():
    explicit = os.environ.get("QEMU")
    if explicit:
        return explicit
    candidate = shutil.which("qemu-system-x86_64")
    if candidate:
        return candidate
    for path in sorted(glob.glob("/nix/store/*-qemu-*/bin/qemu-system-x86_64")):
        if os.access(path, os.X_OK):
            return path
    raise RuntimeError(
        "qemu-system-x86_64 nao encontrado; defina QEMU=/caminho/para/qemu ou use `nix shell nixpkgs#qemu`"
    )


def accel_args():
    if os.path.exists("/dev/kvm") and os.access("/dev/kvm", os.R_OK | os.W_OK):
        return ["-enable-kvm", "-cpu", "host"]
    print("aviso: /dev/kvm indisponivel; usando emulacao TCG (lento)")
    return ["-accel", "tcg", "-cpu", "max"]


def qga_args(sock_path):
    return [
        "-chardev",
        "socket,id=qga,path=%s,server=on,wait=off" % sock_path,
        "-device",
        "virtio-serial-pci",
        "-device",
        "virtserialport,chardev=qga,name=org.qemu.guest_agent.0",
    ]


def qmp_command(path, command, arguments=None, timeout=15.0):
    deadline = time.monotonic() + timeout
    sock = None
    while time.monotonic() < deadline:
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(5.0)
            sock.connect(path)
            break
        except (FileNotFoundError, ConnectionRefusedError, socket.timeout):
            sock.close()
            sock = None
            time.sleep(0.3)
    if sock is None:
        raise RuntimeError("nao foi possivel conectar ao QMP em %s" % path)

    buf = b""

    def readline():
        nonlocal buf
        while b"\n" not in buf:
            chunk = sock.recv(65536)
            if not chunk:
                raise RuntimeError("QMP fechou a conexao")
            buf += chunk
        line, buf = buf.split(b"\n", 1)
        return json.loads(line)

    try:
        readline()
        sock.sendall(b'{"execute":"qmp_capabilities"}\n')
        readline()
        msg = {"execute": command}
        if arguments is not None:
            msg["arguments"] = arguments
        sock.sendall(json.dumps(msg).encode() + b"\n")
        while True:
            reply = readline()
            if "error" in reply:
                raise RuntimeError("%s: %s" % (command, reply["error"]))
            if "return" in reply:
                return reply["return"]
    finally:
        sock.close()


def stop_process(proc):
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def nix_build(attr):
    env = dict(os.environ)
    env.setdefault("NIX_CONFIG", "experimental-features = nix-command flakes")
    result = subprocess.run(
        ["nix", "build", "--no-link", "--print-out-paths", attr],
        cwd=REPO,
        env=env,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    return result.stdout.strip().splitlines()[-1]
