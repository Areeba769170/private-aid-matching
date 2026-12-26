"""A message channel between two real processes, which counts bytes and rounds.

Messages are raw array bytes of a size both sides already know. Nothing is
unpickled, so a peer cannot make us run code. In deployment this must run inside
an authenticated, encrypted connection such as TLS 1.3 (see the threat model).
"""
import multiprocessing as mp
import os
import socket
import threading
import time
import traceback

import numpy as np


class Channel:
    def __init__(self, sock):
        self._sock = sock
        self.bytes_sent = 0
        self.rounds = 0
        self._last_was_send = False

    def send(self, array):
        data = np.ascontiguousarray(array).tobytes()
        self._sock.sendall(data)
        self.bytes_sent += len(data)
        self._last_was_send = True

    def recv(self, dtype, shape):
        if self._last_was_send:
            self.rounds += 1
        self._last_was_send = False
        return self._read(dtype, shape)

    def _read(self, dtype, shape):
        size = int(np.prod(shape)) * np.dtype(dtype).itemsize
        buffer = bytearray(size)
        view, got = memoryview(buffer), 0
        while got < size:
            n = self._sock.recv_into(view[got:], size - got)
            if n == 0:
                raise ConnectionError("the other party closed the connection")
            got += n
        return np.frombuffer(buffer, dtype=dtype).reshape(shape)

    def swap(self, array):
        """Both sides send and receive at once, so large messages cannot deadlock."""
        sender = threading.Thread(target=self.send, args=(array,))
        sender.start()
        other = self._read(array.dtype, array.shape)
        sender.join()
        self.rounds += 1
        self._last_was_send = False
        return other


def _child(sock, function, party, args, pipe):
    try:
        started = time.perf_counter()
        channel = Channel(sock)
        result = function(channel, party, *args)
        stats = {"seconds": time.perf_counter() - started, "bytes_sent": channel.bytes_sent}
        pipe.send((True, (result, stats)))
    except Exception:
        pipe.send((False, traceback.format_exc()))
    finally:
        sock.close()


def run_two_parties(function, args_0, args_1):
    """Run function(channel, party, *args) in two separate processes.

    Each process is given only its own arguments. Returns [(result, stats)] * 2.
    """
    methods = mp.get_all_start_methods()
    method = os.environ.get("PAM_START_METHOD") or ("fork" if "fork" in methods else "spawn")
    context = mp.get_context(method)  # Windows only has "spawn"
    socks = socket.socketpair()
    jobs = []
    for party, args in enumerate((args_0, args_1)):
        parent_end, child_end = context.Pipe(duplex=False)
        process = context.Process(target=_child, args=(socks[party], function, party, args, child_end))
        process.start()
        child_end.close()
        jobs.append((process, parent_end))
    for sock in socks:
        sock.close()
    outcomes = []
    for process, pipe in jobs:
        try:
            outcomes.append(pipe.recv())
        except EOFError:
            outcomes.append((False, "party process died"))
        process.join()
    for ok, value in outcomes:
        if not ok:
            raise RuntimeError(value)
    return [value for _, value in outcomes]
