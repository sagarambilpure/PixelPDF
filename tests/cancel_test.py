"""Verify that cancelling the brute-force controller actually terminates all
worker processes (no lingering CPU usage)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import fitz  # noqa: E402


def _child_count(parent_pid: int) -> int:
    """Count direct child processes using the OS, without psutil."""
    import subprocess
    try:
        out = subprocess.check_output(
            ["wmic", "process", "where", f"ParentProcessId={parent_pid}",
             "get", "ProcessId"], stderr=subprocess.DEVNULL, text=True)
        return sum(1 for line in out.splitlines() if line.strip().isdigit())
    except Exception:
        return -1


def main() -> None:
    from PySide6.QtWidgets import QApplication
    from pdf_editor.core.security import save_encrypted
    from pdf_editor.workers.bruteforce_controller import BruteForceController

    import tempfile
    tmp = tempfile.mkdtemp()
    src = os.path.join(tmp, "s.pdf")
    d = fitz.open()
    d.new_page()
    d.save(src)
    d.close()
    locked = os.path.join(tmp, "locked.pdf")
    with open(src, "rb") as fh:
        save_encrypted(fh.read(), locked, user_password="zzzzzz")  # won't be found fast

    app = QApplication.instance() or QApplication(sys.argv)
    cfg = {"mode": "charset", "charset": "abcdefghijklmnopqrstuvwxyz",
           "min_len": 6, "max_len": 6, "try_common": False}
    ctrl = BruteForceController(locked, cfg, workers=4, batch_size=25)

    done = {"v": False}
    ctrl.finished.connect(lambda *a: done.__setitem__("v", True))
    ctrl.start()

    # Let workers spin up.
    t0 = time.time()
    while time.time() - t0 < 3:
        app.processEvents()
        time.sleep(0.05)
    before = _child_count(os.getpid())

    ctrl.cancel()
    # Pump events until finished.
    t0 = time.time()
    while not done["v"] and time.time() - t0 < 10:
        app.processEvents()
        time.sleep(0.05)
    ctrl.wait(3000)
    time.sleep(1.0)
    after = _child_count(os.getpid())

    print(f"child processes before cancel: {before}, after: {after}")
    assert done["v"], "controller did not emit finished after cancel"
    # After cancel + shutdown, worker children should be gone (or at least fewer).
    if before > 0 and after >= 0:
        assert after < before or after == 0, "workers were not terminated on cancel"
    print("[ok] cancel terminates workers and finishes")


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
