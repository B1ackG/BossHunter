"""One browser workflow across supported Web and CLI processes."""

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import os
from pathlib import Path
import tempfile
import threading

from bosshunter.browser.runtime import get_runtime_url

_thread_lock = threading.RLock()
# Re-entry is tracked per logical execution context, not per OS thread, so that
# helper threads started by cancellation.run_cancellable() keep the browser
# ownership their parent already holds instead of being treated as a second,
# competing workbench task.
_depth: ContextVar[int] = ContextVar("bosshunter_browser_depth", default=0)


class BrowserBusyError(RuntimeError):
    pass


@contextmanager
def browser_execution():
    depth = _depth.get()
    if depth:
        token = _depth.set(depth + 1)
        try:
            yield
        finally:
            _depth.reset(token)
        return
    if not _thread_lock.acquire(blocking=False):
        raise BrowserBusyError("浏览器正由其他后台任务使用，请先停止该任务")
    stream = None
    acquired = False
    token = None
    try:
        key = hashlib.sha256(get_runtime_url().encode()).hexdigest()[:20]
        path = Path(tempfile.gettempdir()) / f"bosshunter-browser-{key}.lock"
        stream = path.open("a+b")
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            if path.stat().st_size == 0:
                stream.write(b"0")
                stream.flush()
                stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise BrowserBusyError("另一个 BossHunter 进程正在使用浏览器") from exc
        else:
            import fcntl
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise BrowserBusyError("另一个 BossHunter 进程正在使用浏览器") from exc
        acquired = True
        token = _depth.set(1)
        yield
    finally:
        if token is not None:
            _depth.reset(token)
        if stream is not None:
            if acquired:
                if os.name == "nt":
                    import msvcrt
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            stream.close()
        _thread_lock.release()
