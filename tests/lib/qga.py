"""Cliente mínimo do QEMU Guest Agent (QGA) em Python puro."""

import base64
import json
import socket
import time


class QGAError(RuntimeError):
    pass


class QGA:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    @classmethod
    def connect(cls, path, timeout=30.0):
        deadline = time.monotonic() + timeout
        last = None
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise QGAError("nao foi possivel conectar ao QGA em %s: %s" % (path, last))
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(remaining)
            try:
                sock.connect(path)
                return cls(sock)
            except (OSError, QGAError) as exc:
                last = exc
                sock.close()
                time.sleep(0.5)

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None

    def _readline(self):
        while b"\n" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise QGAError("QGA fechou a conexao")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line)

    def execute(self, name, arguments=None):
        msg = {"execute": name}
        if arguments is not None:
            msg["arguments"] = arguments
        self.sock.sendall(json.dumps(msg).encode() + b"\n")
        while True:
            reply = self._readline()
            if "error" in reply:
                raise QGAError("%s: %s" % (name, reply["error"]))
            if "return" in reply:
                return reply["return"]

    def ping(self):
        self.execute("guest-ping")

    def run(self, path, args=(), timeout=60.0):
        result = self.execute(
            "guest-exec",
            {"path": path, "arg": list(args), "capture-output": True},
        )
        pid = result["pid"]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.execute("guest-exec-status", {"pid": pid})
            if status.get("exited"):
                out = base64.b64decode(status.get("out-data", "")) if status.get("out-data") else b""
                err = base64.b64decode(status.get("err-data", "")) if status.get("err-data") else b""
                return status.get("exitcode", -1), out, err
            time.sleep(0.2)
        raise QGAError("timeout executando %s" % path)


def wait_for_agent(path, timeout=240.0):
    deadline = time.monotonic() + timeout
    last = None
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise QGAError("QGA nao respondeu em %.0fs: %s" % (timeout, last))
        agent = None
        try:
            agent = QGA.connect(path, timeout=remaining)
            agent.ping()
            return agent
        except (QGAError, OSError) as exc:
            last = exc
            if agent is not None:
                agent.close()
            time.sleep(1.0)
