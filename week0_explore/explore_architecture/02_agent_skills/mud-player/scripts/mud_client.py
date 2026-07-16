#!/usr/bin/env python3
"""
Thin client that sends a single command to the running mud_daemon and prints
the response.  Claude calls this for every in-game action.

Usage:
    python mud_client.py <command> [--timeout SECS] [--socket PATH]
    python mud_client.py --status
    python mud_client.py --start-daemon [--host HOST] [--port PORT]
    python mud_client.py --stop-daemon

Exit codes:
    0  success
    1  daemon not running / connection error
    2  mud returned an error response
"""

import argparse
import json
import os
import socket
import subprocess
import sys
import time

SOCKET_PATH = os.path.expanduser("~/.mud_daemon.sock")
DAEMON_SCRIPT = os.path.join(os.path.dirname(__file__), 'mud_daemon.py')


def send(command: str, timeout: float, sock_path: str) -> dict:
    req = json.dumps({'command': command, 'timeout': timeout}).encode() + b'\n'
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout + 5)
    s.connect(sock_path)
    s.sendall(req)
    raw = b''
    while True:
        chunk = s.recv(4096)
        if not chunk:
            break
        raw += chunk
        if raw.endswith(b'\n'):
            break
    s.close()
    return json.loads(raw.decode())


def is_running(sock_path: str) -> bool:
    try:
        resp = send('__status__', 5, sock_path)
        return resp.get('ok', False)
    except Exception:
        return False


def start_daemon(host: str, port: int, sock_path: str):
    if is_running(sock_path):
        print("Daemon already running.")
        return
    proc = subprocess.Popen(
        [sys.executable, DAEMON_SCRIPT, '--host', host, '--port', str(port),
         '--socket', sock_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # Wait up to 12 s for socket to appear and become responsive
    for _ in range(40):
        time.sleep(0.3)
        if os.path.exists(sock_path) and is_running(sock_path):
            print(f"Daemon started (pid {proc.pid}).")
            return
    print("Daemon did not become ready in time.", file=sys.stderr)
    sys.exit(1)


def stop_daemon(sock_path: str):
    try:
        resp = send('__quit__', 5, sock_path)
        print(resp.get('output', 'stopped'))
    except FileNotFoundError:
        print("Daemon not running.")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    p = argparse.ArgumentParser(description='Send a command to the tbaMUD daemon')
    p.add_argument('command', nargs='?', help='MUD command to send')
    p.add_argument('--timeout', type=float, default=10.0)
    p.add_argument('--socket', default=SOCKET_PATH)
    p.add_argument('--status', action='store_true', help='Check if daemon is running')
    p.add_argument('--start-daemon', action='store_true')
    p.add_argument('--stop-daemon', action='store_true')
    p.add_argument('--host', default='localhost')
    p.add_argument('--port', type=int, default=4000)
    args = p.parse_args()

    if args.status:
        if is_running(args.socket):
            print("Daemon is running.")
            sys.exit(0)
        else:
            print("Daemon is NOT running.")
            sys.exit(1)

    if args.start_daemon:
        start_daemon(args.host, args.port, args.socket)
        sys.exit(0)

    if args.stop_daemon:
        stop_daemon(args.socket)
        sys.exit(0)

    if not args.command:
        p.print_help()
        sys.exit(1)

    if not os.path.exists(args.socket):
        print("Daemon not running. Start it first with: python mud_client.py --start-daemon",
              file=sys.stderr)
        sys.exit(1)

    try:
        resp = send(args.command, args.timeout, args.socket)
    except Exception as e:
        print(f"Connection error: {e}", file=sys.stderr)
        sys.exit(1)

    if resp.get('ok'):
        print(resp['output'], end='')
    else:
        print(f"Error: {resp.get('error', 'unknown')}", file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
