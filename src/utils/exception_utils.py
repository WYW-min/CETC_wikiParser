from signal import signal


import signal
import platform
import contextlib

class TaskTimeoutError(TimeoutError):
    """单任务超时异常：worker 内部触发，让 Future 以异常完成"""
    pass

@contextlib.contextmanager
def soft_time_limit(seconds: int):
    """
    POSIX: 使用 SIGALRM 在 worker 进程内做“软超时”，到时抛 TaskTimeoutError。
    Windows: 无 SIGALRM，降级为 no-op（保持兼容，不改变原有行为）。
    """
    if seconds is None or seconds <= 0:
        # 不启用超时
        yield
        return

    if platform.system() == "Windows":
        # Windows 无法用 SIGALRM，直接 no-op
        yield
        return

    def _raise_timeout(signum, frame):
        raise TaskTimeoutError(f"parse timed out (> {seconds}s)")

    old_handler = signal.signal(signal.SIGALRM, _raise_timeout)
    # ITIMER_REAL 计时真实时间，会打断阻塞系统调用
    signal.setitimer(signal.ITIMER_REAL, float(seconds))
    try:
        yield
    finally:
        # 关闭闹钟并恢复旧的处理器
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        signal.signal(signal.SIGALRM, old_handler)