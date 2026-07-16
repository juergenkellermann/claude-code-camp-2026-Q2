#!/usr/bin/env python3
"""
MUD connection daemon — holds a single persistent telnet session and exposes
a Unix-socket JSON API so Claude can send commands without reconnecting.

Usage:
    python mud_daemon.py [--host HOST] [--port PORT] [--socket PATH]
    python mud_daemon.py --stop

The daemon writes its socket path to ~/.mud_daemon.sock by default.
"""

import argparse
import json
import os
import re
import select
import signal
import socket
import sys
import telnetlib
import threading
import time

SOCKET_PATH = os.path.expanduser("~/.mud_daemon.sock")
PID_FILE = os.path.expanduser("~/.mud_daemon.pid")
ANSI_RE = re.compile(r'\x1b\[[0-9;]*[mHJK]')
PROMPT_RE = re.compile(r'\d+H \d+M \d+V[^>]*> ?$')


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub('', text)


class MudConnection:
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
        self.tn: telnetlib.Telnet | None = None
        self.lock = threading.Lock()
        self._buf = b''

    def connect(self) -> str:
        self.tn = telnetlib.Telnet(self.host, self.port, timeout=10)
        return self._login()

    def _read_until_quiet(self, timeout=8.0, quiet=1.2) -> str:
        data = b''
        last = time.time()
        deadline = time.time() + timeout
        sock = self.tn.get_socket()
        while time.time() < deadline:
            r, _, _ = select.select([sock], [], [], 0.15)
            if r:
                chunk = self.tn.read_very_eager()
                if chunk:
                    data += chunk
                    last = time.time()
            elif time.time() - last > quiet:
                break
        return strip_ansi(data.decode('utf-8', errors='replace'))

    def _login(self) -> str:
        self._read_until_quiet(10, 2.0)               # banner
        self.tn.write(b'dummy\r\n')
        self._read_until_quiet(5, 1.0)                # password prompt
        self.tn.write(b'helloworld\r\n')
        after_pass = self._read_until_quiet(5, 1.5)

        if 'Reconnecting' in after_pass or PROMPT_RE.search(after_pass):
            # Character was already logged in — server reconnects directly
            return after_pass

        # Normal path: welcome screen → press return → main menu → enter game
        if '*** PRESS RETURN' in after_pass:
            self.tn.write(b'\r\n')
            self._read_until_quiet(5, 1.5)            # main menu

        self.tn.write(b'1\r\n')                       # enter game
        return self._read_until_quiet(6, 2.0)

    def send_command(self, cmd: str, timeout=10.0) -> str:
        with self.lock:
            self.tn.write(cmd.encode('utf-8') + b'\r\n')
            return self._read_until_quiet(timeout, 1.2)

    def close(self):
        if self.tn:
            try:
                self.tn.write(b'quit\r\n')
                time.sleep(0.3)
                self.tn.close()
            except Exception:
                pass
            self.tn = None


def handle_client(conn: socket.socket, mud: MudConnection):
    try:
        raw = b''
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            raw += chunk
            if raw.endswith(b'\n'):
                break
        req = json.loads(raw.decode())
        cmd = req.get('command', '').strip()
        timeout = float(req.get('timeout', 10))
        if cmd == '__status__':
            resp = {'ok': True, 'output': 'daemon running'}
        elif cmd == '__quit__':
            resp = {'ok': True, 'output': 'shutting down'}
            conn.sendall(json.dumps(resp).encode() + b'\n')
            conn.close()
            mud.close()
            os.unlink(SOCKET_PATH)
            os.unlink(PID_FILE)
            sys.exit(0)
        else:
            output = mud.send_command(cmd, timeout)
            resp = {'ok': True, 'output': output}
    except Exception as e:
        resp = {'ok': False, 'error': str(e)}
    try:
        conn.sendall(json.dumps(resp).encode() + b'\n')
    except Exception:
        pass
    conn.close()


def run_daemon(host: str, port: int, sock_path: str):
    mud = MudConnection(host, port)
    print(f"Connecting to {host}:{port} ...", flush=True)
    try:
        welcome = mud.connect()
        print("Connected and logged in.", flush=True)
        print(welcome[:200], flush=True)
    except Exception as e:
        print(f"Login failed: {e}", file=sys.stderr)
        sys.exit(1)

    if os.path.exists(sock_path):
        os.unlink(sock_path)

    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(sock_path)
    server.listen(8)
    os.chmod(sock_path, 0o600)

    with open(PID_FILE, 'w') as f:
        f.write(str(os.getpid()))

    def _shutdown(sig, frame):
        mud.close()
        server.close()
        for p in (sock_path, PID_FILE):
            try:
                os.unlink(p)
            except FileNotFoundError:
                pass
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    print(f"Listening on {sock_path}", flush=True)
    while True:
        try:
            conn, _ = server.accept()
            t = threading.Thread(target=handle_client, args=(conn, mud), daemon=True)
            t.start()
        except OSError:
            break


def stop_daemon(sock_path: str):
    req = json.dumps({'command': '__quit__'}).encode() + b'\n'
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(sock_path)
        s.sendall(req)
        resp = json.loads(s.recv(4096).decode())
        s.close()
        print(resp.get('output', 'stopped'))
    except FileNotFoundError:
        print("Daemon socket not found — already stopped?")
    except Exception as e:
        print(f"Error stopping daemon: {e}")


def main():
    p = argparse.ArgumentParser(description='tbaMUD connection daemon')
    p.add_argument('--host', default='localhost')
    p.add_argument('--port', type=int, default=4000)
    p.add_argument('--socket', default=SOCKET_PATH)
    p.add_argument('--stop', action='store_true', help='Stop a running daemon')
    args = p.parse_args()

    if args.stop:
        stop_daemon(args.socket)
    else:
        run_daemon(args.host, args.port, args.socket)


if __name__ == '__main__':
    main()
